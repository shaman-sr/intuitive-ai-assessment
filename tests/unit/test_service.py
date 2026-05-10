"""Unit tests for the VM service layer."""

import pytest

from vm_manager.core.exceptions import InvalidStateTransitionError, VMNotFoundError
from vm_manager.domains.vms.repository import VMRepository
from vm_manager.domains.vms.schemas import VMActionRequest, VMCreateRequest
from vm_manager.domains.vms.service import VMService
from vm_manager.providers.mock_provider import MockProvider


@pytest.fixture
def service(db_session, mock_provider: MockProvider) -> VMService:  # type: ignore[no-untyped-def]
    """Provide a VMService with real repo and mock provider."""
    return VMService(
        repository=VMRepository(db_session),
        provider=mock_provider,
    )


class TestVMServiceCreate:
    """Tests for VMService.create_vm()."""

    async def test_create_vm_returns_build_status(self, service: VMService) -> None:
        vm = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        assert vm.name == "test-vm"
        assert vm.status == "BUILD"
        assert vm.flavor == "m1.small"
        assert vm.image == "ubuntu-22.04"
        assert vm.provider_instance_id is not None

    async def test_create_vm_records_action(self, service: VMService) -> None:
        vm = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        logs = await service.get_action_history(vm.id)
        assert len(logs) == 1
        assert logs[0].action == "create"
        assert logs[0].target_status == "BUILD"


class TestVMServiceGet:
    """Tests for VMService.get_vm()."""

    async def test_get_existing_vm(self, service: VMService) -> None:
        created = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        vm = await service.get_vm(created.id)
        assert vm.id == created.id

    async def test_get_nonexistent_vm_raises(self, service: VMService) -> None:
        with pytest.raises(VMNotFoundError):
            await service.get_vm("nonexistent-id")


class TestVMServiceActions:
    """Tests for VMService.perform_action()."""

    async def test_stop_active_vm(self, service: VMService) -> None:
        vm = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        # Manually set to ACTIVE (bypass BUILD state)
        vm.status = "ACTIVE"
        vm.task_state = None

        result = await service.perform_action(
            vm.id, VMActionRequest(action="stop")
        )
        assert result.status == "SHUTOFF"

    async def test_invalid_action_raises_conflict(self, service: VMService) -> None:
        vm = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        # VM is in BUILD state — can't start it
        vm.status = "BUILD"
        vm.task_state = None

        with pytest.raises(InvalidStateTransitionError):
            await service.perform_action(
                vm.id, VMActionRequest(action="start")
            )


class TestVMServiceDelete:
    """Tests for VMService.delete_vm()."""

    async def test_delete_vm(self, service: VMService) -> None:
        vm = await service.create_vm(
            VMCreateRequest(name="test-vm", flavor="m1.small", image="ubuntu-22.04")
        )
        await service.delete_vm(vm.id)

        with pytest.raises(VMNotFoundError):
            await service.get_vm(vm.id)
