"""
Provider factory — runtime cloud provider selection.

Uses the CLOUD_PROVIDER setting to instantiate the correct adapter.
This is the single point where the concrete provider is selected;
every other layer programs against the CloudProvider ABC.

To add a new provider:
1. Implement CloudProvider in a new file (e.g., openstack_provider.py)
2. Add a case here
3. Done — no other files need to change
"""

from functools import lru_cache

from vm_manager.core.config import get_settings
from vm_manager.core.logging import get_logger
from vm_manager.providers.base import CloudProvider
from vm_manager.providers.mock_provider import MockProvider

logger = get_logger(__name__)


@lru_cache
def get_cloud_provider() -> CloudProvider:
    """
    Get the configured cloud provider instance.

    Reads CLOUD_PROVIDER from settings and returns the corresponding
    adapter. Cached so the same instance is reused across the app.

    Returns:
        A CloudProvider implementation.

    Raises:
        NotImplementedError: If the requested provider isn't implemented yet.
        ValueError: If the provider name is unknown.
    """
    settings = get_settings()
    provider_name = settings.CLOUD_PROVIDER.lower()

    match provider_name:
        case "mock":
            logger.info("provider_selected", provider="MockProvider")
            return MockProvider()

        case "openstack":
            # TODO: Implement OpenStackProvider using openstacksdk
            # from vm_manager.providers.openstack_provider import OpenStackProvider
            # return OpenStackProvider(settings)
            raise NotImplementedError(
                "OpenStack provider is on the roadmap. "
                "Set CLOUD_PROVIDER=mock for development."
            )

        case "aws":
            # TODO: Implement AWSProvider using boto3
            # from vm_manager.providers.aws_provider import AWSProvider
            # return AWSProvider(settings)
            raise NotImplementedError(
                "AWS provider is on the roadmap. "
                "Set CLOUD_PROVIDER=mock for development."
            )

        case _:
            raise ValueError(
                f"Unknown cloud provider: '{provider_name}'. "
                f"Valid options: mock, openstack, aws"
            )
