"""
Domain exception hierarchy.

Each exception maps to a specific HTTP status code. The global exception
handler in middleware.py catches these and returns structured JSON errors.
"""


class VMManagerError(Exception):
    """Base exception for all VM Manager domain errors."""

    def __init__(self, message: str, detail: str | None = None) -> None:
        self.message = message
        self.detail = detail
        super().__init__(self.message)


class VMNotFoundError(VMManagerError):
    """Raised when a VM with the given ID does not exist. → HTTP 404"""

    def __init__(self, vm_id: str) -> None:
        super().__init__(
            message=f"VM '{vm_id}' not found",
            detail=f"No virtual machine exists with ID '{vm_id}'",
        )
        self.vm_id = vm_id


class InvalidStateTransitionError(VMManagerError):
    """Raised when a lifecycle action is invalid for the current VM state. → HTTP 409"""

    def __init__(self, vm_id: str, current_status: str, action: str) -> None:
        super().__init__(
            message=f"Cannot perform '{action}' on VM '{vm_id}' in state '{current_status}'",
            detail=(
                f"Action '{action}' is not valid when the VM is in '{current_status}' state. "
                f"Check the VM state machine for valid transitions."
            ),
        )
        self.vm_id = vm_id
        self.current_status = current_status
        self.action = action


class InvalidRequestError(VMManagerError):
    """Raised for invalid request payloads or parameters. → HTTP 400"""

    pass


class ProviderError(VMManagerError):
    """Raised when the cloud provider backend fails. → HTTP 502"""

    pass
