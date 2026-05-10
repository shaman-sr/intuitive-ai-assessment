"""
Pydantic schemas for the VM domain API.

These define the exact shape of request bodies and response payloads.
FastAPI uses them for automatic validation, serialization, and
OpenAPI documentation generation.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────


class VMAction(str, Enum):
    """Valid VM lifecycle actions."""

    START = "start"
    STOP = "stop"
    PAUSE = "pause"
    UNPAUSE = "unpause"
    SUSPEND = "suspend"
    RESUME = "resume"
    REBOOT = "reboot"
    SHELVE = "shelve"
    UNSHELVE = "unshelve"
    REBUILD = "rebuild"


class RebootType(str, Enum):
    """Reboot type options."""

    SOFT = "SOFT"
    HARD = "HARD"


class VMStatus(str, Enum):
    """VM lifecycle states (mirrors OpenStack Nova)."""

    BUILD = "BUILD"
    ACTIVE = "ACTIVE"
    SHUTOFF = "SHUTOFF"
    PAUSED = "PAUSED"
    SUSPENDED = "SUSPENDED"
    SHELVED = "SHELVED"
    ERROR = "ERROR"
    DELETED = "DELETED"


# ──────────────────────────────────────────────
# Request Schemas
# ──────────────────────────────────────────────


class VMCreateRequest(BaseModel):
    """Request body for creating a new VM."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Human-readable name for the VM",
        examples=["web-server-01"],
    )
    flavor: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Instance type/size (e.g., m1.small, m1.large)",
        examples=["m1.small"],
    )
    image: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="OS image to boot from (e.g., ubuntu-22.04)",
        examples=["ubuntu-22.04"],
    )
    metadata: dict[str, str] = Field(
        default_factory=dict,
        description="Key-value metadata to attach to the VM",
        examples=[{"environment": "staging", "team": "platform"}],
    )


class VMActionRequest(BaseModel):
    """Request body for performing a lifecycle action on a VM."""

    action: VMAction = Field(
        ...,
        description="The lifecycle action to perform",
        examples=["start"],
    )
    reboot_type: RebootType | None = Field(
        default=None,
        description="Type of reboot (only applicable when action is 'reboot')",
        examples=["SOFT"],
    )


class VMMetadataUpdateRequest(BaseModel):
    """Request body for updating VM metadata."""

    metadata: dict[str, str] = Field(
        ...,
        description="Key-value metadata to merge into existing metadata",
        examples=[{"environment": "production"}],
    )


# ──────────────────────────────────────────────
# Response Schemas
# ──────────────────────────────────────────────


class VMResponse(BaseModel):
    """Response schema for a single VM."""

    id: str = Field(..., description="Unique VM identifier (UUID)")
    name: str = Field(..., description="Human-readable VM name")
    flavor: str = Field(..., description="Instance type/size")
    image: str = Field(..., description="OS image name")
    status: VMStatus = Field(..., description="Current VM lifecycle state")
    task_state: str | None = Field(None, description="In-progress operation (if any)")
    power_state: int = Field(..., description="Power state integer (0=NOSTATE, 1=RUNNING, etc.)")
    ip_address: str | None = Field(None, description="Assigned IP address")
    metadata: dict[str, str] = Field(default_factory=dict, description="User-defined metadata")
    valid_actions: list[str] = Field(
        default_factory=list, description="Actions valid for current state"
    )
    created_at: datetime = Field(..., description="Creation timestamp (UTC)")
    updated_at: datetime = Field(..., description="Last update timestamp (UTC)")

    model_config = {"from_attributes": True}


class VMListResponse(BaseModel):
    """Response schema for listing VMs."""

    items: list[VMResponse] = Field(..., description="List of VMs")
    total: int = Field(..., description="Total number of VMs")


class ActionLogResponse(BaseModel):
    """Response schema for a single action log entry."""

    id: str = Field(..., description="Action log entry ID")
    vm_id: str = Field(..., description="VM this action was performed on")
    action: str = Field(..., description="The lifecycle action performed")
    source_status: str = Field(..., description="VM status before the action")
    target_status: str = Field(..., description="VM status after the action")
    detail: str | None = Field(None, description="Additional detail")
    request_id: str | None = Field(None, description="Correlation request ID")
    created_at: datetime = Field(..., description="When the action was performed")

    model_config = {"from_attributes": True}


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Service health status")
    version: str = Field(..., description="API version")
    provider: str = Field(..., description="Active cloud provider")


class ErrorResponse(BaseModel):
    """Structured error response."""

    error: str = Field(..., description="Error type identifier")
    message: str = Field(..., description="Human-readable error message")
    detail: str | None = Field(None, description="Additional error context")
