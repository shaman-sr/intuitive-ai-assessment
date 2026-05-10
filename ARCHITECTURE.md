# Architecture & Design Decisions

This document provides a deep dive into the architectural decisions behind the VM Lifecycle Management API.

## Table of Contents

- [Layered Architecture](#layered-architecture)
- [Provider Adapter Pattern](#provider-adapter-pattern)
- [VM State Machine](#vm-state-machine)
- [Repository Pattern](#repository-pattern)
- [Error Handling Philosophy](#error-handling-philosophy)
- [Authentication Strategy](#authentication-strategy)
- [Database Design](#database-design)
- [Testing Strategy](#testing-strategy)

---

## Layered Architecture

### What and Why

The application follows a strict 4-layer architecture:

```
Router → Service → Provider → Repository
```

Each layer has a single responsibility and only communicates with the layer directly below it. This design was chosen over alternatives like:

| Alternative | Why Not |
|---|---|
| **Fat Controller** (everything in routes) | Untestable, unmaintainable beyond ~5 endpoints |
| **Two-layer** (Controller + Service) | Service becomes a god class mixing business logic, DB, and cloud calls |
| **Microservices** | Over-engineered for a PoC; adds network complexity |

### Layer Responsibilities

- **Router Layer** (`router.py`): HTTP-only concerns — extract request data, call service, return response. No business logic.
- **Service Layer** (`service.py`): Business logic orchestration — validates state machine rules, coordinates between provider and repository, records audit trail.
- **Provider Layer** (`providers/`): Cloud infrastructure abstraction — translates between our domain model and cloud-specific APIs.
- **Repository Layer** (`repository.py`): Data persistence — encapsulates all database queries. Swapping the database means changing only this file.

---

## Provider Adapter Pattern

### The Problem

We need the cloud backend to be swappable: mock for development, OpenStack for production, AWS for future use. The business logic must remain unchanged regardless of which cloud is behind it.

### The Solution: Adapter + Factory

```python
# 1. Abstract interface (the contract)
class CloudProvider(ABC):
    async def create_instance(self, config) -> ProviderResult: ...
    async def delete_instance(self, id) -> ProviderResult: ...
    async def perform_action(self, id, action) -> ProviderResult: ...
    async def get_instance_status(self, id) -> ProviderStatus: ...

# 2. Concrete adapter (one per cloud)
class MockProvider(CloudProvider): ...      # Simulated
class OpenStackProvider(CloudProvider): ... # Future: openstacksdk
class AWSProvider(CloudProvider): ...       # Future: boto3

# 3. Factory (runtime selection)
def get_cloud_provider() -> CloudProvider:
    match settings.CLOUD_PROVIDER:
        case "mock": return MockProvider()
        case "openstack": return OpenStackProvider()
```

### Why This Pattern?

- **Open/Closed Principle**: Adding a provider means adding a file, not editing existing code
- **Industry Standard**: Terraform providers, Kubernetes CSI drivers, and Apache Libcloud all use this pattern
- **Testability**: Inject `MockProvider` in tests without touching the service layer
- **Type Safety**: ABC enforces the contract at class definition time

### Alternatives Considered

| Pattern | Verdict |
|---|---|
| **Strategy + Registry** (decorator-based auto-discovery) | Viable, but adds "magic" — harder to trace for 2-3 providers |
| **Simple DI** (pass functions, no ABC) | No contract enforcement; no IDE autocomplete across providers |
| **Config-driven if/else in service** | Violates Open/Closed; service becomes unmanageable |

---

## VM State Machine

### Design

The state machine is modeled as an explicit transition table — a dictionary mapping `action → {source_state: target_state}`. This mirrors OpenStack Nova's real VM state machine.

```
BUILD → ACTIVE → SHUTOFF/PAUSED/SUSPENDED/SHELVED
                ↗ (start/unpause/resume/unshelve)
ERROR → ACTIVE (rebuild)
Any   → DELETED (delete)
```

### Why Explicit Over Implicit?

- **Auditability**: You can read the entire state machine in one place
- **Validation**: Invalid transitions are caught before any cloud API call
- **Extensibility**: Adding a new state or transition is a one-line dictionary edit
- **Documentation**: The transition table IS the documentation

### Error Handling

Invalid transitions return `409 Conflict` with a message explaining what's wrong and what actions are valid. The API response includes `valid_actions` for every VM, so clients always know what they can do.

---

## Repository Pattern

### What

All database operations go through `VMRepository` — a class with methods like `create()`, `get_by_id()`, `list_all()`, `update()`, `delete()`.

### Why

- **Swappable database**: The service never sees SQLAlchemy. To switch from SQLite to PostgreSQL, change `DATABASE_URL`. To switch from SQLAlchemy to a different ORM, only `repository.py` changes.
- **Testable**: In unit tests, you can mock the repository to test business logic without a database.
- **Consistent**: All queries follow the same patterns, making them predictable.

### Soft Delete

VMs are soft-deleted (marked as `DELETED`) rather than physically removed. This preserves the audit trail and allows recovery.

---

## Error Handling Philosophy

### Domain Exceptions → HTTP Status Codes

Every domain error maps to a specific HTTP status code:

| Exception | HTTP Status | When |
|---|---|---|
| `VMNotFoundError` | 404 | VM doesn't exist |
| `InvalidStateTransitionError` | 409 | Action invalid for current state |
| `InvalidRequestError` | 400 | Bad request payload |
| `ProviderError` | 502 | Cloud provider backend failed |

### Structured Error Responses

All errors return a consistent JSON shape:

```json
{
  "error": "invalid_state_transition",
  "message": "Cannot perform 'start' on VM 'abc-123' in state 'ACTIVE'",
  "detail": "Action 'start' is not valid when the VM is in 'ACTIVE' state."
}
```

---

## Authentication Strategy

### Current: API Key (Placeholder)

The middleware checks for an `X-API-Key` header and validates it against a configured value. This is intentionally simple — it demonstrates the auth pattern without over-engineering.

### Future: JWT/OAuth2

Production auth would involve:
- JWT tokens from an identity provider (Keystone for OpenStack)
- Token validation middleware
- Role-based access control (RBAC)
- Tenant/project scoping

The middleware architecture supports this swap cleanly.

---

## Database Design

### Schema

Two tables:

**`vms`** — The virtual machines:
- `id` (UUID PK), `name`, `flavor`, `image`
- `status`, `task_state`, `power_state` (OpenStack-faithful state model)
- `ip_address`, `vm_metadata` (JSON), `provider_instance_id`
- `created_at`, `updated_at`

**`action_logs`** — Audit trail:
- `id` (UUID PK), `vm_id` (FK)
- `action`, `source_status`, `target_status`
- `detail`, `request_id`, `created_at`

### PostgreSQL Readiness

The database is swappable via `DATABASE_URL`:

```bash
# SQLite (PoC)
DATABASE_URL=sqlite+aiosqlite:///./vm_manager.db

# PostgreSQL (production)
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/vm_manager
```

SQLAlchemy's ORM ensures the same Python code works with both. For production PostgreSQL, add Alembic for schema migrations.

---

## Testing Strategy

### Three Levels

1. **Unit tests** — Test individual components in isolation:
   - State machine: all valid/invalid transitions
   - Schemas: Pydantic validation rules
   - Service: business logic with mocked dependencies

2. **Integration tests** — Full HTTP request/response cycles:
   - All endpoints with real FastAPI test client
   - Auth middleware enforcement
   - Error response shapes

3. **Lifecycle tests** — End-to-end workflows:
   - Create → action → delete flows
   - Metadata management
   - Status filtering

### Test Isolation

Each test gets:
- A fresh in-memory SQLite database
- A MockProvider with zero delay
- A clean FastAPI app with overridden dependencies

This ensures tests are fast (~0.3s for 62 tests), isolated, and deterministic.
