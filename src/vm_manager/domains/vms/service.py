"""
VM Service — business logic orchestrator.

This is the heart of the application. It:
1. Validates inputs against the state machine
2. Delegates to the cloud provider for infrastructure operations
3. Persists state via the repository
4. Records all actions in the audit log

The service knows nothing about HTTP (that's the router's job) or
SQL (that's the repository's job) or cloud APIs (that's the provider's job).
"""

from vm_manager.core.exceptions import VMNotFoundError
from vm_manager.core.logging import get_logger
from vm_manager.domains.vms.models import ActionLog, VM
from vm_manager.domains.vms.repository import VMRepository
from vm_manager.domains.vms.schemas import VMActionRequest, VMCreateRequest, VMMetadataUpdateRequest
from vm_manager.domains.vms.state_machine import validate_transition
from vm_manager.providers.base import CloudProvider
from vm_manager.providers.schemas import InstanceConfig

logger = get_logger(__name__)


class VMService:
    """Business logic for VM lifecycle management."""

    def __init__(self, repository: VMRepository, provider: CloudProvider) -> None:
        self._repo = repository
        self._provider = provider

    async def create_vm(self, request: VMCreateRequest, request_id: str | None = None) -> VM:
        """Create a new VM instance."""
        # 1. Ask the provider to create the instance
        provider_result = await self._provider.create_instance(
            InstanceConfig(
                name=request.name,
                flavor=request.flavor,
                image=request.image,
                metadata=request.metadata,
            )
        )

        # 2. Persist the VM record
        vm = VM(
            name=request.name,
            flavor=request.flavor,
            image=request.image,
            status="BUILD",
            task_state="spawning",
            power_state=provider_result.power_state,
            ip_address=provider_result.ip_address,
            vm_metadata=request.metadata,
            provider_instance_id=provider_result.instance_id,
        )
        vm = await self._repo.create(vm)

        # 3. Record the action
        await self._repo.create_action_log(ActionLog(
            vm_id=vm.id,
            action="create",
            source_status="NONE",
            target_status="BUILD",
            detail=f"Created VM '{request.name}' with flavor '{request.flavor}'",
            request_id=request_id,
        ))

        logger.info("vm_created", vm_id=vm.id, name=vm.name, status=vm.status)
        return vm

    async def get_vm(self, vm_id: str) -> VM:
        """Get a VM by ID. Raises VMNotFoundError if not found."""
        vm = await self._repo.get_by_id(vm_id)
        if vm is None or vm.status == "DELETED":
            raise VMNotFoundError(vm_id)

        # Sync status from provider if there's an in-progress task
        if vm.task_state and vm.provider_instance_id:
            provider_status = await self._provider.get_instance_status(
                vm.provider_instance_id
            )
            if provider_status.task_state is None and provider_status.vm_state != "UNKNOWN":
                vm = await self._repo.update(
                    vm,
                    status=provider_status.vm_state,
                    task_state=None,
                    power_state=provider_status.power_state,
                )

        return vm

    async def list_vms(self, status_filter: str | None = None) -> tuple[list[VM], int]:
        """List all VMs, optionally filtered by status."""
        return await self._repo.list_all(status_filter=status_filter)

    async def perform_action(
        self, vm_id: str, request: VMActionRequest, request_id: str | None = None
    ) -> VM:
        """Perform a lifecycle action on a VM."""
        vm = await self.get_vm(vm_id)

        # Validate the transition against the state machine
        target_status = validate_transition(vm_id, vm.status, request.action.value)

        # Ask the provider to perform the action
        await self._provider.perform_action(
            instance_id=vm.provider_instance_id or vm.id,
            action=request.action.value,
        )

        # Update local state
        source_status = vm.status
        vm = await self._repo.update(
            vm,
            status=target_status,
            task_state=f"{request.action.value}ing",
            power_state=self._status_to_power_state(target_status),
        )

        # Record the action
        await self._repo.create_action_log(ActionLog(
            vm_id=vm.id,
            action=request.action.value,
            source_status=source_status,
            target_status=target_status,
            request_id=request_id,
        ))

        logger.info(
            "vm_action_performed",
            vm_id=vm.id, action=request.action.value,
            source=source_status, target=target_status,
        )
        return vm

    async def delete_vm(self, vm_id: str, request_id: str | None = None) -> None:
        """Delete a VM (soft delete + provider cleanup)."""
        vm = await self.get_vm(vm_id)
        source_status = vm.status

        # Ask provider to delete
        if vm.provider_instance_id:
            await self._provider.delete_instance(vm.provider_instance_id)

        # Soft delete in DB
        await self._repo.delete(vm)

        # Record the action
        await self._repo.create_action_log(ActionLog(
            vm_id=vm.id,
            action="delete",
            source_status=source_status,
            target_status="DELETED",
            request_id=request_id,
        ))

        logger.info("vm_deleted", vm_id=vm.id)

    async def update_metadata(
        self, vm_id: str, request: VMMetadataUpdateRequest
    ) -> VM:
        """Merge new metadata into a VM's existing metadata."""
        vm = await self.get_vm(vm_id)
        existing = vm.vm_metadata or {}
        merged = {**existing, **request.metadata}
        vm = await self._repo.update(vm, vm_metadata=merged)
        logger.info("vm_metadata_updated", vm_id=vm.id)
        return vm

    async def get_action_history(self, vm_id: str) -> list[ActionLog]:
        """Get the action history for a VM."""
        # Verify VM exists
        await self.get_vm(vm_id)
        return await self._repo.get_action_logs(vm_id)

    @staticmethod
    def _status_to_power_state(status: str) -> int:
        """Map VM status to power state integer."""
        mapping = {
            "BUILD": 0, "ACTIVE": 1, "SHUTOFF": 4,
            "PAUSED": 3, "SUSPENDED": 7, "SHELVED": 4,
            "ERROR": 0, "DELETED": 0,
        }
        return mapping.get(status, 0)
