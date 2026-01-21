"""
Tests for document API endpoints.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import patch, AsyncMock, MagicMock
import io


class TestDocumentEndpoints:
    """Tests for /api/documents/ and /api/projects/{id}/documents endpoints."""

    @pytest.mark.asyncio
    async def test_upload_document_to_project(
        self, client: AsyncClient, sample_project_data, sample_txt_content, mock_chromadb
    ):
        """Test uploading a document to a project."""
        # Create a project first
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Mock the document processing
        with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
            mock_process.return_value = (
                [MagicMock(text="Test content", chunk_index=0, page_number=1)],
                1
            )

            with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                mock_add_chunks.return_value = 1

                # Upload a document
                files = {"file": ("test.txt", io.BytesIO(sample_txt_content), "text/plain")}
                response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        assert response.status_code == 200
        data = response.json()
        assert data["original_name"] == "test.txt"
        assert data["file_type"] == "txt"
        assert data["status"] == "ready"

    @pytest.mark.asyncio
    async def test_upload_document_unsupported_type(
        self, client: AsyncClient, sample_project_data
    ):
        """Test uploading an unsupported file type fails."""
        # Create a project first
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Try to upload an unsupported file type
        files = {"file": ("test.exe", io.BytesIO(b"fake exe content"), "application/octet-stream")}
        response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        assert response.status_code == 400
        assert "not supported" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_pdf_document(
        self, client: AsyncClient, sample_project_data, sample_pdf_content, mock_chromadb
    ):
        """Test uploading a PDF document."""
        # Create a project first
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
            mock_process.return_value = (
                [MagicMock(text="Test PDF content", chunk_index=0, page_number=1)],
                1
            )

            with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                mock_add_chunks.return_value = 1

                files = {"file": ("test.pdf", io.BytesIO(sample_pdf_content), "application/pdf")}
                response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        assert response.status_code == 200
        data = response.json()
        assert data["original_name"] == "test.pdf"
        assert data["file_type"] == "pdf"

    @pytest.mark.asyncio
    async def test_delete_document_from_project(
        self, client: AsyncClient, sample_project_data, sample_txt_content, mock_chromadb
    ):
        """Test removing a document from a project."""
        # Create a project
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Upload a document
        with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
            mock_process.return_value = (
                [MagicMock(text="Test content", chunk_index=0, page_number=1)],
                1
            )

            with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                mock_add_chunks.return_value = 1

                files = {"file": ("test.txt", io.BytesIO(sample_txt_content), "text/plain")}
                upload_response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        document_id = upload_response.json()["id"]

        # Delete the document
        with patch("routers.projects.delete_document_chunks") as mock_delete_chunks:
            mock_delete_chunks.return_value = True

            response = await client.delete(f"/api/projects/{project_id}/documents/{document_id}")

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_get_document_status(
        self, client: AsyncClient, sample_project_data, sample_txt_content, mock_chromadb
    ):
        """Test getting document processing status."""
        # Create a project
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Upload a document
        with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
            mock_process.return_value = (
                [MagicMock(text="Test content", chunk_index=0, page_number=1)],
                1
            )

            with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                mock_add_chunks.return_value = 1

                files = {"file": ("test.txt", io.BytesIO(sample_txt_content), "text/plain")}
                upload_response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        document_id = upload_response.json()["id"]

        # Get status
        response = await client.get(f"/api/documents/{document_id}/status")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == document_id
        assert data["status"] == "ready"

    @pytest.mark.asyncio
    async def test_list_documents(self, client: AsyncClient):
        """Test listing all documents."""
        response = await client.get("/api/documents/")

        assert response.status_code == 200
        assert isinstance(response.json(), list)


class TestDocumentValidation:
    """Tests for document validation."""

    @pytest.mark.asyncio
    async def test_upload_empty_file(self, client: AsyncClient, sample_project_data):
        """Test uploading an empty file."""
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        files = {"file": ("empty.txt", io.BytesIO(b""), "text/plain")}
        response = await client.post(f"/api/projects/{project_id}/documents", files=files)

        # Empty files should still be accepted (backend handles validation)
        assert response.status_code in [200, 400]

    @pytest.mark.asyncio
    async def test_upload_to_nonexistent_project(self, client: AsyncClient, sample_txt_content):
        """Test uploading to a non-existent project."""
        fake_project_id = "00000000-0000-0000-0000-000000000000"

        files = {"file": ("test.txt", io.BytesIO(sample_txt_content), "text/plain")}
        response = await client.post(f"/api/projects/{fake_project_id}/documents", files=files)

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_supported_file_types(self, client: AsyncClient, sample_project_data):
        """Test that supported file types are documented correctly."""
        supported_types = ["pdf", "docx", "txt", "md"]

        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        for file_type in supported_types:
            content = b"Test content"
            if file_type == "pdf":
                # Skip PDF as it needs valid PDF content
                continue

            with patch("routers.projects.process_document", new_callable=AsyncMock) as mock_process:
                mock_process.return_value = (
                    [MagicMock(text="Test content", chunk_index=0, page_number=1)],
                    1
                )

                with patch("routers.projects.add_document_chunks") as mock_add_chunks:
                    mock_add_chunks.return_value = 1

                    files = {"file": (f"test.{file_type}", io.BytesIO(content), "application/octet-stream")}
                    response = await client.post(f"/api/projects/{project_id}/documents", files=files)

                    assert response.status_code == 200, f"Failed for {file_type}"
