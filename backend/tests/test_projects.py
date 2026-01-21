"""
Tests for project API endpoints.
"""
import pytest
from httpx import AsyncClient


class TestProjectEndpoints:
    """Tests for /api/projects/ endpoints."""

    @pytest.mark.asyncio
    async def test_create_project(self, client: AsyncClient, sample_project_data):
        """Test creating a new project."""
        response = await client.post("/api/projects/", json=sample_project_data)

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == sample_project_data["name"]
        assert data["description"] == sample_project_data["description"]
        assert "id" in data
        assert "created_at" in data
        assert data["document_count"] == 0

    @pytest.mark.asyncio
    async def test_create_project_minimal(self, client: AsyncClient):
        """Test creating a project with only required fields."""
        response = await client.post("/api/projects/", json={"name": "Minimal Project"})

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Minimal Project"
        assert data["description"] is None

    @pytest.mark.asyncio
    async def test_create_project_empty_name(self, client: AsyncClient):
        """Test creating a project with empty name fails."""
        response = await client.post("/api/projects/", json={"name": ""})

        # Should fail validation
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_list_projects_empty(self, client: AsyncClient):
        """Test listing projects when none exist."""
        response = await client.get("/api/projects/")

        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.asyncio
    async def test_list_projects(self, client: AsyncClient, sample_project_data):
        """Test listing projects after creating some."""
        # Create two projects
        await client.post("/api/projects/", json=sample_project_data)
        await client.post("/api/projects/", json={"name": "Second Project"})

        response = await client.get("/api/projects/")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    @pytest.mark.asyncio
    async def test_get_project(self, client: AsyncClient, sample_project_data):
        """Test getting a specific project."""
        # Create a project
        create_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = create_response.json()["id"]

        # Get the project
        response = await client.get(f"/api/projects/{project_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == project_id
        assert data["name"] == sample_project_data["name"]
        assert "documents" in data

    @pytest.mark.asyncio
    async def test_get_project_not_found(self, client: AsyncClient):
        """Test getting a non-existent project returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await client.get(f"/api/projects/{fake_id}")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_project(self, client: AsyncClient, sample_project_data):
        """Test updating a project."""
        # Create a project
        create_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = create_response.json()["id"]

        # Update the project
        update_data = {"name": "Updated Name", "description": "Updated description"}
        response = await client.put(f"/api/projects/{project_id}", json=update_data)

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"
        assert data["description"] == "Updated description"

    @pytest.mark.asyncio
    async def test_update_project_partial(self, client: AsyncClient, sample_project_data):
        """Test partially updating a project."""
        # Create a project
        create_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = create_response.json()["id"]

        # Update only the name
        response = await client.put(f"/api/projects/{project_id}", json={"name": "New Name"})

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "New Name"
        # Description should remain unchanged
        assert data["description"] == sample_project_data["description"]

    @pytest.mark.asyncio
    async def test_delete_project(self, client: AsyncClient, sample_project_data):
        """Test deleting a project."""
        # Create a project
        create_response = await client.post("/api/projects/", json=sample_project_data)
        project_id = create_response.json()["id"]

        # Delete the project
        response = await client.delete(f"/api/projects/{project_id}")
        assert response.status_code == 200

        # Verify it's deleted
        get_response = await client.get(f"/api/projects/{project_id}")
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_project_not_found(self, client: AsyncClient):
        """Test deleting a non-existent project returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await client.delete(f"/api/projects/{fake_id}")

        assert response.status_code == 404
