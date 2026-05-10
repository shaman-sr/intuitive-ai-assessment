# API Examples

All examples use `curl`. Replace `{vm_id}` with an actual VM ID from create responses.

**Base URL**: `http://localhost:8000/api/v1`
**Auth Header**: `X-API-Key: dev-api-key-12345`

---

## Health Check

```bash
curl http://localhost:8000/api/v1/health
```

Response:
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "provider": "mock"
}
```

---

## Create a VM

```bash
curl -X POST http://localhost:8000/api/v1/vms \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{
    "name": "web-server-01",
    "flavor": "m1.small",
    "image": "ubuntu-22.04",
    "metadata": {
      "environment": "staging",
      "team": "platform"
    }
  }'
```

Response (`202 Accepted`):
```json
{
  "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "web-server-01",
  "flavor": "m1.small",
  "image": "ubuntu-22.04",
  "status": "BUILD",
  "task_state": "spawning",
  "power_state": 0,
  "ip_address": "10.0.42.15",
  "metadata": {
    "environment": "staging",
    "team": "platform"
  },
  "valid_actions": [],
  "created_at": "2026-05-09T12:00:00Z",
  "updated_at": "2026-05-09T12:00:00Z"
}
```

---

## List All VMs

```bash
# List all
curl http://localhost:8000/api/v1/vms \
  -H "X-API-Key: dev-api-key-12345"

# Filter by status
curl "http://localhost:8000/api/v1/vms?status=ACTIVE" \
  -H "X-API-Key: dev-api-key-12345"
```

Response:
```json
{
  "items": [
    {
      "id": "a1b2c3d4-...",
      "name": "web-server-01",
      "status": "ACTIVE",
      "valid_actions": ["stop", "pause", "suspend", "reboot", "shelve"],
      "..."
    }
  ],
  "total": 1
}
```

---

## Get VM Details

```bash
curl http://localhost:8000/api/v1/vms/{vm_id} \
  -H "X-API-Key: dev-api-key-12345"
```

---

## Perform Lifecycle Actions

### Stop a VM

```bash
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "stop"}'
```

### Start a VM

```bash
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "start"}'
```

### Pause / Unpause

```bash
# Pause
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "pause"}'

# Unpause
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "unpause"}'
```

### Reboot

```bash
curl -X POST http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{"action": "reboot", "reboot_type": "SOFT"}'
```

---

## View Action History

```bash
curl http://localhost:8000/api/v1/vms/{vm_id}/actions \
  -H "X-API-Key: dev-api-key-12345"
```

Response:
```json
[
  {
    "id": "log-uuid-...",
    "vm_id": "a1b2c3d4-...",
    "action": "stop",
    "source_status": "ACTIVE",
    "target_status": "SHUTOFF",
    "detail": null,
    "request_id": "req-uuid-...",
    "created_at": "2026-05-09T12:05:00Z"
  },
  {
    "id": "log-uuid-...",
    "vm_id": "a1b2c3d4-...",
    "action": "create",
    "source_status": "NONE",
    "target_status": "BUILD",
    "detail": "Created VM 'web-server-01' with flavor 'm1.small'",
    "request_id": "req-uuid-...",
    "created_at": "2026-05-09T12:00:00Z"
  }
]
```

---

## Update VM Metadata

```bash
curl -X PATCH http://localhost:8000/api/v1/vms/{vm_id}/metadata \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-12345" \
  -d '{
    "metadata": {
      "environment": "production",
      "cost-center": "engineering"
    }
  }'
```

---

## Delete a VM

```bash
curl -X DELETE http://localhost:8000/api/v1/vms/{vm_id} \
  -H "X-API-Key: dev-api-key-12345"
```

Response: `204 No Content`

---

## Error Responses

### 401 Unauthorized (Missing/Invalid API Key)

```json
{
  "error": "unauthorized",
  "message": "Invalid or missing API key",
  "detail": "Provide a valid API key in the X-API-Key header"
}
```

### 404 Not Found

```json
{
  "error": "vm_not_found",
  "message": "VM 'nonexistent-id' not found",
  "detail": "No virtual machine exists with ID 'nonexistent-id'"
}
```

### 409 Conflict (Invalid State Transition)

```json
{
  "error": "invalid_state_transition",
  "message": "Cannot perform 'start' on VM 'abc-123' in state 'ACTIVE'",
  "detail": "Action 'start' is not valid when the VM is in 'ACTIVE' state."
}
```

### 422 Unprocessable Entity (Validation Error)

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "flavor"],
      "msg": "Field required"
    }
  ]
}
```
