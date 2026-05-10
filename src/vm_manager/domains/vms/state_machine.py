"""
VM state machine — defines valid lifecycle transitions.

This module models OpenStack Nova's VM state machine. It enforces which
actions are valid in which states, preventing impossible transitions
(e.g., you can't "start" a VM that's already ACTIVE).

The state machine is the single source of truth for transition rules.
Both the service layer and the mock provider reference it.

OpenStack Nova VM States:
    BUILD     → VM is being provisioned
    ACTIVE    → VM is running
    SHUTOFF   → VM is stopped (powered off)
    PAUSED    → VM is paused (frozen in memory)
    SUSPENDED → VM is suspended (saved to disk)
    SHELVED   → VM is shelved (archived, resources freed)
    ERROR     → VM is in an error state
    DELETED   → VM has been terminated
"""

from vm_manager.core.exceptions import InvalidStateTransitionError

# All valid VM states
VM_STATES = frozenset({
    "BUILD",
    "ACTIVE",
    "SHUTOFF",
    "PAUSED",
    "SUSPENDED",
    "SHELVED",
    "ERROR",
    "DELETED",
})

# All valid lifecycle actions
VM_ACTIONS = frozenset({
    "start",
    "stop",
    "pause",
    "unpause",
    "suspend",
    "resume",
    "reboot",
    "shelve",
    "unshelve",
    "rebuild",
})

# Transition table: action → {valid_source_state: target_state}
# Read as: "To perform <action>, the VM must be in <source_state>,
#           and it will transition to <target_state>"
VALID_TRANSITIONS: dict[str, dict[str, str]] = {
    "start": {
        "SHUTOFF": "ACTIVE",
    },
    "stop": {
        "ACTIVE": "SHUTOFF",
    },
    "pause": {
        "ACTIVE": "PAUSED",
    },
    "unpause": {
        "PAUSED": "ACTIVE",
    },
    "suspend": {
        "ACTIVE": "SUSPENDED",
    },
    "resume": {
        "SUSPENDED": "ACTIVE",
    },
    "reboot": {
        "ACTIVE": "ACTIVE",
        "SHUTOFF": "ACTIVE",
    },
    "shelve": {
        "ACTIVE": "SHELVED",
    },
    "unshelve": {
        "SHELVED": "ACTIVE",
    },
    "rebuild": {
        "ERROR": "ACTIVE",
    },
}


def validate_transition(vm_id: str, current_status: str, action: str) -> str:
    """
    Validate a state transition and return the target state.

    Args:
        vm_id: VM identifier (for error messages).
        current_status: The VM's current state.
        action: The lifecycle action to perform.

    Returns:
        The target state after the action.

    Raises:
        InvalidStateTransitionError: If the action is not valid for the current state.
    """
    if action not in VALID_TRANSITIONS:
        raise InvalidStateTransitionError(
            vm_id=vm_id,
            current_status=current_status,
            action=action,
        )

    source_map = VALID_TRANSITIONS[action]

    if current_status not in source_map:
        raise InvalidStateTransitionError(
            vm_id=vm_id,
            current_status=current_status,
            action=action,
        )

    return source_map[current_status]


def get_valid_actions(current_status: str) -> list[str]:
    """
    Get all actions that are valid for the given state.

    Args:
        current_status: The VM's current state.

    Returns:
        List of valid action names.
    """
    valid = []
    for action, source_map in VALID_TRANSITIONS.items():
        if current_status in source_map:
            valid.append(action)
    return sorted(valid)
