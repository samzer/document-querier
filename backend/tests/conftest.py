"""
Pytest configuration and fixtures for backend tests.
"""
import os
import sys

# Set test environment BEFORE importing any app modules
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["CHROMA_HOST"] = "localhost"
os.environ["CHROMA_PORT"] = "8000"

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import asyncio
from typing import AsyncGenerator
from unittest.mock import MagicMock, AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool

# Import service modules so they can be patched
import services.embedding_service
import services.llm_service
import services.summarizer
import services.document_processor


# Use in-memory SQLite for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_engine():
    """Create a test database engine."""
    from db.database import Base
    # Import models to register them with Base.metadata
    from models import db_models  # noqa: F401

    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async with async_session() as session:
        yield session


@pytest.fixture(scope="function")
async def client(test_engine) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with overridden database dependency."""
    from db.database import get_db
    from main import app

    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async def override_get_db():
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def mock_openai():
    """Mock OpenAI client for testing."""
    with patch("services.llm_service.client") as mock_client, \
         patch("services.llm_service.async_client") as mock_async_client, \
         patch("services.summarizer.client") as mock_sum_client, \
         patch("services.summarizer.async_client") as mock_sum_async_client:

        # Mock synchronous response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "This is a test response."
        mock_client.chat.completions.create.return_value = mock_response
        mock_sum_client.chat.completions.create.return_value = mock_response

        # Mock async response
        async_mock_response = MagicMock()
        async_mock_response.choices = [MagicMock()]
        async_mock_response.choices[0].message.content = "This is a test response."
        mock_async_client.chat.completions.create = AsyncMock(return_value=async_mock_response)
        mock_sum_async_client.chat.completions.create = AsyncMock(return_value=async_mock_response)

        yield mock_client, mock_async_client


@pytest.fixture
def mock_chromadb():
    """Mock ChromaDB for testing."""
    with patch("services.embedding_service.chroma_client") as mock_chroma, \
         patch("services.embedding_service.embedding_model") as mock_model:

        # Mock collection
        mock_collection = MagicMock()
        mock_collection.add = MagicMock()
        mock_collection.query = MagicMock(return_value={
            "documents": [["Test document content"]],
            "metadatas": [[{"document_id": "test-id", "document_name": "test.pdf", "page_number": 1}]],
            "distances": [[0.1]]
        })
        mock_collection.get = MagicMock(return_value={
            "ids": ["test-chunk-1"],
            "documents": ["Test document content"],
            "metadatas": [{"document_id": "test-id", "document_name": "test.pdf", "page_number": 1}]
        })
        mock_collection.delete = MagicMock()

        mock_chroma.get_or_create_collection.return_value = mock_collection

        # Mock embedding model - return correct number of embeddings based on input
        import numpy as np
        def mock_encode(texts, **kwargs):
            return np.array([[0.1] * 384 for _ in texts])
        mock_model.encode.side_effect = mock_encode

        yield mock_chroma, mock_model


@pytest.fixture
def sample_pdf_content() -> bytes:
    """Generate sample PDF content for testing."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    import io

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    c.drawString(100, 750, "This is a test PDF document.")
    c.drawString(100, 730, "It contains sample text for testing.")
    c.showPage()
    c.save()

    return buffer.getvalue()


@pytest.fixture
def sample_txt_content() -> bytes:
    """Generate sample text content for testing."""
    return b"This is a test text document.\nIt contains sample text for testing purposes."


@pytest.fixture
def sample_project_data() -> dict:
    """Sample project data for testing."""
    return {
        "name": "Test Project",
        "description": "A test project for unit testing"
    }


@pytest.fixture
def sample_chat_message() -> dict:
    """Sample chat message data for testing."""
    return {
        "content": "What is the main topic of this document?",
        "document_ids": []
    }


@pytest.fixture
async def project_with_document(client, sample_project_data, sample_txt_content, mock_chromadb):
    """Create a project with a document for testing."""
    import io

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

    return {
        "project_id": project_id,
        "document_id": document_id
    }
