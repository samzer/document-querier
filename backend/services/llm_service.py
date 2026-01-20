import os
import json
from typing import List, AsyncGenerator, Optional, Tuple
from openai import OpenAI, AsyncOpenAI
from dotenv import load_dotenv

from services.embedding_service import search_documents, full_text_search

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

client = OpenAI(api_key=OPENAI_API_KEY)
async_client = AsyncOpenAI(api_key=OPENAI_API_KEY)


def detect_counting_query(query: str, conversation_history: Optional[List[dict]] = None) -> Optional[str]:
    """
    Detect if a query is asking about counting/frequency and extract the entity.

    Returns the entity name to search for, or None if not a counting query.
    """
    query_lower = query.lower()

    # Counting indicators
    counting_phrases = [
        "how many times",
        "how often",
        "how many",
        "count",
        "frequency",
        "all occurrences",
        "every time",
        "each time",
        "total number",
        "appears",
        "mentioned",
        "in the whole document",
        "throughout the document",
        "in the entire"
    ]

    is_counting = any(phrase in query_lower for phrase in counting_phrases)

    if not is_counting:
        return None

    # Try to extract entity from conversation history (for follow-up questions like "how many times does he appear")
    entity = None

    # Check for pronouns that might refer to previous entity
    pronouns = ["he", "she", "it", "they", "him", "her", "them"]
    has_pronoun = any(f" {p} " in f" {query_lower} " or query_lower.startswith(f"{p} ") or query_lower.endswith(f" {p}") for p in pronouns)

    if has_pronoun and conversation_history:
        # Look for entity in recent conversation
        for msg in reversed(conversation_history[-6:]):
            content = msg.get('content', '').lower()
            # Simple heuristic: look for capitalized words that might be names
            words = msg.get('content', '').split()
            for word in words:
                # Check if it's a proper noun (capitalized, not at start of sentence)
                if word and word[0].isupper() and word.lower() not in ['i', 'the', 'a', 'an', 'based', 'page']:
                    clean_word = ''.join(c for c in word if c.isalnum())
                    if len(clean_word) > 2:
                        entity = clean_word
                        break
            if entity:
                break

    # If no entity found from pronouns, try to extract from the query itself
    if not entity:
        # Look for quoted terms or capitalized words
        import re
        # Check for quoted terms
        quoted = re.findall(r'"([^"]+)"', query) or re.findall(r"'([^']+)'", query)
        if quoted:
            entity = quoted[0]
        else:
            # Look for capitalized words in the query
            words = query.split()
            for word in words:
                if word and word[0].isupper() and word.lower() not in ['how', 'many', 'times', 'does', 'the', 'in', 'what', 'where', 'when']:
                    clean_word = ''.join(c for c in word if c.isalnum())
                    if len(clean_word) > 2:
                        entity = clean_word
                        break

    return entity


SYSTEM_PROMPT = """You are a helpful AI assistant that answers questions based on the provided document context.

The context is organized by document, with each document labeled as [Doc 1], [Doc 2], etc.

Guidelines:
1. Answer questions based on the provided context excerpts
2. ALWAYS cite your sources using the format [Doc X, Page Y] - this is critical
3. Each document has a simple ID (Doc 1, Doc 2, etc.) - use these exact IDs when citing
4. Be specific with citations - if information comes from Doc 1 Page 3, cite it as [Doc 1, Page 3]
5. If information spans multiple pages from the same document, cite as [Doc 1, Pages 3-5]
6. If truly no relevant information exists in the context, say so
7. Be concise but thorough in your responses

Format your response with:
- Clear, direct answers with inline citations
- Citations in the format [Doc X, Page Y] when referencing specific information
"""


