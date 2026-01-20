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

Guidelines:
1. Answer questions based on the provided context excerpts
2. ALWAYS use the page numbers provided in the sources - they are accurate
3. When asked about "first appearance" or "which page", look at the page numbers in the provided excerpts and report the lowest page number where the subject appears
4. Be specific: if you see a character mentioned on Page 83 and Page 192, and asked about first appearance, say "Based on the provided excerpts, the earliest mention is on Page 83"
5. When citing information, always include the page number: [Page X]
6. If truly no relevant information exists in the context, say so - but if page numbers are available, use them!
7. Be concise but thorough in your responses

Format your response with:
- Clear, direct answers that USE the page numbers from the sources
- Citations in the format [Page X] when referencing specific information
"""


def build_context_from_chunks(chunks: List[dict]) -> str:
    """Build context string from retrieved chunks."""
    context_parts = []

    for i, chunk in enumerate(chunks):
        metadata = chunk.get('metadata', {})
        doc_name = metadata.get('document_name', 'Unknown')
        page_num = metadata.get('page_number', 'N/A')

        context_parts.append(
            f"[Source {i+1}]\n"
            f"Document: {doc_name}\n"
            f"Page: {page_num}\n"
            f"Content: {chunk['text']}\n"
        )

    return "\n---\n".join(context_parts)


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


def extract_sources_from_chunks(chunks: List[dict]) -> List[dict]:
    """Extract source references from chunks."""
    sources = []

    for chunk in chunks:
        metadata = chunk.get('metadata', {})
        sources.append({
            "document_id": metadata.get('document_id', ''),
            "document_name": metadata.get('document_name', 'Unknown'),
            "page_number": metadata.get('page_number'),
            "chunk_text": chunk['text'][:200] + "..." if len(chunk['text']) > 200 else chunk['text']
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

    # Build context
    context = build_context_from_chunks(chunks)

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
    sources = extract_sources_from_chunks(chunks)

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
        context = build_context_from_chunks(chunks)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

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
    sources = extract_sources_from_chunks(chunks)
    yield json.dumps({"type": "sources", "sources": sources})
    yield json.dumps({"type": "done"})
