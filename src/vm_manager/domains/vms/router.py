"""
VM API Router — thin HTTP handlers.

Each endpoint does only three things:
1. Extract request data (path params, query params, body)
2. Call the service layer
3. Return the response

No business logic, no database access, no provider calls.
That's the service's job.
"""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from vm_manager.core.config import Settings, get_settings
from vm_manager.db.session import get_db_session
from vm_manager.domains.vms.repository import VMRepository
from vm_manager.domains.vms.schemas import (
    ActionLogResponse,
    ErrorResponse,
    HealthResponse,
    VMActionRequest,
    VMCreateRequest,
    VMListResponse,
    VMMetadataUpdateRequest,
    VMResponse,
)
from vm_manager.domains.vms.service import VMService
from vm_manager.domains.vms.state_machine import get_valid_actions
from vm_manager.providers.base import CloudProvider
from vm_manager.providers.factory import get_cloud_provider

router = APIRouter(prefix="/api/v1", tags=["VMs"])


def _get_service(
    db: AsyncSession = Depends(get_db_session),
    provider: CloudProvider = Depends(get_cloud_provider),
) -> VMService:
    """FastAPI dependency that assembles the service with its dependencies."""
    return VMService(repository=VMRepository(db), provider=provider)


def _vm_to_response(vm) -> VMResponse:  # type: ignore[no-untyped-def]
    """Convert a VM ORM model to a response schema."""
    return VMResponse(
        id=vm.id,
        name=vm.name,
        flavor=vm.flavor,
        image=vm.image,
        status=vm.status,
        task_state=vm.task_state,
        power_state=vm.power_state,
        ip_address=vm.ip_address,
        metadata=vm.vm_metadata or {},
        valid_actions=get_valid_actions(vm.status),
        created_at=vm.created_at,
        updated_at=vm.updated_at,
    )


# ──────────────────────────────────────────────
# Health Check
# ──────────────────────────────────────────────


@router.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Health check",
)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Check if the API is running and return basic system info."""
    return HealthResponse(
        status="healthy",
        version=settings.APP_VERSION,
        provider=settings.CLOUD_PROVIDER,
    )


# ──────────────────────────────────────────────
# VM CRUD + Lifecycle
# ──────────────────────────────────────────────


@router.post(
    "/vms",
    response_model=VMResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Create a new VM",
    responses={401: {"model": ErrorResponse}},
)
async def create_vm(
    request_body: VMCreateRequest,
    request: Request,
    service: VMService = Depends(_get_service),
) -> VMResponse:
    """
    Create a new virtual machine instance.

    The VM starts in BUILD state and transitions to ACTIVE once
    the provider finishes provisioning.

    Returns 202 Accepted because creation is asynchronous.
    """
    request_id = getattr(request.state, "request_id", None)
    vm = await service.create_vm(request_body, request_id=request_id)
    return _vm_to_response(vm)


@router.get(
    "/vms",
    response_model=VMListResponse,
    summary="List all VMs",
)
async def list_vms(
    status_filter: str | None = Query(
        None, alias="status", description="Filter by VM status"
    ),
    service: VMService = Depends(_get_service),
) -> VMListResponse:
    """List all virtual machines, optionally filtered by status."""
    vms, total = await service.list_vms(status_filter=status_filter)
    return VMListResponse(
        items=[_vm_to_response(vm) for vm in vms],
        total=total,
    )


@router.get(
    "/vms/{vm_id}",
    response_model=VMResponse,
    summary="Get VM details",
    responses={404: {"model": ErrorResponse}},
)
async def get_vm(
    vm_id: str,
    service: VMService = Depends(_get_service),
) -> VMResponse:
    """Get detailed information about a specific VM."""
    vm = await service.get_vm(vm_id)
    return _vm_to_response(vm)


@router.delete(
    "/vms/{vm_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a VM",
    responses={404: {"model": ErrorResponse}},
)
async def delete_vm(
    vm_id: str,
    request: Request,
    service: VMService = Depends(_get_service),
) -> None:
    """Delete (terminate) a virtual machine."""
    request_id = getattr(request.state, "request_id", None)
    await service.delete_vm(vm_id, request_id=request_id)


@router.post(
    "/vms/{vm_id}/actions",
    response_model=VMResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Perform a lifecycle action",
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def perform_action(
    vm_id: str,
    request_body: VMActionRequest,
    request: Request,
    service: VMService = Depends(_get_service),
) -> VMResponse:
    """
    Perform a lifecycle action on a VM (start, stop, pause, etc.).

    Returns 202 Accepted because actions are asynchronous.
    Returns 409 Conflict if the action is invalid for the current state.
    """
    request_id = getattr(request.state, "request_id", None)
    vm = await service.perform_action(vm_id, request_body, request_id=request_id)
    return _vm_to_response(vm)


@router.get(
    "/vms/{vm_id}/actions",
    response_model=list[ActionLogResponse],
    summary="Get action history",
    responses={404: {"model": ErrorResponse}},
)
async def get_action_history(
    vm_id: str,
    service: VMService = Depends(_get_service),
) -> list[ActionLogResponse]:
    """Get the audit trail of all actions performed on a VM."""
    logs = await service.get_action_history(vm_id)
    return [ActionLogResponse.model_validate(log) for log in logs]


@router.patch(
    "/vms/{vm_id}/metadata",
    response_model=VMResponse,
    summary="Update VM metadata",
    responses={404: {"model": ErrorResponse}},
)
async def update_metadata(
    vm_id: str,
    request_body: VMMetadataUpdateRequest,
    service: VMService = Depends(_get_service),
) -> VMResponse:
    """Merge new metadata into a VM's existing metadata."""
    vm = await service.update_metadata(vm_id, request_body)
    return _vm_to_response(vm)
