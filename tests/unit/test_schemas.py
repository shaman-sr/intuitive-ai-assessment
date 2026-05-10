"""Unit tests for Pydantic request/response schemas."""

import pytest
from pydantic import ValidationError

from vm_manager.domains.vms.schemas import VMActionRequest, VMCreateRequest


class TestVMCreateRequest:
    """Tests for VMCreateRequest validation."""

    def test_valid_request(self) -> None:
        req = VMCreateRequest(name="web-01", flavor="m1.small", image="ubuntu-22.04")
        assert req.name == "web-01"
        assert req.flavor == "m1.small"
        assert req.metadata == {}

    def test_with_metadata(self) -> None:
        req = VMCreateRequest(
            name="web-01", flavor="m1.small", image="ubuntu-22.04",
            metadata={"env": "prod"},
        )
        assert req.metadata == {"env": "prod"}

    def test_empty_name_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMCreateRequest(name="", flavor="m1.small", image="ubuntu-22.04")

    def test_missing_name_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMCreateRequest(flavor="m1.small", image="ubuntu-22.04")  # type: ignore[call-arg]

    def test_missing_flavor_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMCreateRequest(name="web-01", image="ubuntu-22.04")  # type: ignore[call-arg]

    def test_missing_image_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMCreateRequest(name="web-01", flavor="m1.small")  # type: ignore[call-arg]

    def test_name_too_long_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMCreateRequest(name="x" * 256, flavor="m1.small", image="ubuntu-22.04")


class TestVMActionRequest:
    """Tests for VMActionRequest validation."""

    def test_valid_action(self) -> None:
        req = VMActionRequest(action="start")
        assert req.action.value == "start"

    def test_invalid_action_rejected(self) -> None:
        with pytest.raises(ValidationError):
            VMActionRequest(action="fly")

    def test_reboot_with_type(self) -> None:
        req = VMActionRequest(action="reboot", reboot_type="SOFT")
        assert req.reboot_type is not None
        assert req.reboot_type.value == "SOFT"
