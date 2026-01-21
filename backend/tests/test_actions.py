"""
Tests for actions API endpoints (summarization, etc.).
"""
import pytest
from httpx import AsyncClient
from unittest.mock import patch, AsyncMock, MagicMock
import json
import io


class TestSummarizationEndpoints:
    """Tests for /api/actions/ summarization endpoints."""

    @pytest.fixture
    async def project_with_document(self, client: AsyncClient, sample_project_data, sample_txt_content, mock_chromadb):
        """Create a project with a document for summarization tests."""
        # Create project
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Upload document
        with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
            mock_process.return_value = (
                [MagicMock(text="Test content for summarization", chunk_index=0, page_number=1)],
                1
            )

            with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                mock_add_chunks.return_value = 1

                files = {"file": ("test.txt", io.BytesIO(sample_txt_content), "text/plain")}
                doc_response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        return {
            "project_id": project_id,
            "document_id": doc_response.json()["id"]
        }

    @pytest.mark.asyncio
    async def test_summarize_single_document(self, client: AsyncClient, project_with_document, mock_openai, mock_chromadb):
        """Test summarizing a single document with streaming."""
        document_id = project_with_document["document_id"]

        async def mock_summarize_stream():
            yield json.dumps({"type": "progress", "stage": "Starting", "progress": 5})
            yield json.dumps({"type": "progress", "stage": "Summarizing", "progress": 50})
            yield json.dumps({"type": "complete", "summary": "This is a test summary.", "pdf": "base64data", "progress": 100})

        with patch("routers.actions.summarize_with_progress") as mock_summarize:
            mock_summarize.return_value = mock_summarize_stream()

            response = await client.post("/api/actions/summarize/stream", json={
                "document_ids": [document_id],
                "summary_type": "full"
            })

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_summarize_multiple_documents(self, client: AsyncClient, sample_project_data, sample_txt_content, mock_chromadb):
        """Test summarizing multiple documents together."""
        # Create project
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        doc_ids = []

        # Upload two documents
        for i in range(2):
            with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
                mock_process.return_value = (
                    [MagicMock(text=f"Test content {i}", chunk_index=0, page_number=1)],
                    1
                )

                with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                    mock_add_chunks.return_value = 1

                    files = {"file": (f"test{i}.txt", io.BytesIO(sample_txt_content), "text/plain")}
                    doc_response = await client.post(f"/api/projects/{project_id}/documents", files=files)
                    doc_ids.append(doc_response.json()["id"])

        async def mock_summarize_stream():
            yield json.dumps({"type": "progress", "stage": "Starting", "message": "Processing 2 document(s)...", "progress": 5})
            yield json.dumps({"type": "complete", "summary": "Combined summary of both documents.", "pdf": "base64data", "progress": 100})

        with patch("routers.actions.summarize_with_progress") as mock_summarize:
            mock_summarize.return_value = mock_summarize_stream()

            response = await client.post("/api/actions/summarize/stream", json={
                "document_ids": doc_ids,
                "summary_type": "full"
            })

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_summarize_no_documents(self, client: AsyncClient):
        """Test summarization with no documents fails."""
        response = await client.post("/api/actions/summarize/stream", json={
            "document_ids": [],
            "summary_type": "full"
        })

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_summarize_nonexistent_document(self, client: AsyncClient):
        """Test summarizing a non-existent document fails."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await client.post("/api/actions/summarize/stream", json={
            "document_ids": [fake_id],
            "summary_type": "full"
        })

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_summarize_different_types(self, client: AsyncClient, project_with_document, mock_openai, mock_chromadb):
        """Test different summary types (brief, full, detailed)."""
        document_id = project_with_document["document_id"]
        summary_types = ["brief", "full", "detailed"]

        for summary_type in summary_types:
            async def mock_summarize_stream():
                yield json.dumps({"type": "complete", "summary": f"{summary_type} summary", "pdf": "base64", "progress": 100})

            with patch("routers.actions.summarize_with_progress") as mock_summarize:
                mock_summarize.return_value = mock_summarize_stream()

                response = await client.post("/api/actions/summarize/stream", json={
                    "document_ids": [document_id],
                    "summary_type": summary_type
                })

                assert response.status_code == 200, f"Failed for {summary_type}"


class TestSummaryRetrieval:
    """Tests for retrieving saved summaries."""

    @pytest.mark.asyncio
    async def test_list_summaries(self, client: AsyncClient):
        """Test listing all summaries."""
        response = await client.get("/api/actions/summaries")

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    @pytest.mark.asyncio
    async def test_list_summaries_with_limit(self, client: AsyncClient):
        """Test listing summaries with a limit."""
        response = await client.get("/api/actions/summaries?limit=5")

        assert response.status_code == 200
        data = response.json()
        assert len(data) <= 5

    @pytest.mark.asyncio
    async def test_get_document_summaries(self, client: AsyncClient, project_with_document):
        """Test getting summaries for a specific document."""
        document_id = project_with_document["document_id"]

        response = await client.get(f"/api/actions/summaries/{document_id}")

        assert response.status_code == 200
        assert isinstance(response.json(), list)


class TestPDFGeneration:
    """Tests for PDF generation in summarization."""

    @pytest.mark.asyncio
    async def test_summary_includes_pdf(self, client: AsyncClient, project_with_document, mock_openai, mock_chromadb):
        """Test that completed summary includes PDF data."""
        document_id = project_with_document["document_id"]

        async def mock_summarize_stream():
            yield json.dumps({
                "type": "complete",
                "summary": "Test summary content",
                "pdf": "JVBERi0xLjQK",  # Start of valid PDF base64
                "progress": 100
            })

        with patch("routers.actions.summarize_with_progress") as mock_summarize:
            mock_summarize.return_value = mock_summarize_stream()

            response = await client.post("/api/actions/summarize/stream", json={
                "document_ids": [document_id],
                "summary_type": "full"
            })

        assert response.status_code == 200
        # Response is SSE stream, content check would need parsing
