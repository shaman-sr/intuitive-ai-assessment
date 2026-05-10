# VM Lifecycle Management API

A production-grade REST API for managing virtual machine lifecycle operations, built with a **plug-and-play cloud provider architecture**. The backend can be swapped between OpenStack, AWS, or any cloud provider with zero changes to the API or business logic layers.

## ✨ Highlights

- **REST endpoints** covering full VM lifecycle (CRUD + actions + audit log + health)
- **Plug-and-play providers** — Adapter + Factory pattern for cloud backends
- **Faithful state machine** modeling OpenStack Nova's VM state transitions
- **Layered architecture** — Router → Service → Provider → Repository
- **Full test suite** — 62 tests (unit + integration), all passing
- **DevOps ready** — Docker, docker-compose, Makefile, GitHub Actions CI
- **Auto-generated docs** — Swagger UI + ReDoc at `/docs` and `/redoc`

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────┐
│  Router Layer        HTTP concerns only                  │
│  ↓                                                       │
│  Service Layer       Business logic + state machine       │
│  ↓                                                       │
│  Provider Layer      Cloud provider abstraction (ABC)     │
│  ↓                                                       │
│  Repository Layer    Data persistence (SQLAlchemy)        │
└──────────────────────────────────────────────────────────┘
```

The **Provider Layer** uses the Adapter pattern — a `CloudProvider` abstract base class defines the contract, and concrete implementations (MockProvider, OpenStackProvider, AWSProvider) plug in at runtime based on a single `CLOUD_PROVIDER` environment variable.

See [ARCHITECTURE.md](ARCHITECTURE.md) for a deep dive on design decisions.

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (Python package manager)

### Local Development

```bash
# Clone the repository
git clone <repo-url>
cd intuitive-ai-assessment

# Install dependencies
make install
# or: uv sync --all-groups

# Copy environment template
cp .env.example .env

# Run the development server
make dev
# or: uv run uvicorn vm_manager.main:app --reload --host 0.0.0.0 --port 8000
```

The API is now running at **http://localhost:8000**

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Docker

```bash
# Build and run
make docker-compose-up
# or: docker compose up --build -d

# Stop
make docker-compose-down
```

## 📡 API Reference

All endpoints are prefixed with `/api/v1`. Authentication is via `X-API-Key` header.

| Method   | Path                        | Description                    | Status Code       |
|----------|-----------------------------|--------------------------------|-------------------|
| `POST`   | `/vms`                      | Create a new VM                | `202 Accepted`    |
| `GET`    | `/vms`                      | List all VMs                   | `200 OK`          |
| `GET`    | `/vms/{vm_id}`              | Get VM details                 | `200 OK`          |
| `DELETE` | `/vms/{vm_id}`              | Delete a VM                    | `204 No Content`  |
| `POST`   | `/vms/{vm_id}/actions`      | Lifecycle action               | `202 Accepted`    |
| `GET`    | `/vms/{vm_id}/actions`      | Get action history             | `200 OK`          |
| `PATCH`  | `/vms/{vm_id}/metadata`     | Update VM metadata             | `200 OK`          |
| `GET`    | `/health`                   | Health check                   | `200 OK`          |

### Quick Example

```bash
# Create a VM
curl -X POST http://localhost:8000/api/v1/vms \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"name": "web-server-01", "flavor": "m1.small", "image": "ubuntu-22.04"}'

# List all VMs
curl http://localhost:8000/api/v1/vms -H "X-API-Key: dev-api-key-12345"

# Perform a lifecycle action (stop)
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "stop"}'

# Delete a VM
curl -X DELETE http://localhost:8000/api/v1/vms/{vm_id} \
  -H "X-API-Key: dev-api-key-12345"
```

See [docs/api_examples.md](docs/api_examples.md) for comprehensive examples.

### Available Lifecycle Actions

| Action     | Required State | Target State | Description               |
|------------|---------------|--------------|---------------------------|
| `start`    | SHUTOFF       | ACTIVE       | Power on a stopped VM     |
| `stop`     | ACTIVE        | SHUTOFF      | Power off a running VM    |
| `pause`    | ACTIVE        | PAUSED       | Freeze in memory          |
| `unpause`  | PAUSED        | ACTIVE       | Resume from pause         |
| `suspend`  | ACTIVE        | SUSPENDED    | Save to disk              |
| `resume`   | SUSPENDED     | ACTIVE       | Resume from suspend       |
| `reboot`   | ACTIVE/SHUTOFF| ACTIVE       | Restart the VM            |
| `shelve`   | ACTIVE        | SHELVED      | Archive and free resources|
| `unshelve` | SHELVED       | ACTIVE       | Restore from archive      |
| `rebuild`  | ERROR         | ACTIVE       | Recover from error state  |

## 🧪 Testing

```bash
# Run all tests
make test

# Run with coverage
make test-cov

# Run specific test file
uv run pytest tests/unit/test_state_machine.py -v
```

**62 tests** covering:
- **Unit tests**: State machine transitions, Pydantic schema validation, service business logic
- **Integration tests**: Full HTTP request/response cycles, auth middleware, lifecycle flows

## 🔧 Development

```bash
# Format code
make format

# Lint
make lint

# Available make targets
make help
```

## 📁 Project Structure

```
├── src/vm_manager/
│   ├── main.py              # FastAPI app factory
│   ├── core/                # Config, exceptions, logging, middleware
│   ├── db/                  # SQLAlchemy engine, session, base
│   ├── providers/           # ★ Plug-and-play cloud providers
│   │   ├── base.py          #   CloudProvider ABC (interface)
│   │   ├── factory.py       #   Runtime provider selection
│   │   ├── mock_provider.py #   Simulated backend (default)
│   │   └── schemas.py       #   Provider-level DTOs
│   └── domains/vms/         # VM domain
│       ├── router.py        #   API endpoints
│       ├── service.py       #   Business logic
│       ├── repository.py    #   Data access
│       ├── models.py        #   ORM models
│       ├── schemas.py       #   Request/response schemas
│       └── state_machine.py #   State transition rules
├── tests/                   # Unit + integration tests
├── pyproject.toml           # Dependencies (uv managed)
├── Makefile                 # Developer commands
├── Dockerfile               # Multi-stage production build
└── docker-compose.yml       # Full stack orchestration
```

## 🔌 Adding a New Cloud Provider

The plug-and-play architecture makes adding providers straightforward:

1. Create `src/vm_manager/providers/openstack_provider.py`
2. Implement the `CloudProvider` ABC:

```python
from vm_manager.providers.base import CloudProvider

class OpenStackProvider(CloudProvider):
    async def create_instance(self, config):
        # openstacksdk implementation
        ...
    async def delete_instance(self, instance_id):
        ...
    async def perform_action(self, instance_id, action, **kwargs):
        ...
    async def get_instance_status(self, instance_id):
        ...
```

3. Register in `factory.py`:

```python
case "openstack":
    from vm_manager.providers.openstack_provider import OpenStackProvider
    return OpenStackProvider(settings)
```

4. Set `CLOUD_PROVIDER=openstack` in `.env` — done!

## 🗺️ Roadmap

| Priority | Item | Description |
|----------|------|-------------|
| **P0** | OpenStack Provider | `openstacksdk` integration with real Nova API |
| **P0** | AWS Provider | `boto3` EC2 integration |
| **P1** | JWT/OAuth2 Auth | Replace API key placeholder with proper auth |
| **P1** | PostgreSQL | Production database with Alembic migrations |
| **P2** | WebSocket Status | Real-time VM status updates |
| **P2** | Rate Limiting | Per-client request throttling |
| **P3** | Kubernetes Helm | Helm chart for K8s deployment |
| **P3** | Observability | Prometheus metrics + Grafana dashboards |

## ⚙️ Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `CLOUD_PROVIDER` | `mock` | Cloud backend: `mock`, `openstack`, `aws` |
| `DATABASE_URL` | `sqlite+aiosqlite:///./vm_manager.db` | Database connection string |
| `API_KEY` | `dev-api-key-12345` | API authentication key |
| `SIMULATE_DELAY_SECONDS` | `2.0` | Mock provider transition delay |
| `LOG_LEVEL` | `INFO` | Logging level |
| `ENVIRONMENT` | `development` | Environment name |

## 📄 License

MIT
