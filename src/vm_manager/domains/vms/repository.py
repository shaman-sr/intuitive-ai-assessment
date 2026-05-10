"""
Repository layer — data access for the VM domain.

Encapsulates all database operations so the service layer never
touches SQLAlchemy directly. Swapping the database only requires
changing this file.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vm_manager.domains.vms.models import ActionLog, VM


class VMRepository:
    """Data access layer for VM and ActionLog tables."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, vm: VM) -> VM:
        """Insert a new VM record."""
        self._session.add(vm)
        await self._session.flush()
        return vm

    async def get_by_id(self, vm_id: str) -> VM | None:
        """Get a VM by its ID. Returns None if not found."""
        result = await self._session.execute(select(VM).where(VM.id == vm_id))
        return result.scalar_one_or_none()

    async def list_all(
        self, status_filter: str | None = None,
    ) -> tuple[list[VM], int]:
        """List all VMs, optionally filtered by status."""
        query = select(VM).where(VM.status != "DELETED")
        if status_filter:
            query = query.where(VM.status == status_filter)

        count_result = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar_one()

        query = query.order_by(VM.created_at.desc())
        result = await self._session.execute(query)
        vms = list(result.scalars().all())
        return vms, total

    async def update(self, vm: VM, **updates: str | int | dict | None) -> VM:  # type: ignore[type-arg]
        """Update a VM record with the given fields."""
        for field_name, value in updates.items():
            if hasattr(vm, field_name):
                setattr(vm, field_name, value)
        vm.updated_at = datetime.now(UTC)
        await self._session.flush()
        return vm

    async def delete(self, vm: VM) -> None:
        """Soft-delete a VM (mark as DELETED)."""
        vm.status = "DELETED"
        vm.task_state = None
        vm.power_state = 0
        vm.updated_at = datetime.now(UTC)
        await self._session.flush()

    async def create_action_log(self, log: ActionLog) -> ActionLog:
        """Insert a new action log entry."""
        self._session.add(log)
        await self._session.flush()
        return log

    async def get_action_logs(self, vm_id: str) -> list[ActionLog]:
        """Get all action logs for a VM, newest first."""
        result = await self._session.execute(
            select(ActionLog)
            .where(ActionLog.vm_id == vm_id)
            .order_by(ActionLog.created_at.desc())
        )
        return list(result.scalars().all())
