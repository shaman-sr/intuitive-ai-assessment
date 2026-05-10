"""
CloudProvider abstract base class — the contract for all cloud providers.

This is the core of the plug-and-play architecture. Any cloud provider
(OpenStack, AWS, GCP, mock) must implement this interface. The service
layer programs against this ABC, never against a concrete provider.

Why an ABC (Abstract Base Class)?
- Enforces the contract at class definition time (not at runtime)
- IDE autocomplete and type checking work across all providers
- A new developer knows exactly what methods to implement
- Prevents accidentally missing a method
"""

from abc import ABC, abstractmethod

from vm_manager.providers.schemas import InstanceConfig, ProviderResult, ProviderStatus


class CloudProvider(ABC):
    """
    Abstract interface for cloud compute providers.

    To add support for a new cloud platform, create a class that
    inherits from CloudProvider and implements all abstract methods.

    Example:
        class AWSProvider(CloudProvider):
            async def create_instance(self, config):
                # boto3.client('ec2').run_instances(...)
                ...
    """

    @abstractmethod
    async def create_instance(self, config: InstanceConfig) -> ProviderResult:
        """
        Create a new VM instance.

        Args:
            config: Normalized instance configuration (name, flavor, image, etc.)

        Returns:
            ProviderResult with success status and provider-specific instance ID.
        """
        ...

    @abstractmethod
    async def delete_instance(self, instance_id: str) -> ProviderResult:
        """
        Delete/terminate a VM instance.

        Args:
            instance_id: The provider-specific instance identifier.

        Returns:
            ProviderResult with success status.
        """
        ...

    @abstractmethod
    async def perform_action(
        self, instance_id: str, action: str, **kwargs: str
    ) -> ProviderResult:
        """
        Perform a lifecycle action on a VM instance.

        Args:
            instance_id: The provider-specific instance identifier.
            action: The lifecycle action (start, stop, pause, etc.)
            **kwargs: Additional action-specific parameters (e.g., reboot type).

        Returns:
            ProviderResult with success status and new state info.
        """
        ...

    @abstractmethod
    async def get_instance_status(self, instance_id: str) -> ProviderStatus:
        """
        Get the current status of an instance from the provider.

        Args:
            instance_id: The provider-specific instance identifier.

        Returns:
            ProviderStatus with normalized state information.
        """
        ...