def build_context_from_chunks(chunks: List[dict], document_ids_order: List[str] = None) -> Tuple[str, dict]:
    """Build context string from retrieved chunks, grouped by document.

    Args:
        chunks: List of chunk dictionaries with metadata
        document_ids_order: Optional list of document IDs in the order they should be numbered.
                          If provided, Doc 1, Doc 2 etc. will match this order.

    Returns:
        Tuple of (context_string, doc_id_mapping) where doc_id_mapping maps
        document_id to a simple numeric ID (1, 2, 3, etc.)
    """
    # Create mapping from document_id to simple_id based on provided order
    doc_id_to_simple_id = {}
    if document_ids_order:
        for idx, doc_id in enumerate(document_ids_order):
            doc_id_to_simple_id[doc_id] = idx + 1

    # Group chunks by document
    doc_groups = {}

    for chunk in chunks:
        metadata = chunk.get('metadata', {})
        doc_id = metadata.get('document_id', '')
        doc_name = metadata.get('document_name', 'Unknown')
        page_num = metadata.get('page_number', 'N/A')

        if doc_id not in doc_groups:
            # If no order provided, assign IDs as we encounter them
            if doc_id not in doc_id_to_simple_id:
                doc_id_to_simple_id[doc_id] = len(doc_id_to_simple_id) + 1

            doc_groups[doc_id] = {
                'name': doc_name,
                'simple_id': doc_id_to_simple_id[doc_id],
                'excerpts': []
            }

        doc_groups[doc_id]['excerpts'].append({
            'page': page_num,
            'text': chunk['text']
        })

    # Build context string grouped by document, sorted by simple_id
    sorted_docs = sorted(doc_groups.items(), key=lambda x: x[1]['simple_id'])

    context_parts = []
    for doc_id, doc_info in sorted_docs:
        doc_section = f"[Doc {doc_info['simple_id']}] {doc_info['name']}\n"
        doc_section += "=" * 50 + "\n"

        for excerpt in doc_info['excerpts']:
            doc_section += f"\n[Page {excerpt['page']}]\n{excerpt['text']}\n"

        context_parts.append(doc_section)

    return "\n\n".join(context_parts), doc_id_to_simple_id


def build_counting_context(chunks: List[dict], entity: str) -> str:
    """Build context for counting queries with occurrence statistics."""
    if not chunks:
        return f"No occurrences of '{entity}' found in the document."

    total_occurrences = sum(chunk.get('occurrences', 1) for chunk in chunks)
    unique_pages = sorted(set(chunk['metadata'].get('page_number', 0) for chunk in chunks))

    context_parts = [
        f"=== SEARCH RESULTS FOR '{entity}' ===",
        f"Total text occurrences: {total_occurrences}",
        f"Found on {len(unique_pages)} different pages: {unique_pages}",
        f"Number of text chunks containing '{entity}': {len(chunks)}",
        "",
        "=== DETAILED OCCURRENCES BY PAGE ==="
    ]

    for chunk in chunks:
        metadata = chunk.get('metadata', {})
        page_num = metadata.get('page_number', 'N/A')
        occurrences = chunk.get('occurrences', 1)

        context_parts.append(
            f"\n[Page {page_num}] - {occurrences} occurrence(s):\n"
            f"{chunk['text'][:500]}{'...' if len(chunk['text']) > 500 else ''}"
        )

    return "\n".join(context_parts)


def extract_sources_from_chunks(chunks: List[dict], doc_id_mapping: dict = None) -> List[dict]:
    """Extract source references from chunks, grouped by document."""
    # Group chunks by document_id
    doc_groups = {}
    doc_order = []  # Track order of documents

    for chunk in chunks:
        metadata = chunk.get('metadata', {})
        doc_id = metadata.get('document_id', '')
        doc_name = metadata.get('document_name', 'Unknown')
        page_num = metadata.get('page_number')
        chunk_text = chunk['text'][:200] + "..." if len(chunk['text']) > 200 else chunk['text']

        if doc_id not in doc_groups:
            doc_order.append(doc_id)
            doc_groups[doc_id] = {
                "document_id": doc_id,
                "document_name": doc_name,
                "pages": set(),
                "chunks": []
            }

        if page_num:
            doc_groups[doc_id]["pages"].add(page_num)
        doc_groups[doc_id]["chunks"].append(chunk_text)

    # Convert to list format, preserving order
    sources = []
    for idx, doc_id in enumerate(doc_order):
        doc_info = doc_groups[doc_id]
        pages = sorted(doc_info["pages"])
        page_str = ", ".join(str(p) for p in pages) if pages else None

        # Get simple ID from mapping or use index
        simple_id = doc_id_mapping.get(doc_id, idx + 1) if doc_id_mapping else idx + 1

        sources.append({
            "source_id": simple_id,
            "document_id": doc_info["document_id"],
            "document_name": doc_info["document_name"],
            "page_number": page_str,
            "chunk_text": doc_info["chunks"][0] if doc_info["chunks"] else ""
        })

    return sources


