# How to add a new API router and model

This guide covers adding a new FastAPI router and its Pydantic request and response models to the `vulnerable-llms` backend. You'll register the router in `create_app`, inject services through `dependencies.py`, shape errors for the frontend, and add pytest coverage.

The backend is created in `backend/app/main.py` by `create_app()`. Routers live under `backend/app/routers/`, request models live in `backend/app/models/requests.py`, and response models live in `backend/app/models/responses.py`.

Figure: Adding a router and model flow

```mermaid
graph TD
    A[Define request model] --> B[Define response model]
    B --> C[Create router module]
    C --> D["Export router in routers/__init__.py"]
    D --> E[Register router in create_app]
    E --> F[Inject services and test]
```

## Prerequisites

- Backend running locally
- `pytest` installed for the test step
- FastAPI interactive docs available at `/docs` because `create_app()` sets `docs_url="/docs"` in `backend/app/main.py`

## Step 1: Create request and response pydantic models

Request models belong in `backend/app/models/requests.py`. Use `BaseModel` and `Field` to declare constraints:

```python
from pydantic import BaseModel, Field

class NewDemoRequest(BaseModel):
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

Response models belong in `backend/app/models/responses.py`. Extend `BaseResponse` so the response inherits `timestamp`:

```python
class NewDemoResponse(BaseResponse):
    llm_output: str = Field(..., description="LLM response text")
    analysis: list[str] = Field(default_factory=list, description="Analysis items")
```

`BaseResponse` is already defined in `backend/app/models/responses.py`:

```python
class BaseResponse(BaseModel):
    timestamp: str = Field(..., description="Response timestamp")
```

Set `timestamp` when you construct the response, using `create_timestamp()` from `backend/app/utils/helpers.py`:

```python
timestamp=create_timestamp()
```

`create_timestamp()` is already imported and used in `backend/app/main.py` inside `ollama_error_handler()`:

```python
content={
    "error": "LLM backend unavailable",
    "detail": str(exc),
    "ollama_host": settings.ollama_host,
    "timestamp": create_timestamp(),
}
```

## Step 2: Create the router module and register it

Create a new module such as `backend/app/routers/new_demo.py`:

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
    # Call the Ollama service, then build the response.
    result = await ollama.generate(payload.user_input)
    return NewDemoResponse(
        timestamp=create_timestamp(),
        llm_output=result,
        analysis=[],
    )
```

The backend advertises `api_base` as `/api/v1/2025` in `backend/app/main.py`:

```python
return {
    "message": "Backend API is running in development mode with FastAPI",
    "frontend_url": "http://localhost:3000",
    "api_base": "/api/v1/2025",
    "status": "development",
    "docs": "/docs"
}
```

Export the router in `backend/app/routers/__init__.py`:

```python
from .health import router as health_router
from .vulnerabilities import router as vulnerabilities_router
from .attacks import router as attacks_router
from .rag import router as rag_router
from .vectors import router as vectors_router
from .new_demo import router as new_demo_router
```

Then import and register it in `backend/app/main.py` inside `create_app()`. Update the router import block:

```python
from .routers import (
    health_router,
    vulnerabilities_router,
    attacks_router,
    rag_router,
    vectors_router,
    new_demo_router,
)
```

And add `include_router()` after the existing routers:

```python
app.include_router(health_router)
app.include_router(vulnerabilities_router)
app.include_router(attacks_router)
app.include_router(rag_router)
app.include_router(vectors_router)
app.include_router(new_demo_router)
```

The current registration block in `create_app()` already shows this pattern:

```python
# Include routers
app.include_router(health_router)
app.include_router(vulnerabilities_router)
app.include_router(attacks_router)
app.include_router(rag_router)
app.include_router(vectors_router)
```

## Step 3: Inject services with dependencies

Use the providers in `backend/app/dependencies.py`. For LLM features, depend on `get_ollama_service`:

```python
from fastapi import Depends
from app.dependencies import get_ollama_service

@router.post("/", response_model=NewDemoResponse)
async def create_new_demo(
    payload: NewDemoRequest,
    ollama=Depends(get_ollama_service),
):
    ...
```

`get_ollama_service` is an async dependency that lazily creates and returns the shared `OllamaService` instance:

```python
async def get_ollama_service() -> OllamaService:
    global _ollama_service

    if _ollama_service is None:
        _ollama_service = OllamaService(settings.ollama_host)

    return _ollama_service
```

For RAG features, use `get_rag_components` from the request app state:

```python
from fastapi import Request
from app.dependencies import get_rag_components

@router.post("/rag-demo")
async def rag_demo(payload: NewDemoRequest, request: Request):
    vector_store, rag_system = await get_rag_components(request)
    ...
```

`get_rag_components` raises `HTTPException(503)` when RAG is unavailable or still loading:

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

Figure: Request lifecycle for a new endpoint

```mermaid
sequenceDiagram
    participant Client
    participant FastAPI as FastAPI app
    participant Router as new_demo router
    participant Deps as Dependencies
    participant Service as OllamaService
    Client->>FastAPI: POST /api/v1/2025/new-demo/
    FastAPI->>Router: Match route
    Router->>Deps: Depends(get_ollama_service)
    Deps-->>Router: OllamaService instance
    Router->>Service: call Ollama method
    Service-->>Router: result
    Router->>Router: build NewDemoResponse
    Router-->>Client: JSON response
```

## Step 4: Use `getApiErrorMessage`-compatible error shapes

The frontend expects errors that expose `error` and `detail` keys. `ollama_error_handler()` in `backend/app/main.py` shows the compatible shape:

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

In your router, return this shape from caught service exceptions:

```python
from fastapi.responses import JSONResponse

try:
    result = await ollama.generate(payload.user_input)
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

FastAPI `HTTPException` responses include `detail` by default; use a similar response when you need the full `getApiErrorMessage` contract.

## Step 5: Add pytest tests with mocked services

Test your endpoint with FastAPI `TestClient` and override the dependencies in `app.dependency_overrides`.

```python
from fastapi.testclient import TestClient
from app.main import app
from app.dependencies import get_ollama_service

class FakeOllamaService:
    async def generate(self, prompt: str) -> str:
        return f"fake response for {prompt}"

async def override_ollama():
    return FakeOllamaService()

def test_new_demo_endpoint():
    app.dependency_overrides[get_ollama_service] = override_ollama
    client = TestClient(app)

    response = client.post(
        "/api/v1/2025/new-demo/",
        json={"user_input": "hello"},
    )

    assert response.status_code == 200
    assert response.json()["llm_output"] == "fake response for hello"
    assert "timestamp" in response.json()

    app.dependency_overrides.clear()
```

The same approach works for RAG components by overriding `get_rag_components` with fake `vector_store` and `rag_system` objects.

## Verify

Start the backend if it is not already running. In development, `backend/app/main.py` runs Uvicorn on port 5000:

```python
uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=5000,
    reload=settings.is_development,
    log_level=settings.log_level.lower()
)
```

Open the FastAPI docs at:

```text
http://localhost:5000/docs
```

Confirm the new router appears under its tag and can be executed interactively.

Run the test suite:

```bash
pytest
```

The endpoint should return the response model defined from `BaseResponse`, including `timestamp` and your custom fields.

## Related

- [How to Add a New Vulnerability Demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8)
- [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641)
- [Technical Reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325)
- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec)