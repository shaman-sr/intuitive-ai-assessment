"""
Mock cloud provider — simulates VM lifecycle operations.

This provider faithfully models OpenStack Nova's VM state machine
with configurable delays, allowing full lifecycle testing without
any cloud infrastructure. It serves as:

1. The default provider for development and testing
2. A reference implementation for building real providers
3. A demo backend for the assessment

The mock maintains an in-memory store of instance states and uses
asyncio tasks to simulate asynchronous state transitions (e.g.,
a VM takes time to go from BUILD → ACTIVE).
"""

import asyncio
import random

from vm_manager.core.config import get_settings
from vm_manager.core.logging import get_logger
from vm_manager.providers.base import CloudProvider
from vm_manager.providers.schemas import InstanceConfig, ProviderResult, ProviderStatus

logger = get_logger(__name__)

# Maps actions to the state transitions they trigger
ACTION_STATE_MAP: dict[str, dict[str, str]] = {
    "start": {"source": "SHUTOFF", "target": "ACTIVE"},
    "stop": {"source": "ACTIVE", "target": "SHUTOFF"},
    "pause": {"source": "ACTIVE", "target": "PAUSED"},
    "unpause": {"source": "PAUSED", "target": "ACTIVE"},
    "suspend": {"source": "ACTIVE", "target": "SUSPENDED"},
    "resume": {"source": "SUSPENDED", "target": "ACTIVE"},
    "shelve": {"source": "ACTIVE", "target": "SHELVED"},
    "unshelve": {"source": "SHELVED", "target": "ACTIVE"},
    "reboot": {"source": "ACTIVE", "target": "ACTIVE"},
    "rebuild": {"source": "ERROR", "target": "ACTIVE"},
}

# Power state constants (matching OpenStack Nova)
POWER_STATE_MAP: dict[str, int] = {
    "NOSTATE": 0,
    "RUNNING": 1,
    "PAUSED": 3,
    "SHUTDOWN": 4,
    "CRASHED": 6,
    "SUSPENDED": 7,
}


def _status_to_power_state(status: str) -> int:
    """Map a VM status to its power state integer."""
    mapping: dict[str, int] = {
        "BUILD": POWER_STATE_MAP["NOSTATE"],
        "ACTIVE": POWER_STATE_MAP["RUNNING"],
        "SHUTOFF": POWER_STATE_MAP["SHUTDOWN"],
        "PAUSED": POWER_STATE_MAP["PAUSED"],
        "SUSPENDED": POWER_STATE_MAP["SUSPENDED"],
        "SHELVED": POWER_STATE_MAP["SHUTDOWN"],
        "ERROR": POWER_STATE_MAP["NOSTATE"],
        "DELETED": POWER_STATE_MAP["NOSTATE"],
    }
    return mapping.get(status, POWER_STATE_MAP["NOSTATE"])


def _generate_mock_ip() -> str:
    """Generate a realistic-looking private IP address."""
    return f"10.0.{random.randint(0, 255)}.{random.randint(2, 254)}"  # noqa: S311


class MockProvider(CloudProvider):
    """
    Simulated cloud provider for development and testing.

    Maintains an in-memory dictionary of instance states. Transitions
    happen after a configurable delay to simulate real cloud API behavior.
    """

    def __init__(self) -> None:
        self._instances: dict[str, dict[str, str | int | None]] = {}
        self._delay = get_settings().SIMULATE_DELAY_SECONDS
        self._background_tasks: set[asyncio.Task[None]] = set()

    async def create_instance(self, config: InstanceConfig) -> ProviderResult:
        """Simulate creating a VM. Starts in BUILD, transitions to ACTIVE after delay."""
        import uuid

        instance_id = str(uuid.uuid4())
        ip_address = _generate_mock_ip()

        # Store initial state
        self._instances[instance_id] = {
            "status": "BUILD",
            "task_state": "spawning",
            "power_state": POWER_STATE_MAP["NOSTATE"],
            "ip_address": ip_address,
        }

        logger.info(
            "mock_create_instance",
            instance_id=instance_id,
            name=config.name,
            flavor=config.flavor,
            image=config.image,
        )

        # Schedule background transition: BUILD → ACTIVE
        task = asyncio.create_task(
            self._delayed_transition(instance_id, "ACTIVE", "spawning")
        )
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

        return ProviderResult(
            success=True,
            instance_id=instance_id,
            message="Instance creation initiated",
            ip_address=ip_address,
            status="BUILD",
            power_state=POWER_STATE_MAP["NOSTATE"],
        )

    async def delete_instance(self, instance_id: str) -> ProviderResult:
        """Simulate deleting a VM."""
        if instance_id in self._instances:
            self._instances[instance_id]["status"] = "DELETED"
            self._instances[instance_id]["task_state"] = "deleting"
            self._instances[instance_id]["power_state"] = POWER_STATE_MAP["NOSTATE"]

            logger.info("mock_delete_instance", instance_id=instance_id)

            # Clean up after delay
            task = asyncio.create_task(self._delayed_cleanup(instance_id))
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)

        return ProviderResult(
            success=True,
            instance_id=instance_id,
            message="Instance deletion initiated",
            status="DELETED",
        )

    async def perform_action(
        self, instance_id: str, action: str, **kwargs: str
    ) -> ProviderResult:
        """Simulate performing a lifecycle action."""
        action_info = ACTION_STATE_MAP.get(action)
        if not action_info:
            return ProviderResult(
                success=False,
                instance_id=instance_id,
                message=f"Unknown action: {action}",
            )

        target_status = action_info["target"]
        task_state_name = f"{action.replace('un', 'un-')}ing"

        # Set transitional state
        if instance_id in self._instances:
            self._instances[instance_id]["task_state"] = task_state_name

        logger.info(
            "mock_perform_action",
            instance_id=instance_id,
            action=action,
            target_status=target_status,
        )

        # Schedule the transition
        task = asyncio.create_task(
            self._delayed_transition(instance_id, target_status, task_state_name)
        )
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

        return ProviderResult(
            success=True,
            instance_id=instance_id,
            message=f"Action '{action}' initiated",
            status=target_status,
            power_state=_status_to_power_state(target_status),
        )

    async def get_instance_status(self, instance_id: str) -> ProviderStatus:
        """Get the current simulated status of an instance."""
        instance = self._instances.get(instance_id)
        if not instance:
            return ProviderStatus(vm_state="UNKNOWN")

        power_state_raw = instance.get("power_state", 0)
        return ProviderStatus(
            vm_state=str(instance.get("status", "UNKNOWN")),
            task_state=str(instance["task_state"]) if instance.get("task_state") else None,
            power_state=int(power_state_raw) if power_state_raw is not None else 0,
            ip_address=str(instance.get("ip_address", "")),
        )

    async def _delayed_transition(
        self, instance_id: str, target_status: str, task_state: str
    ) -> None:
        """Simulate an async state transition after a delay."""
        await asyncio.sleep(self._delay)

        if instance_id in self._instances:
            self._instances[instance_id]["status"] = target_status
            self._instances[instance_id]["task_state"] = None
            self._instances[instance_id]["power_state"] = _status_to_power_state(target_status)

            logger.info(
                "mock_transition_complete",
                instance_id=instance_id,
                new_status=target_status,
            )

    async def _delayed_cleanup(self, instance_id: str) -> None:
        """Remove an instance from the store after deletion delay."""
        await asyncio.sleep(self._delay)
        self._instances.pop(instance_id, None)
        logger.info("mock_instance_cleaned_up", instance_id=instance_id)
