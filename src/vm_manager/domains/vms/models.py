"""
SQLAlchemy ORM models for the VM domain.

Two tables:
- vms: The virtual machines themselves
- action_logs: Audit trail of every lifecycle action
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from vm_manager.db.base import Base


def _generate_uuid() -> str:
    """Generate a new UUID string."""
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(UTC)


class VM(Base):
    """
    Virtual Machine ORM model.

    Represents a VM instance with its current state, configuration,
    and metadata. Maps to the 'vms' table in the database.
    """

    __tablename__ = "vms"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    flavor: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="BUILD", index=True
    )
    task_state: Mapped[str | None] = mapped_column(String(50), nullable=True)
    power_state: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    vm_metadata: Mapped[dict | None] = mapped_column(  # type: ignore[type-arg]
        JSON, nullable=True, default=dict
    )
    provider_instance_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    def __repr__(self) -> str:
        return f"<VM(id={self.id}, name={self.name}, status={self.status})>"


class ActionLog(Base):
    """
    Action audit log ORM model.

    Records every lifecycle action performed on a VM for observability
    and audit trail purposes.
    """

    __tablename__ = "action_logs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_generate_uuid
    )
    vm_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    source_status: Mapped[str] = mapped_column(String(20), nullable=False)
    target_status: Mapped[str] = mapped_column(String(20), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def __repr__(self) -> str:
        return (
            f"<ActionLog(vm_id={self.vm_id}, action={self.action}, "
            f"{self.source_status} → {self.target_status})>"
        )
