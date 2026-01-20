import os
from typing import List, Optional
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))

# Initialize ChromaDB client
try:
    chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
except Exception:
    # Fallback to persistent local client if HTTP client fails
    chroma_client = chromadb.PersistentClient(path="./chroma_data")

# Initialize sentence transformer model for embeddings
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

COLLECTION_NAME = "document_chunks"


def get_or_create_collection():
    """Get or create the main document collection."""
    return chroma_client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )


def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a list of texts."""
    embeddings = embedding_model.encode(texts, convert_to_numpy=True)
    return embeddings.tolist()


def add_document_chunks(
    document_id: str,
    document_name: str,
    chunks: List[dict],
    batch_size: int = 100
) -> int:
    """
    Add document chunks to ChromaDB.

    Args:
        document_id: Unique identifier for the document
        document_name: Original name of the document
        chunks: List of chunk dictionaries with 'text', 'chunk_index', 'page_number'
        batch_size: Number of chunks to process at once

    Returns:
        Number of chunks added
    """
    collection = get_or_create_collection()
    total_added = 0

    # Process chunks in batches for memory efficiency
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]

        texts = [chunk['text'] for chunk in batch]
        embeddings = generate_embeddings(texts)

        ids = [f"{document_id}_chunk_{chunk['chunk_index']}" for chunk in batch]

        metadatas = [
            {
                "document_id": document_id,
                "document_name": document_name,
                "chunk_index": chunk['chunk_index'],
                "page_number": chunk.get('page_number') or 0,
            }
            for chunk in batch
        ]

        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        total_added += len(batch)

    return total_added


def search_documents(
    query: str,
    document_ids: Optional[List[str]] = None,
    top_k: int = 5
) -> List[dict]:
    """
    Search for relevant document chunks using semantic search.

    Args:
        query: Search query text
        document_ids: Optional list of document IDs to filter by
        top_k: Number of results to return

    Returns:
        List of matching chunks with metadata
    """
    collection = get_or_create_collection()

    # Generate query embedding
    query_embedding = generate_embeddings([query])[0]

    # Build where filter if document_ids provided
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    # Perform search
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where_filter,
        include=["documents", "metadatas", "distances"]
    )

    # Format results
    formatted_results = []
    if results and results['documents'] and results['documents'][0]:
        for i, doc in enumerate(results['documents'][0]):
            formatted_results.append({
                "text": doc,
                "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                "distance": results['distances'][0][i] if results['distances'] else None
            })

    return formatted_results


def delete_document_chunks(document_id: str) -> bool:
    """
    Delete all chunks for a document from ChromaDB.

    Args:
        document_id: ID of the document to delete

    Returns:
        True if successful
    """
    collection = get_or_create_collection()

    try:
        # Get all chunk IDs for this document
        results = collection.get(
            where={"document_id": document_id},
            include=[]
        )

        if results and results['ids']:
            collection.delete(ids=results['ids'])

        return True
    except Exception:
        return False


def get_document_chunks(document_id: str, limit: int = 100) -> List[dict]:
    """
    Get all chunks for a specific document.

    Args:
        document_id: ID of the document
        limit: Maximum number of chunks to return

    Returns:
        List of chunks with their text and metadata
    """
    collection = get_or_create_collection()

    results = collection.get(
        where={"document_id": document_id},
        include=["documents", "metadatas"],
        limit=limit
    )

    formatted_results = []
    if results and results['documents']:
        for i, doc in enumerate(results['documents']):
            formatted_results.append({
                "text": doc,
                "metadata": results['metadatas'][i] if results['metadatas'] else {}
            })

    # Sort by chunk index
    formatted_results.sort(key=lambda x: x['metadata'].get('chunk_index', 0))

    return formatted_results


def full_text_search(
    search_term: str,
    document_ids: Optional[List[str]] = None,
    limit: int = 100
) -> List[dict]:
    """
    Search for all chunks containing a specific term (case-insensitive).
    Used for counting queries like "how many times does X appear".

    Args:
        search_term: The term to search for
        document_ids: Optional list of document IDs to filter by
        limit: Maximum number of results

    Returns:
        List of all matching chunks with metadata
    """
    collection = get_or_create_collection()

    # Build where filter
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    # Use ChromaDB's where_document for text search
    # Note: ChromaDB's $contains is case-sensitive, so we'll get all and filter
    results = collection.get(
        where=where_filter,
        include=["documents", "metadatas"],
        limit=1000  # Get more to filter
    )

    formatted_results = []
    search_lower = search_term.lower()

    if results and results['documents']:
        for i, doc in enumerate(results['documents']):
            # Case-insensitive search
            if search_lower in doc.lower():
                formatted_results.append({
                    "text": doc,
                    "metadata": results['metadatas'][i] if results['metadatas'] else {},
                    "occurrences": doc.lower().count(search_lower)
                })

    # Sort by page number
    formatted_results.sort(key=lambda x: x['metadata'].get('page_number', 0))

    return formatted_results[:limit]
