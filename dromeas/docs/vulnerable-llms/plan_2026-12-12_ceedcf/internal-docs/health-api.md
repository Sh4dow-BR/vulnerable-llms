# Health API

The health router in `backend/app/routers/health.py` exposes two probe endpoints used to verify that the backend is running and to report which components the startup sequence has prepared. Both handlers return a JSON payload built from Pydantic response models (`HealthResponse`, `ReadinessResponse`) imported from `backend/app/models/responses.py`, and the readiness handler attaches to `request.app.state` instead of calling external services at request time.

Base URL: `/api/v1/2025`

## Who can call

| Endpoint | Method | Caller | Authentication |
|---|---|---|---|
| `/api/v1/2025/health` | GET | Public | None |
| `/api/v1/2025/health/ready` | GET | Public | None |

The route path used below is the router path `/health` and `/health/ready` mounted under the `/api/v1/2025` API prefix. The `include_router` calls that apply the prefix live in the application factory (`create_app()`), which isn't part of the files shown here; the handlers themselves declare no prefix and no dependencies.

## GET /api/v1/2025/health: check that the service is up

Returns a static liveness payload suitable for Docker and Compose startup verification; the handler touches no dependencies.

**Caller:** Public

### Authentication

No authentication. The handler `health_check()` declares no dependencies and reads no headers.

### Parameters

This endpoint takes no parameters and accepts no request body.

### Responses

| Status | Description |
|---|---|
| 200 OK | Service reports a static healthy status. |

#### 200 OK

```json
{
  "status": "healthy",
  "service": "vulnerable-llms-backend"
}
```

### Code examples

```bash
curl -X GET "http://localhost:8000/api/v1/2025/health"
```

### Implementation notes

- Entry file: `backend/app/routers/health.py`; the router is created as `APIRouter(tags=["health"])`.
- Response model: `HealthResponse` from `backend/app/models/responses.py`.
- Returns hardcoded values (`status="healthy"`, `service="vulnerable-llms-backend"`); it never calls Ollama, the RAG store, or the database, so a 200 here proves only that FastAPI is serving requests.
- No secrets, environment variables, or tables are used.

## GET /api/v1/2025/health/ready: report component readiness

Returns the same service identity plus four boolean component flags and the configured Ollama model list.

**Caller:** Public

### Authentication

No authentication. The handler `readiness_check(request)` declares no dependencies and reads no headers.

### Parameters

This endpoint takes no parameters and accepts no request body.

### Responses

| Status | Description |
|---|---|
| 200 OK | Readiness payload returned with the current `app.state` flag values. |

#### 200 OK

```json
{
  "status": "healthy",
  "service": "vulnerable-llms-backend",
  "rag_available": false,
  "rag_loading": false,
  "ollama_available": false,
  "models_ready": false,
  "models": ["<ollama_model>"]
}
```

| Field | Type | Source |
|---|---|---|
| `status` | string | Always `"healthy"` in this handler. |
| `service` | string | Always `"vulnerable-llms-backend"`. |
| `rag_available` | boolean | `getattr(app.state, 'rag_available', False)` |
| `rag_loading` | boolean | `getattr(app.state, 'rag_loading', False)` |
| `ollama_available` | boolean | `getattr(app.state, 'ollama_available', False)` |
| `models_ready` | boolean | `getattr(app.state, 'models_ready', False)` |
| `models` | string[] | `settings.ollama_models` from `backend/app/config.py` |

### Code examples

```bash
curl -X GET "http://localhost:8000/api/v1/2025/health/ready"
```

### Implementation notes

- Entry file: `backend/app/routers/health.py`; imports `settings` from `backend/app/config.py` and `ReadinessResponse` from `backend/app/models/responses.py`.
- The four flags are read from `request.app.state` with a `False` default, so a missing attribute degrades to `false` rather than an error.
- Ollama reachability surfaces through the `ollama_available` state flag; the handler doesn't call `ollama_service.test_connection()` itself, and `models` is echoed from configuration, not probed from the Ollama host.
- `status` is hardcoded to `"healthy"`, so it stays `"healthy"` even when a component flag is `false`, read the individual flags, not the top-level status.

## How the probes work

Figure: Health probe request flow

```mermaid
graph TD
    Client["Caller / Docker healthcheck"] --> Liveness["GET /health"]
    Client --> Ready["GET /health/ready"]
    Liveness --> Static["HealthResponse (static values)"]
    Ready --> State["request.app.state flags"]
    Ready --> Cfg["settings.ollama_models"]
    State --> Payload["ReadinessResponse"]
    Cfg --> Payload
```

Figure: Readiness payload assembly

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as FastAPI app
    participant H as readiness_check
    participant S as app.state
    participant F as config.settings
    C->>A: GET /api/v1/2025/health/ready
    A->>H: dispatch request
    H->>S: getattr rag_available, rag_loading, ollama_available, models_ready
    H->>F: read ollama_models
    H-->>C: 200 ReadinessResponse
```

## Router registry and mounting

`backend/app/routers/__init__.py` is the package initializer that exposes every API router under an alias, so the application factory can import them from one place.

Figure: Routers exported by backend/app/routers/__init__.py

```mermaid
graph LR
    Pkg["routers/__init__.py"] --> Health["health_router"]
    Pkg --> Vuln["vulnerabilities_router"]
    Pkg --> Attacks["attacks_router"]
    Pkg --> Rag["rag_router"]
    Pkg --> Vectors["vectors_router"]
```

| Alias in `__init__.py` | Source module |
|---|---|
| `health_router` | `backend/app/routers/health.py` |
| `vulnerabilities_router` | `backend/app/routers/vulnerabilities.py` |
| `attacks_router` | `backend/app/routers/attacks.py` |
| `rag_router` | `backend/app/routers/rag.py` |
| `vectors_router` | `backend/app/routers/vectors.py` |

The health router sets `APIRouter(tags=["health"])` with no `prefix` or `dependencies`, so its final paths are `/api/v1/2025/health` and `/api/v1/2025/health/ready` once included by `create_app()`. The `include_router` calls and the `/api/v1/2025` prefix aren't defined in the files shown here, check the application factory before changing the mount path, since both health URLs are what Docker and Compose check.

## Calling from TypeScript

```typescript
const baseUrl = "http://localhost:8000/api/v1/2025";

async function checkReadiness() {
  const response = await fetch(`${baseUrl}/health/ready`, {
    headers: { Accept: "application/json" },
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Readiness probe failed: ${response.status} ${detail}`);
  }

  const readiness = await response.json();
  if (!readiness.ollama_available || !readiness.models_ready) {
    console.warn("Backend is up but models aren't ready", readiness.models);
  }
  return readiness;
}
```

## Related

- [RAG and Vector Store API](doc:b9983e33-af7b-4901-9d63-68c5da116b71), the routers whose status the readiness flags report.
- [Vulnerability and Attack API](doc:b223dbdf-48a8-4d6b-98c5-227bfd1cf41f), the remaining routers exported by `backend/app/routers/__init__.py`.
- [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6), the pattern for adding another router to this registry.