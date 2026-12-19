# How to add a new API router and model

This guide shows you how to add a new FastAPI router together with its Pydantic request and response models in the `vulnerable-llms` backend. You'll define models, create the router, register it in `create_app()` with API key authentication, inject shared services, return frontend-compatible errors, and cover the endpoint with pytest.

The app is built in `backend/app/main.py` by `create_app()`. Routers live under `backend/app/routers/`, request models in `backend/app/models/requests.py`, response models in `backend/app/models/responses.py`, and dependency providers in `backend/app/dependencies.py`.

Figure: Adding a router and model flow

```mermaid
graph TD
    A[Define request model] --> B[Define response model]
    B --> C[Create router module]
    C --> D["Export in routers/__init__.py"]
    D --> E[Register in create_app]
    E --> F[Inject services]
```

## Prerequisites

- Backend running locally.
- `pytest` available for the test step.
- Interactive docs reachable at `/docs`. `create_app()` sets `docs_url="/docs"` and `redoc_url="/redoc"` when it constructs the `FastAPI` object.
- An API key value. `backend/app/main.py` reads `API_KEY` at import time and, when it's unset, generates a temporary key with `secrets.token_urlsafe(32)` and logs it as a warning. Set `API_KEY` for a stable value.

## Step 1: Create request and response pydantic models

Add request models to `backend/app/models/requests.py` using `BaseModel` and `Field` for validation constraints, following the existing models such as `RAGQueryRequest`:

```python
class NewDemoRequest(BaseModel):
    """Request model for the new demo endpoint."""
    user_input: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="User input for the demo"
    )
    max_results: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum number of results to return"
    )
```

Add response models to `backend/app/models/responses.py` and extend `BaseResponse` so every response carries the `timestamp` field:

```python
class BaseResponse(BaseModel):
    """Base response model with common fields."""
    timestamp: str = Field(..., description="Response timestamp")
```

```python
class NewDemoResponse(BaseResponse):
    """New demo response."""
    llm_output: str = Field(..., description="LLM response text")
    analysis: List[str] = Field(default_factory=list, description="Analysis items")
```

If your endpoint needs a new enumerated value, add it to `backend/app/models/enums.py` and import it in both model files, as `requests.py` does with `AttackLevel`, `VulnerabilityType`, `PromptType`, and `VectorSearchType`.

Populate `timestamp` with `create_timestamp()` from `backend/app/utils/helpers.py`. The helper is already used in `ollama_error_handler()` in `backend/app/main.py`:

```python
content={
    "error": "LLM backend unavailable",
    "detail": str(exc),
    "ollama_host": settings.ollama_host,
    "timestamp": create_timestamp(),
}
```

## Step 2: Create the router module and register it

Create `backend/app/routers/new_demo.py`:

```python
from fastapi import APIRouter, Depends
from app.models.requests import NewDemoRequest
from app.models.responses import NewDemoResponse
from app.dependencies import get_ollama_service
from app.utils.helpers import create_timestamp

router = APIRouter(prefix="/api/v1/2025/new-demo", tags=["new-demo"])


@router.post("/", response_model=NewDemoResponse)
async def create_new_demo(
    payload: NewDemoRequest,
    ollama=Depends(get_ollama_service),
):
    reachable = await ollama.test_connection()
    return NewDemoResponse(
        timestamp=create_timestamp(),
        llm_output=f"ollama_reachable={reachable}",
        analysis=[],
    )
```

In development mode, `create_app()` reports the API base as `/api/v1/2025`, so keep new prefixes aligned with it:

```python
return {
    "message": "Backend API is running in development mode with FastAPI",
    "frontend_url": "http://localhost:3000",
    "api_base": "/api/v1/2025",
    "status": "development",
    "docs": "/docs"
}
```

Now export the router in `backend/app/routers/__init__.py`:

