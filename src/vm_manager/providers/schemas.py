"""
Provider-level data transfer objects (DTOs).

These schemas normalize the data flowing between the service layer
and cloud providers. Every provider maps its cloud-specific responses
into these standard shapes, so the service layer never deals with
provider-specific data formats.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class InstanceConfig:
    """Normalized configuration for creating a VM instance."""

    name: str
    flavor: str
    image: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderResult:
    """Standardized result from a provider operation."""

    success: bool
    instance_id: str | None = None
    message: str = ""
    ip_address: str | None = None
    status: str = ""
    power_state: int = 0


@dataclass(frozen=True)
class ProviderStatus:
    """Normalized status information from a provider."""

    vm_state: str  # e.g., "ACTIVE", "SHUTOFF", "BUILD"
    task_state: str | None = None  # e.g., "spawning", "powering-off", None
    power_state: int = 0  # 0=NOSTATE, 1=RUNNING, 3=PAUSED, 4=SHUTDOWN
    ip_address: str | None = None
