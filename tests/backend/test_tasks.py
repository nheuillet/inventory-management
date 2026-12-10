"""
Tests for tasks API endpoints.
"""
import pytest


class TestTasksEndpoints:
    """Test suite for /api/tasks endpoints."""

    def _create(self, client, **overrides):
        payload = {"title": "Check stock", "priority": "high", "dueDate": "2025-12-01"}
        payload.update(overrides)
        return client.post("/api/tasks", json=payload)

    def test_get_tasks(self, client):
        """Test listing tasks returns a list."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_task(self, client):
        """Test creating a task."""
        response = self._create(client)
        assert response.status_code == 201
        task = response.json()
        assert task["title"] == "Check stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-12-01"
        assert task["status"] == "pending"
        assert isinstance(task["id"], str)

    def test_created_task_is_listed_first(self, client):
        """Test newest task comes first."""
        self._create(client, title="older")
        newest = self._create(client, title="newest").json()
        assert client.get("/api/tasks").json()[0]["id"] == newest["id"]

    def test_create_task_empty_title(self, client):
        """Test blank titles are rejected."""
        assert self._create(client, title="   ").status_code == 400

    def test_create_task_invalid_priority(self, client):
        """Test unknown priority is rejected."""
        assert self._create(client, priority="urgent").status_code == 400

    def test_create_task_missing_field(self, client):
        """Test missing dueDate gives a validation error."""
        response = client.post("/api/tasks", json={"title": "x"})
        assert response.status_code == 422

    def test_toggle_task(self, client):
        """Test toggling flips status both ways."""
        task_id = self._create(client).json()["id"]
        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "completed"
        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task removes it."""
        task_id = self._create(client).json()["id"]
        assert client.delete(f"/api/tasks/{task_id}").status_code == 200
        assert task_id not in [t["id"] for t in client.get("/api/tasks").json()]

    def test_toggle_nonexistent_task(self, client):
        """Test toggling an unknown task returns 404."""
        response = client.patch("/api/tasks/nope-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting an unknown task returns 404."""
        assert client.delete("/api/tasks/nope-999").status_code == 404
