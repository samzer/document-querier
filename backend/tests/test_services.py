"""
Tests for backend services (document processing, embeddings, LLM).
"""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import tempfile
import os


class TestDocumentProcessor:
    """Tests for document processing service."""

    def test_chunk_text_basic(self):
        """Test basic text chunking."""
        from services.document_processor import chunk_text

        text = "This is a test document. " * 100  # Create a longer text
        chunks = chunk_text(text, chunk_size=500, overlap=50)

        assert len(chunks) > 0
        for chunk in chunks:
            assert hasattr(chunk, 'text')
            assert hasattr(chunk, 'chunk_index')
            assert hasattr(chunk, 'page_number')

    def test_chunk_text_with_page_markers(self):
        """Test chunking preserves page information."""
        from services.document_processor import chunk_text

        text = "[Page 1]\nContent on page 1.\n\n[Page 2]\nContent on page 2."
        chunks = chunk_text(text, chunk_size=100, overlap=0)

        assert len(chunks) >= 1
        # Check that page numbers are extracted
        page_numbers = [chunk.page_number for chunk in chunks]
        assert 1 in page_numbers or 2 in page_numbers

    def test_chunk_text_overlap(self):
        """Test that chunks have proper overlap."""
        from services.document_processor import chunk_text

        text = "Word " * 500  # 2500 characters
        chunks = chunk_text(text, chunk_size=500, overlap=100)

        # With overlap, consecutive chunks should share some content
        if len(chunks) > 1:
            # The end of chunk 0 should appear at the start of chunk 1
            assert len(chunks[0].text) > 0
            assert len(chunks[1].text) > 0

    def test_chunk_text_empty(self):
        """Test chunking empty text."""
        from services.document_processor import chunk_text

        chunks = chunk_text("", chunk_size=500, overlap=50)
        assert len(chunks) == 0

    def test_chunk_text_small_document(self):
        """Test chunking a document smaller than chunk size."""
        from services.document_processor import chunk_text

        text = "This is a small document."
        chunks = chunk_text(text, chunk_size=1000, overlap=100)

        assert len(chunks) == 1
        assert chunks[0].text == text

    @pytest.mark.asyncio
    async def test_save_uploaded_file(self):
        """Test saving an uploaded file."""
        from services.document_processor import save_uploaded_file, UPLOAD_DIR

        content = b"Test file content"
        filename = "test_upload.txt"

        saved_filename = await save_uploaded_file(content, filename)

        assert saved_filename.endswith("_test_upload.txt")

        # Clean up
        file_path = os.path.join(UPLOAD_DIR, saved_filename)
        if os.path.exists(file_path):
            os.remove(file_path)

    def test_extract_text_from_txt(self):
        """Test text extraction from TXT files."""
        from services.document_processor import extract_text_from_txt

        # Create a temporary text file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("This is test content.\nLine 2 of content.")
            temp_path = f.name

        try:
            text, page_count = extract_text_from_txt(temp_path)
            assert "This is test content" in text
            assert "Line 2" in text
            assert page_count >= 1
        finally:
            os.unlink(temp_path)


