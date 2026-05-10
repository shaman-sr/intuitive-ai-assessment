"""Integration tests — full HTTP request/response cycles."""

import pytest
from httpx import AsyncClient


class TestHealthEndpoint:
    """Tests for GET /api/v1/health."""

    async def test_health_check(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["provider"] == "mock"

    async def test_health_no_auth_required(self, client: AsyncClient) -> None:
        """Health endpoint should work without API key."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200


class TestAuthMiddleware:
    """Tests for API key authentication."""

    async def test_missing_api_key_returns_401(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/vms")
        assert response.status_code == 401
        assert "unauthorized" in response.json()["error"]

    async def test_invalid_api_key_returns_401(self, client: AsyncClient) -> None:
        response = await client.get(
            "/api/v1/vms", headers={"X-API-Key": "wrong-key"}
        )
        assert response.status_code == 401

    async def test_valid_api_key_succeeds(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.get("/api/v1/vms", headers=auth_headers)
        assert response.status_code == 200


class TestCreateVM:
    """Tests for POST /api/v1/vms."""

    async def test_create_vm_success(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        assert response.status_code == 202
        data = response.json()
        assert data["name"] == "test-vm"
        assert data["status"] == "BUILD"
        assert data["id"] is not None

    async def test_create_vm_with_metadata(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/v1/vms",
            json={
                "name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04",
                "metadata": {"env": "staging"},
            },
            headers=auth_headers,
        )
        assert response.status_code == 202
        assert response.json()["metadata"] == {"env": "staging"}

    async def test_create_vm_invalid_body(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/v1/vms",
            json={"name": ""},
            headers=auth_headers,
        )
        assert response.status_code == 422

    async def test_response_includes_request_id(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        assert "X-Request-ID" in response.headers


class TestListVMs:
    """Tests for GET /api/v1/vms."""

    async def test_list_empty(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.get("/api/v1/vms", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0

    async def test_list_with_vms(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create two VMs
        await client.post(
            "/api/v1/vms",
            json={"name": "vm-1", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        await client.post(
            "/api/v1/vms",
            json={"name": "vm-2", "flavor": "m1.large", "image": "centos-9"},
            headers=auth_headers,
        )

        response = await client.get("/api/v1/vms", headers=auth_headers)
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2


class TestGetVM:
    """Tests for GET /api/v1/vms/{vm_id}."""

    async def test_get_existing_vm(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        create_resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = create_resp.json()["id"]

        response = await client.get(f"/api/v1/vms/{vm_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == vm_id

    async def test_get_nonexistent_vm_returns_404(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.get("/api/v1/vms/nonexistent", headers=auth_headers)
        assert response.status_code == 404
        assert response.json()["error"] == "vm_not_found"


class TestDeleteVM:
    """Tests for DELETE /api/v1/vms/{vm_id}."""

    async def test_delete_vm(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        create_resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = create_resp.json()["id"]

        response = await client.delete(f"/api/v1/vms/{vm_id}", headers=auth_headers)
        assert response.status_code == 204

        # Verify it's gone
        get_resp = await client.get(f"/api/v1/vms/{vm_id}", headers=auth_headers)
        assert get_resp.status_code == 404


class TestVMActions:
    """Tests for POST /api/v1/vms/{vm_id}/actions."""

    async def _create_active_vm(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> str:
        """Helper: create a VM and make it ACTIVE."""
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        # Stop action on BUILD state will fail; we'll test valid transitions
        # by using the actions endpoint with proper states
        return vm_id

    async def test_invalid_action_returns_409(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        # VM is in BUILD — can't start it
        action_resp = await client.post(
            f"/api/v1/vms/{vm_id}/actions",
            json={"action": "start"},
            headers=auth_headers,
        )
        assert action_resp.status_code == 409

    async def test_action_on_nonexistent_vm_returns_404(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/v1/vms/nonexistent/actions",
            json={"action": "start"},
            headers=auth_headers,
        )
        assert response.status_code == 404

    async def test_invalid_action_name_returns_422(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        response = await client.post(
            f"/api/v1/vms/{vm_id}/actions",
            json={"action": "fly_away"},
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestActionHistory:
    """Tests for GET /api/v1/vms/{vm_id}/actions."""

    async def test_action_history_after_create(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        history_resp = await client.get(
            f"/api/v1/vms/{vm_id}/actions", headers=auth_headers
        )
        assert history_resp.status_code == 200
        logs = history_resp.json()
        assert len(logs) >= 1
        assert logs[0]["action"] == "create"


class TestMetadataUpdate:
    """Tests for PATCH /api/v1/vms/{vm_id}/metadata."""

    async def test_update_metadata(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "test-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        patch_resp = await client.patch(
            f"/api/v1/vms/{vm_id}/metadata",
            json={"metadata": {"env": "production", "team": "infra"}},
            headers=auth_headers,
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["metadata"]["env"] == "production"
