"""
Tests for chat API endpoints.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import patch, AsyncMock, MagicMock
import json


class TestChatSessionEndpoints:
    """Tests for /api/chat/sessions endpoints."""

    @pytest.mark.asyncio
    async def test_create_chat_session(self, client: AsyncClient):
        """Test creating a new chat session."""
        response = await client.post("/api/chat/sessions", json={
            "title": "Test Chat Session"
        })

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Test Chat Session"
        assert "id" in data
        assert data["message_count"] == 0

    @pytest.mark.asyncio
    async def test_create_chat_session_with_project(self, client: AsyncClient, sample_project_data):
        """Test creating a chat session linked to a project."""
        # Create a project first
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        response = await client.post("/api/chat/sessions", json={
            "title": "Project Chat",
            "project_id": project_id
        })

        assert response.status_code == 200
        data = response.json()
        assert data["project_id"] == project_id

    @pytest.mark.asyncio
    async def test_create_chat_session_default_title(self, client: AsyncClient):
        """Test creating a chat session with default title."""
        response = await client.post("/api/chat/sessions", json={})

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "New Chat"

    @pytest.mark.asyncio
    async def test_get_chat_session(self, client: AsyncClient):
        """Test getting a chat session."""
        # Create a session
        create_response = await client.post("/api/chat/sessions", json={"title": "Test"})
        session_id = create_response.json()["id"]

        # Get the session
        response = await client.get(f"/api/chat/sessions/{session_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == session_id
        assert "messages" in data
        assert "documents" in data

    @pytest.mark.asyncio
    async def test_get_chat_session_not_found(self, client: AsyncClient):
        """Test getting a non-existent chat session."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await client.get(f"/api/chat/sessions/{fake_id}")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_chat_sessions(self, client: AsyncClient):
        """Test listing all chat sessions."""
        # Create a few sessions
        await client.post("/api/chat/sessions", json={"title": "Session 1"})
        await client.post("/api/chat/sessions", json={"title": "Session 2"})

        response = await client.get("/api/chat/sessions")

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2

    @pytest.mark.asyncio
    async def test_get_project_sessions(self, client: AsyncClient, sample_project_data):
        """Test getting chat sessions for a specific project."""
        # Create a project
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        # Create sessions for the project
        await client.post("/api/chat/sessions", json={
            "title": "Project Session 1",
            "project_id": project_id
        })
        await client.post("/api/chat/sessions", json={
            "title": "Project Session 2",
            "project_id": project_id
        })

        # Also create a session without project
        await client.post("/api/chat/sessions", json={"title": "Other Session"})

        response = await client.get(f"/api/chat/sessions/project/{project_id}")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        for session in data:
            assert session["project_id"] == project_id


class TestChatMessageEndpoints:
    """Tests for chat message endpoints."""

    @pytest.mark.asyncio
    async def test_send_message_streaming(self, client: AsyncClient, mock_openai, mock_chromadb):
        """Test sending a message and receiving streaming response."""
        # Create a session
        create_response = await client.post("/api/chat/sessions", json={"title": "Test"})
        session_id = create_response.json()["id"]

        # Mock streaming response
        async def mock_stream():
            yield json.dumps({"type": "status", "status": "searching"})
            yield json.dumps({"type": "status", "status": "generating"})
            yield json.dumps({"type": "content", "content": "This is "})
            yield json.dumps({"type": "content", "content": "a test response."})
            yield json.dumps({"type": "sources", "sources": []})
            yield json.dumps({"type": "done"})

        with patch("routers.chat.generate_streaming_response") as mock_generate:
            mock_generate.return_value = mock_stream()

            response = await client.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Hello", "document_ids": []}
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_send_message_to_nonexistent_session(self, client: AsyncClient):
        """Test sending a message to a non-existent session."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await client.post(
            f"/api/chat/sessions/{fake_id}/messages",
            json={"content": "Hello", "document_ids": []}
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_add_documents_to_session(self, client: AsyncClient):
        """Test adding documents to a chat session."""
        # Create a session
        create_response = await client.post("/api/chat/sessions", json={"title": "Test"})
        session_id = create_response.json()["id"]

        # Note: This would normally require existing documents
        # For this test, we just verify the endpoint works with empty list
        response = await client.post(
            f"/api/chat/sessions/{session_id}/documents",
            json={"document_ids": []}
        )

        assert response.status_code == 200


class TestChatFeatures:
    """Tests for specific chat features."""

    @pytest.mark.asyncio
    async def test_conversation_history_preserved(self, client: AsyncClient, mock_openai, mock_chromadb):
        """Test that conversation history is preserved across messages."""
        # Create a session
        create_response = await client.post("/api/chat/sessions", json={"title": "Test"})
        session_id = create_response.json()["id"]

        async def mock_stream():
            yield json.dumps({"type": "content", "content": "Response"})
            yield json.dumps({"type": "sources", "sources": []})
            yield json.dumps({"type": "done"})

        with patch("routers.chat.generate_streaming_response") as mock_generate:
            mock_generate.return_value = mock_stream()

            # Send first message
            await client.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "First message", "document_ids": []}
            )

        # Get session and check messages
        response = await client.get(f"/api/chat/sessions/{session_id}")
        data = response.json()

        # Should have at least the user message
        assert len(data["messages"]) >= 1

    @pytest.mark.asyncio
    async def test_session_message_count_updates(self, client: AsyncClient, sample_project_data, mock_openai, mock_chromadb):
        """Test that message count updates in session list."""
        # Create a project and session
        project_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = project_response.json()["id"]

        session_response = await client.post("/api/chat/sessions", json={
            "title": "Test",
            "project_id": project_id
        })
        session_id = session_response.json()["id"]

        async def mock_stream():
            yield json.dumps({"type": "content", "content": "Response"})
            yield json.dumps({"type": "sources", "sources": []})
            yield json.dumps({"type": "done"})

        with patch("routers.chat.generate_streaming_response") as mock_generate:
            mock_generate.return_value = mock_stream()

            await client.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Test message", "document_ids": []}
            )

        # Check project sessions
        response = await client.get(f"/api/chat/sessions/project/{project_id}")
        sessions = response.json()

        # Find our session
        session = next((s for s in sessions if s["id"] == session_id), None)
        assert session is not None
        assert session["message_count"] >= 1
