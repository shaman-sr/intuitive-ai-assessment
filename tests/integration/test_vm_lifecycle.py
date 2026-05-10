"""Integration tests for complete VM lifecycle flows."""

from httpx import AsyncClient


class TestFullLifecycle:
    """End-to-end lifecycle: create → actions → delete."""

    async def test_create_and_delete(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Create a VM and then delete it."""
        # Create
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "lifecycle-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        assert resp.status_code == 202
        vm_id = resp.json()["id"]

        # Delete
        del_resp = await client.delete(f"/api/v1/vms/{vm_id}", headers=auth_headers)
        assert del_resp.status_code == 204

        # Verify deleted
        get_resp = await client.get(f"/api/v1/vms/{vm_id}", headers=auth_headers)
        assert get_resp.status_code == 404

    async def test_create_list_get_flow(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Create VMs, list them, get details."""
        # Create two VMs
        vm_ids = []
        for name in ["vm-alpha", "vm-beta"]:
            resp = await client.post(
                "/api/v1/vms",
                json={"name": name, "flavor": "m1.small", "image": "ubuntu-22.04"},
                headers=auth_headers,
            )
            vm_ids.append(resp.json()["id"])

        # List — should see both
        list_resp = await client.get("/api/v1/vms", headers=auth_headers)
        assert list_resp.json()["total"] == 2

        # Get details for each
        for vm_id in vm_ids:
            get_resp = await client.get(f"/api/v1/vms/{vm_id}", headers=auth_headers)
            assert get_resp.status_code == 200
            data = get_resp.json()
            assert "valid_actions" in data

    async def test_metadata_workflow(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Create VM → set metadata → update metadata."""
        # Create with initial metadata
        resp = await client.post(
            "/api/v1/vms",
            json={
                "name": "meta-vm", "flavor": "m1.small", "image": "ubuntu-22.04",
                "metadata": {"env": "dev"},
            },
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]
        assert resp.json()["metadata"] == {"env": "dev"}

        # Update metadata (merge)
        patch_resp = await client.patch(
            f"/api/v1/vms/{vm_id}/metadata",
            json={"metadata": {"team": "platform", "env": "staging"}},
            headers=auth_headers,
        )
        meta = patch_resp.json()["metadata"]
        assert meta["team"] == "platform"
        assert meta["env"] == "staging"  # Overwritten

    async def test_action_history_tracks_operations(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Verify that action history records all operations."""
        # Create
        resp = await client.post(
            "/api/v1/vms",
            json={"name": "audit-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )
        vm_id = resp.json()["id"]

        # Check history
        history = await client.get(
            f"/api/v1/vms/{vm_id}/actions", headers=auth_headers
        )
        actions = [log["action"] for log in history.json()]
        assert "create" in actions

    async def test_status_filter(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Filter VMs by status."""
        # Create a VM (will be in BUILD)
        await client.post(
            "/api/v1/vms",
            json={"name": "filter-vm", "flavor": "m1.small", "image": "ubuntu-22.04"},
            headers=auth_headers,
        )

        # Filter for BUILD
        resp = await client.get(
            "/api/v1/vms?status=BUILD", headers=auth_headers
        )
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["status"] == "BUILD"

        # Filter for ACTIVE (should be empty)
        resp = await client.get(
            "/api/v1/vms?status=ACTIVE", headers=auth_headers
        )
        assert resp.json()["total"] == 0
