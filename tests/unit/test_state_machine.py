"""Unit tests for the VM state machine."""

import pytest

from vm_manager.core.exceptions import InvalidStateTransitionError
from vm_manager.domains.vms.state_machine import (
    VALID_TRANSITIONS,
    get_valid_actions,
    validate_transition,
)


class TestValidateTransition:
    """Tests for validate_transition()."""

    def test_start_from_shutoff(self) -> None:
        """Starting a stopped VM should transition to ACTIVE."""
        result = validate_transition("vm-1", "SHUTOFF", "start")
        assert result == "ACTIVE"

    def test_stop_from_active(self) -> None:
        """Stopping a running VM should transition to SHUTOFF."""
        result = validate_transition("vm-1", "ACTIVE", "stop")
        assert result == "SHUTOFF"

    def test_pause_from_active(self) -> None:
        result = validate_transition("vm-1", "ACTIVE", "pause")
        assert result == "PAUSED"

    def test_unpause_from_paused(self) -> None:
        result = validate_transition("vm-1", "PAUSED", "unpause")
        assert result == "ACTIVE"

    def test_suspend_from_active(self) -> None:
        result = validate_transition("vm-1", "ACTIVE", "suspend")
        assert result == "SUSPENDED"

    def test_resume_from_suspended(self) -> None:
        result = validate_transition("vm-1", "SUSPENDED", "resume")
        assert result == "ACTIVE"

    def test_reboot_from_active(self) -> None:
        result = validate_transition("vm-1", "ACTIVE", "reboot")
        assert result == "ACTIVE"

    def test_reboot_from_shutoff(self) -> None:
        result = validate_transition("vm-1", "SHUTOFF", "reboot")
        assert result == "ACTIVE"

    def test_shelve_from_active(self) -> None:
        result = validate_transition("vm-1", "ACTIVE", "shelve")
        assert result == "SHELVED"

    def test_unshelve_from_shelved(self) -> None:
        result = validate_transition("vm-1", "SHELVED", "unshelve")
        assert result == "ACTIVE"

    def test_rebuild_from_error(self) -> None:
        result = validate_transition("vm-1", "ERROR", "rebuild")
        assert result == "ACTIVE"

    def test_invalid_start_from_active_raises(self) -> None:
        """Cannot start an already running VM."""
        with pytest.raises(InvalidStateTransitionError) as exc_info:
            validate_transition("vm-1", "ACTIVE", "start")
        assert "vm-1" in str(exc_info.value.message)
        assert "ACTIVE" in str(exc_info.value.message)

    def test_invalid_stop_from_shutoff_raises(self) -> None:
        """Cannot stop an already stopped VM."""
        with pytest.raises(InvalidStateTransitionError):
            validate_transition("vm-1", "SHUTOFF", "stop")

    def test_invalid_pause_from_shutoff_raises(self) -> None:
        with pytest.raises(InvalidStateTransitionError):
            validate_transition("vm-1", "SHUTOFF", "pause")

    def test_unknown_action_raises(self) -> None:
        """Unknown actions should raise an error."""
        with pytest.raises(InvalidStateTransitionError):
            validate_transition("vm-1", "ACTIVE", "fly_to_moon")

    def test_all_valid_transitions_succeed(self) -> None:
        """Every transition in the table should succeed."""
        for action, source_map in VALID_TRANSITIONS.items():
            for source_state, target_state in source_map.items():
                result = validate_transition("test-vm", source_state, action)
                assert result == target_state, (
                    f"Expected {action} from {source_state} → {target_state}, got {result}"
                )


class TestGetValidActions:
    """Tests for get_valid_actions()."""

    def test_active_state_actions(self) -> None:
        actions = get_valid_actions("ACTIVE")
        assert "stop" in actions
        assert "pause" in actions
        assert "suspend" in actions
        assert "reboot" in actions
        assert "shelve" in actions
        # Should NOT include start (that's for SHUTOFF)
        assert "start" not in actions

    def test_shutoff_state_actions(self) -> None:
        actions = get_valid_actions("SHUTOFF")
        assert "start" in actions
        assert "reboot" in actions
        assert "stop" not in actions

    def test_error_state_actions(self) -> None:
        actions = get_valid_actions("ERROR")
        assert "rebuild" in actions
        assert len(actions) == 1

    def test_deleted_state_no_actions(self) -> None:
        actions = get_valid_actions("DELETED")
        assert actions == []

    def test_build_state_no_actions(self) -> None:
        actions = get_valid_actions("BUILD")
        assert actions == []