```python
from .health import router as health_router
from .vulnerabilities import router as vulnerabilities_router
from .attacks import router as attacks_router
from .rag import router as rag_router
from .vectors import router as vectors_router
from .new_demo import router as new_demo_router
```

Then extend the router import block in `backend/app/main.py`:

```python
from .routers import (
    health_router,
    vulnerabilities_router,
    attacks_router,
    rag_router,
    vectors_router,
    new_demo_router
)
```

Finally, register the router in `create_app()`. Every router is included with the `verify_api_key` dependency, so clients must send an `X-API-Key` header:

```python
# Include routers with authentication
app.include_router(health_router, dependencies=[Depends(verify_api_key)])
app.include_router(vulnerabilities_router, dependencies=[Depends(verify_api_key)])
app.include_router(attacks_router, dependencies=[Depends(verify_api_key)])
app.include_router(rag_router, dependencies=[Depends(verify_api_key)])
app.include_router(vectors_router, dependencies=[Depends(verify_api_key)])
app.include_router(new_demo_router, dependencies=[Depends(verify_api_key)])
```

`verify_api_key()` compares the header against `API_KEY` with `secrets.compare_digest()` and raises `HTTPException(status_code=401, detail="Invalid or missing API key")` on mismatch.

If `settings.is_production` is true, `create_app()` mounts `/assets` and a catch-all `/{path:path}` route for the built React app. That route explicitly rejects paths starting with `api/` with a 404, so keep API prefixes under `api/`.

## Step 3: Inject services with dependencies

Use the providers in `backend/app/dependencies.py` instead of constructing services inside handlers.

For LLM features, depend on `get_ollama_service`:

```python
async def get_ollama_service() -> OllamaService:
    """Dependency to get Ollama service instance."""
    global _ollama_service

    if _ollama_service is None:
        _ollama_service = OllamaService(settings.ollama_host)

    return _ollama_service
```

`get_vulnerability_analyzer` builds on it, declaring `ollama_service: OllamaService = Depends(get_ollama_service)`, which shows the pattern for chaining dependencies.

For RAG features, depend on `get_rag_components`, which returns a `(vector_store, rag_system)` tuple from app state and raises `503` while RAG is loading or unavailable:

```python
async def get_rag_components(request: Request) -> Tuple[any, any]:
    app_state = request.app.state

    if not getattr(app_state, 'rag_available', False):
        if getattr(app_state, 'rag_loading', False):
            raise HTTPException(
                status_code=503,
                detail="RAG system is still loading, please try again in a moment"
            )
        else:
            raise HTTPException(
                status_code=503,
                detail="RAG system is not available"
            )

    return app_state.vector_store, app_state.rag_system
```

```python
from typing import Any, Tuple
from fastapi import APIRouter, Depends
from app.dependencies import get_rag_components

@router.post("/rag-demo")
async def rag_demo(
    payload: NewDemoRequest,
    rag_components: Tuple[Any, Any] = Depends(get_rag_components),
):
    vector_store, rag_system = rag_components
    ...
```

For mutating (non-`GET`/`HEAD`/`OPTIONS`) vector-store operations, depend on `get_vector_store` instead. It wraps `get_rag_components` with `require_rag_write_authorization`, which allows safe methods through and requires a matching Bearer token for everything else.

If you add a new long-lived service, close it in `cleanup_services()`, which the lifespan shutdown path awaits:

```python
async def cleanup_services():
    """Cleanup function to be called on app shutdown."""
    global _ollama_service

    if _ollama_service:
        await _ollama_service.close()
        _ollama_service = None
```

Figure: Request lifecycle for a new endpoint

```mermaid
sequenceDiagram
    participant Client
    participant App as FastAPI app
    participant Auth as verify_api_key
    participant Router as new_demo router
    participant Deps as get_ollama_service
    participant Ollama as OllamaService
    Client->>App: POST /new-demo/ with X-API-Key
    App->>Auth: Check header
    Auth-->>App: OK
    App->>Router: Dispatch handler
    Router->>Deps: Resolve dependency
    Deps-->>Router: Shared OllamaService
    Router->>Ollama: await test_connection()
    Ollama-->>Router: bool
    Router-->>Client: NewDemoResponse JSON
```