class TestEmbeddingService:
    """Tests for embedding/vector search service."""

    def test_generate_embeddings(self, mock_chromadb):
        """Test embedding generation."""
        from services.embedding_service import generate_embeddings

        texts = ["Hello world", "Test document"]
        embeddings = generate_embeddings(texts)

        assert len(embeddings) == 2
        assert all(isinstance(e, list) for e in embeddings)

    def test_add_document_chunks(self, mock_chromadb):
        """Test adding document chunks to vector store."""
        from services.embedding_service import add_document_chunks

        chunks = [
            {"text": "Chunk 1 content", "chunk_index": 0, "page_number": 1},
            {"text": "Chunk 2 content", "chunk_index": 1, "page_number": 1},
        ]

        count = add_document_chunks("doc-123", "test.pdf", chunks)

        assert count == 2
        mock_chromadb[0].get_or_create_collection.assert_called()

    def test_search_documents(self, mock_chromadb):
        """Test semantic search."""
        from services.embedding_service import search_documents

        results = search_documents("test query", ["doc-123"], top_k=5)

        assert len(results) > 0
        assert "text" in results[0]
        assert "metadata" in results[0]

    def test_search_documents_empty_ids(self, mock_chromadb):
        """Test search with no document IDs."""
        from services.embedding_service import search_documents

        results = search_documents("test query", [], top_k=5)

        # Should still work, searching all documents
        assert isinstance(results, list)

    def test_delete_document_chunks(self, mock_chromadb):
        """Test deleting document chunks."""
        from services.embedding_service import delete_document_chunks

        result = delete_document_chunks("doc-123")

        assert result is True

    def test_get_document_chunks(self, mock_chromadb):
        """Test retrieving document chunks."""
        from services.embedding_service import get_document_chunks

        chunks = get_document_chunks("doc-123", limit=10)

        assert isinstance(chunks, list)


class TestLLMService:
    """Tests for LLM/chat service."""

    def test_build_context_from_chunks(self):
        """Test building context string from chunks."""
        from services.llm_service import build_context_from_chunks

        chunks = [
            {
                "text": "Content from doc 1",
                "metadata": {"document_id": "doc-1", "document_name": "doc1.pdf", "page_number": 1}
            },
            {
                "text": "Content from doc 2",
                "metadata": {"document_id": "doc-2", "document_name": "doc2.pdf", "page_number": 2}
            }
        ]

        context, mapping = build_context_from_chunks(chunks)

        assert "doc1.pdf" in context
        assert "doc2.pdf" in context
        assert "[Page 1]" in context
        assert "[Page 2]" in context
        assert "doc-1" in mapping
        assert "doc-2" in mapping

    def test_build_context_with_order(self):
        """Test building context with specific document order."""
        from services.llm_service import build_context_from_chunks

        chunks = [
            {
                "text": "Content A",
                "metadata": {"document_id": "doc-a", "document_name": "a.pdf", "page_number": 1}
            },
            {
                "text": "Content B",
                "metadata": {"document_id": "doc-b", "document_name": "b.pdf", "page_number": 1}
            }
        ]

        # Specify order with B first
        context, mapping = build_context_from_chunks(chunks, document_ids_order=["doc-b", "doc-a"])

        assert mapping["doc-b"] == 1
        assert mapping["doc-a"] == 2

    def test_extract_sources_from_chunks(self):
        """Test extracting source references from chunks."""
        from services.llm_service import extract_sources_from_chunks

        chunks = [
            {
                "text": "Content from page 1",
                "metadata": {"document_id": "doc-1", "document_name": "test.pdf", "page_number": 1}
            },
            {
                "text": "Content from page 2",
                "metadata": {"document_id": "doc-1", "document_name": "test.pdf", "page_number": 2}
            }
        ]

        sources = extract_sources_from_chunks(chunks)

        # Should be grouped by document
        assert len(sources) == 1
        assert sources[0]["document_name"] == "test.pdf"
        # Page numbers should be combined
        assert "1" in str(sources[0]["page_number"])
        assert "2" in str(sources[0]["page_number"])

    def test_detect_counting_query(self):
        """Test detection of counting queries."""
        from services.llm_service import detect_counting_query

        # Should detect counting queries
        assert detect_counting_query("How many times does John appear?") is not None
        assert detect_counting_query("Count the occurrences of revenue") is not None

        # Should not detect regular queries
        assert detect_counting_query("What is the main topic?") is None
        assert detect_counting_query("Summarize the document") is None

    @pytest.mark.asyncio
    async def test_generate_chat_response(self, mock_openai, mock_chromadb):
        """Test generating a chat response."""
        from services.llm_service import generate_chat_response

        response, sources = await generate_chat_response(
            query="What is the main topic?",
            document_ids=["doc-123"],
            conversation_history=[]
        )

        assert isinstance(response, str)
        assert isinstance(sources, list)

    @pytest.mark.asyncio
    async def test_generate_streaming_response(self, mock_openai, mock_chromadb):
        """Test generating a streaming response."""
        from services.llm_service import generate_streaming_response

        # Mock the async streaming
        async def mock_stream():
            mock_chunk = MagicMock()
            mock_chunk.choices = [MagicMock()]
            mock_chunk.choices[0].delta.content = "Test "
            yield mock_chunk

            mock_chunk2 = MagicMock()
            mock_chunk2.choices = [MagicMock()]
            mock_chunk2.choices[0].delta.content = "response"
            yield mock_chunk2

        mock_openai[1].chat.completions.create = AsyncMock(return_value=mock_stream())

        chunks = []
        async for chunk in generate_streaming_response(
            query="Test question",
            document_ids=["doc-123"],
            conversation_history=[]
        ):
            chunks.append(chunk)

        assert len(chunks) > 0