async def generate_chat_response(
    query: str,
    document_ids: List[str],
    conversation_history: Optional[List[dict]] = None,
    top_k: int = 10
) -> Tuple[str, List[dict]]:
    """
    Generate a chat response using RAG.

    Args:
        query: User's question
        document_ids: List of document IDs to search in
        conversation_history: Previous messages in the conversation
        top_k: Number of chunks to retrieve

    Returns:
        Tuple of (response text, source references)
    """
    # Search for relevant chunks
    chunks = search_documents(query, document_ids, top_k)

    if not chunks:
        return (
            "I couldn't find any relevant information in the selected documents. "
            "Please make sure you have uploaded and selected documents to query.",
            []
        )

    # Build context (pass document_ids to maintain consistent ordering)
    context, doc_id_mapping = build_context_from_chunks(chunks, document_ids)

    # Build messages
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Add conversation history if provided
    if conversation_history:
        for msg in conversation_history[-6:]:  # Keep last 6 messages for context
            messages.append({
                "role": msg.get('role', 'user'),
                "content": msg.get('content', '')
            })

    # Add current query with context
    user_message = f"""Based on the following document excerpts, please answer the question.

Document Context:
{context}

Question: {query}"""

    messages.append({"role": "user", "content": user_message})

    # Generate response
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        temperature=0.7,
        max_tokens=1500
    )

    answer = response.choices[0].message.content or ""
    sources = extract_sources_from_chunks(chunks, doc_id_mapping)

    return answer, sources


async def generate_streaming_response(
    query: str,
    document_ids: List[str],
    conversation_history: Optional[List[dict]] = None,
    top_k: int = 10
) -> AsyncGenerator[str, None]:
    """
    Generate a streaming chat response using RAG.

    Yields:
        JSON strings containing either content chunks or source information
    """
    # Send searching status
    yield json.dumps({"type": "status", "status": "searching"})

    # Check if this is a counting query
    entity = detect_counting_query(query, conversation_history)

    if entity:
        # Use full-text search for counting queries
        chunks = full_text_search(entity, document_ids, limit=100)
        context = build_counting_context(chunks, entity)

        counting_system_prompt = f"""You are a helpful AI assistant answering questions about document content.

You have been given COMPLETE search results for '{entity}' in the document.
The search results include:
- Total number of text occurrences
- All pages where '{entity}' appears
- The actual text excerpts

When answering:
1. Use the exact counts and page numbers provided
2. The data is COMPLETE - you can give definitive answers about total counts
3. List all the pages where the entity appears
4. Be specific with numbers
"""
        messages = [{"role": "system", "content": counting_system_prompt}]
    else:
        # Use semantic search for regular queries
        chunks = search_documents(query, document_ids, top_k)
        context, doc_id_mapping = build_context_from_chunks(chunks, document_ids)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # For counting queries, we don't have doc_id_mapping
    if entity:
        doc_id_mapping = {}

    if not chunks:
        yield json.dumps({
            "type": "content",
            "content": "I couldn't find any relevant information in the selected documents. "
                      "Please make sure you have uploaded and selected documents to query."
        })
        yield json.dumps({"type": "sources", "sources": []})
        yield json.dumps({"type": "done"})
        return

    if conversation_history:
        for msg in conversation_history[-6:]:
            messages.append({
                "role": msg.get('role', 'user'),
                "content": msg.get('content', '')
            })

    user_message = f"""Based on the following document excerpts, please answer the question.

Document Context:
{context}

Question: {query}"""

    messages.append({"role": "user", "content": user_message})

    # Send generating status
    yield json.dumps({"type": "status", "status": "generating"})

    # Generate streaming response using async client
    stream = await async_client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        temperature=0.7,
        max_tokens=1500,
        stream=True
    )

    async for chunk in stream:
        if chunk.choices[0].delta.content:
            yield json.dumps({
                "type": "content",
                "content": chunk.choices[0].delta.content
            })

    # Send sources at the end
    sources = extract_sources_from_chunks(chunks, doc_id_mapping)
    yield json.dumps({"type": "sources", "sources": sources})
    yield json.dumps({"type": "done"})