## Step 4: Use `getApiErrorMessage`-compatible error shapes

The frontend reads `error` and `detail` keys from error bodies. `ollama_error_handler()` in `backend/app/main.py` is the reference shape, and it's registered globally for `OllamaError`, which is raised by `OllamaService`:

```python
async def ollama_error_handler(request: Request, exc: OllamaError) -> JSONResponse:
    logger.error(f"🚨 LLM backend unavailable for {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=503,
        content={
            "error": "LLM backend unavailable",
            "detail": str(exc),
            "ollama_host": settings.ollama_host,
            "timestamp": create_timestamp(),
        },
    )
```

Because `OllamaError` is already handled globally, letting it propagate gives you this response automatically. When you need to surface your own failure, return the same keys from the handler:

```python
from fastapi.responses import JSONResponse
from app.utils.helpers import create_timestamp

try:
    result = await ollama.test_connection()
except Exception as exc:
    return JSONResponse(
        status_code=503,
        content={
            "error": "New demo service unavailable",
            "detail": str(exc),
            "timestamp": create_timestamp(),
        },
    )
```

Plain `HTTPException` responses include a `detail` field by default. Use the explicit `JSONResponse` shape above when the caller also needs the `error` key.

## Step 5: Add pytest tests with mocked services

Use `fastapi.testclient.TestClient` and override dependencies through `app.dependency_overrides`. Remember the router was registered with `verify_api_key`, so tests need a valid `X-API-Key` header. `API_KEY` is read from the environment when `app.main` is imported, so set it before importing the app:

```python
import os

os.environ["API_KEY"] = "test-key"

from fastapi.testclient import TestClient
from app.main import app
from app.dependencies import get_ollama_service


class FakeOllamaService:
    async def test_connection(self) -> bool:
        return True


async def override_ollama():
    return FakeOllamaService()


def test_new_demo_endpoint():
    app.dependency_overrides[get_ollama_service] = override_ollama
    client = TestClient(app)

    response = client.post(
        "/api/v1/2025/new-demo/",
        json={"user_input": "hello"},
        headers={"X-API-Key": os.environ["API_KEY"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["llm_output"] == "ollama_reachable=True"
    assert "timestamp" in body

    app.dependency_overrides.clear()
```

Create `TestClient(app)` without using it as a context manager so the `lifespan` startup doesn't run; that startup schedules `load_heavy_components()` and, when `settings.ollama_auto_pull` is enabled, `ensure_models()` as background tasks.

Override `get_rag_components` the same way with a fake tuple to test RAG workflows without a vector store:

```python
async def override_rag():
    return FakeVectorStore(), FakeRagSystem()
```

## Verify

Start the backend if it isn't already running. In development, `backend/app/main.py` launches Uvicorn on port 5000:

```python
uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=5000,
    reload=settings.is_development,
    log_level=settings.log_level.lower()
)
```

Open the interactive docs at `http://localhost:5000/docs`, confirm the new router appears under its `tags` value, and execute the endpoint with the `X-API-Key` header set to your `API_KEY`. See [Health API](doc:a9eb52d9-6f40-4efe-9fd2-e60bcbec2203) for how the router registry surfaces endpoints.

Run the tests:

```bash
pytest
```

A passing request returns the response model built from `BaseResponse`, including `timestamp` plus your custom fields.

## Related

- [How to Add a New Vulnerability Demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8)
- [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641)
- [Technical Reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325)
- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec)
- [Contributing Guide: Repository Layout, Branching, Pull Requests and Releases](doc:9fdf762c-05db-4f40-986c-f06953fc6fe9)