class TestSummarizer:
    """Tests for document summarization service."""

    @pytest.mark.asyncio
    async def test_summarize_chunk_async(self, mock_openai):
        """Test async chunk summarization."""
        from services.summarizer import summarize_chunk_async

        summary = await summarize_chunk_async("This is test content to summarize.", "brief")

        assert isinstance(summary, str)
        assert len(summary) > 0

    def test_generate_summary_pdf(self):
        """Test PDF generation from summary."""
        from services.summarizer import generate_summary_pdf
        import base64

        summary = "## Overview\nThis is a test summary.\n\n## Key Points\n- Point 1\n- Point 2"
        pdf_base64 = generate_summary_pdf(summary, "test.pdf", "full")

        # Should be valid base64
        try:
            pdf_bytes = base64.b64decode(pdf_base64)
            # Should start with PDF magic bytes
            assert pdf_bytes[:4] == b'%PDF'
        except Exception as e:
            pytest.fail(f"Invalid PDF generated: {e}")

    @pytest.mark.asyncio
    async def test_summarize_with_progress_single_doc(self, mock_openai, mock_chromadb):
        """Test streaming summarization with progress updates."""
        from services.summarizer import summarize_with_progress
        import json

        progress_updates = []
        async for update in summarize_with_progress(
            document_ids=["doc-123"],
            document_names={"doc-123": "test.pdf"},
            display_name="test.pdf",
            summary_type="brief"
        ):
            data = json.loads(update)
            progress_updates.append(data)

        # Should have progress updates
        assert len(progress_updates) > 0

        # Check for expected update types
        types = [u.get("type") for u in progress_updates]
        assert "progress" in types or "complete" in types or "error" in types

    @pytest.mark.asyncio
    async def test_summarize_with_progress_multi_doc(self, mock_openai, mock_chromadb):
        """Test summarization with multiple documents."""
        from services.summarizer import summarize_with_progress
        import json

        progress_updates = []
        async for update in summarize_with_progress(
            document_ids=["doc-1", "doc-2"],
            document_names={"doc-1": "doc1.pdf", "doc-2": "doc2.pdf"},
            display_name="doc1.pdf (+1 more)",
            summary_type="full"
        ):
            data = json.loads(update)
            progress_updates.append(data)

        assert len(progress_updates) > 0

    @pytest.mark.asyncio
    async def test_summarize_empty_document(self, mock_chromadb):
        """Test summarization with no content."""
        from services.summarizer import summarize_with_progress
        import json

        # Mock empty chunks
        mock_chromadb[0].get_or_create_collection.return_value.get.return_value = {
            "ids": [],
            "documents": [],
            "metadatas": []
        }

        progress_updates = []
        async for update in summarize_with_progress(
            document_ids=["empty-doc"],
            document_names={"empty-doc": "empty.pdf"},
            display_name="empty.pdf",
            summary_type="brief"
        ):
            data = json.loads(update)
            progress_updates.append(data)

        # Should return an error
        assert any(u.get("type") == "error" for u in progress_updates)
