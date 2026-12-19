# System architecture overview

This page describes how the vulnerable-llms lab is assembled: the runtime tiers, the FastAPI backend layers, the persistence and AI components, the API versioning scheme, and the Docker build pipeline. After reading it, you should be able to locate where any change belongs.

## The three runtime tiers

The application is split across three cooperating tiers:

1. **React/Vite frontend**, the browser UI.
2. **FastAPI backend**, the API and, in production, the static file server.
3. **Ollama LLM service**, a local model server that the backend calls over HTTP.

Figure: Runtime tier overview
```mermaid
graph TD
    User["Browser user"] --> Frontend["React/Vite frontend"]
    Frontend --> Backend["FastAPI backend"]
    Backend --> Ollama["Ollama LLM service"]
    Backend --> Vector["ChromaDB vector store"]
    Backend --> Scraper["GitHub scraper"]
    Ollama --> Models["Local LLM models"]
    Vector --> Embedder["all-MiniLM-L6-v2"]
    Backend --> Static["Static built frontend"]
```

### React/Vite frontend

In development the frontend runs as a separate Vite dev server at `http://localhost:3000`. The backend's development root endpoint reports this origin alongside the API prefix:

```python
return {
    "message": "Backend API is running in development mode with FastAPI",
    "frontend_url": "http://localhost:3000",
    "api_base": "/api/v1/2025",
    "status": "development",
    "docs": "/docs"
}
```

Source: `backend/app/main.py`, `development_info()`.

In production the frontend does not run separately. The Docker build writes the compiled assets to `backend/static/`, and FastAPI serves them directly (see [Static serving in production](#static-serving-in-production)).

### FastAPI backend

The backend entry point is `create_app()` in `backend/app/main.py`. It constructs the `FastAPI` instance and wires together middleware, exception handlers, routers, and static serving.

```python
app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=settings.description,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)
```

The application is then created at module import time:

```python
app = create_app()
```

Configuration values come from `backend/app/config.py` through the imported `settings` object.

### Ollama LLM service

Ollama is an external HTTP service. The backend talks to it through `OllamaService` in `backend/app/services/ollama.py`. The host is configured via `settings.ollama_host`, and calls use the following Ollama endpoints:

- `POST /api/chat`, chat completions via `_chat()`, `call_ollama()` and `call_ollama_full_response()`
- `POST /api/pull`, model downloads via `pull_model()`, using `_PULL_TIMEOUT` (`aiohttp.ClientTimeout(total=None)`) so first-run pulls aren't cut off by the request timeout
- `GET /api/tags`, connection check and model listing via `list_models()` and `test_connection()`
- `POST /api/show`, model metadata via `get_model_info()`

Failures are normalized into the `OllamaError` exception type, which the API layer turns into HTTP `503` responses via `ollama_error_handler()`. Because pulling a model can take minutes, `pull_model()` never raises and returns `False` instead.

## Backend application layout

`create_app()` registers the following components in order:

1. CORS middleware via `add_cors_middleware(app)`
2. `LoggingMiddleware`
3. `ErrorHandlingMiddleware`
4. Global exception handlers for `OllamaError` and `Exception`
5. Five routers imported from `backend/app/routers`, each guarded by `verify_api_key`

```python
from .routers import (
    health_router,
    vulnerabilities_router,
    attacks_router,
    rag_router,
    vectors_router
)

# in create_app()
app.include_router(health_router, dependencies=[Depends(verify_api_key)])
app.include_router(vulnerabilities_router, dependencies=[Depends(verify_api_key)])
app.include_router(attacks_router, dependencies=[Depends(verify_api_key)])
app.include_router(rag_router, dependencies=[Depends(verify_api_key)])
app.include_router(vectors_router, dependencies=[Depends(verify_api_key)])
```

Figure: Backend layer stack
```mermaid
graph TD
    Create["create_app()"] --> Middleware["Middleware layer"]
    Create --> Handlers["Exception handlers"]
    Create --> Routers["Router layer"]
    Routers --> Services["Services layer"]
    Routers --> Dependencies["Dependencies"]
    Services --> Models["Models layer"]
    Services --> Utils["Utils layer"]
    Middleware --> CORS["CORS"]
    Middleware --> Logging["Logging"]
    Middleware --> Errors["Error handling"]
```

### Routers

The five included routers, by import name:

| Router | Imported as | Purpose |
|---|---|---|
| Health | `health_router` | Health and readiness checks |
| Vulnerabilities | `vulnerabilities_router` | Vulnerability demos |
| Attacks | `attacks_router` | Attack scenarios and enhanced demos |
| RAG | `rag_router` | RAG injection endpoints |
| Vectors | `vectors_router` | Vector store management |

The router package is `backend/app/routers/`. For guidance on adding a router, see [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6).

### Services

Two primary services feed the application:

- **`OllamaService`** (`backend/app/services/ollama.py`), owns the `aiohttp` session lifecycle and wraps every Ollama call. It supports shared-session reuse through `_get_session()` and parallel calls through `_create_new_session()`. `call_ollama()` posts a system/user message pair with fixed options (`num_ctx: 4096`, `temperature: 0.7`, `top_k: 40`, `top_p: 0.9`) and optionally a `tools` array for function calling.

- **`VulnerabilityAnalyzer`** (`backend/app/services/vulnerability_analyzer.py`), registers and dispatches the concrete vulnerability demos. Its `_register_demos()` method maps IDs to demo classes:
  - `LLM01`, prompt injection
  - `LLM02`, sensitive information disclosure
  - `LLM05`, insecure output handling
  - `LLM06`, excessive agency
  - `LLM07`, system prompt leakage
  - `LLM09`, misinformation
  - `LLM10`, unbounded consumption

Each demo inherits from `BaseVulnerabilityDemo` and implements `get_system_prompt()` and `analyze_response()`. The base class supplies `run_prompt()`, `run_basic_demo()` and `run_enhanced_demo()`, which call `self.ollama.call_ollama()` and then `self.analyzer` (`SecurityAnalyzer`) to score the response. `VulnerabilityAnalyzer.run_demo()` and `run_enhanced_demo()` look up demos by ID and raise `ValueError` for an unknown ID.

For deeper component coverage, see [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641).

### Models

Service layer types come from the models package:

- `backend/app/models/requests.py`, `LLMRequest`, `EnhancedLLMRequest`
- `backend/app/models/responses.py`, `VulnerabilityResponse`, `EnhancedVulnerabilityResponse`, `LLM06Response`
- `backend/app/models/enums.py`, `AttackLevel`, `RiskLevel`

### Utils

Utility modules support the service layer:

- `backend/app/utils/security.py`, `SecurityAnalyzer`, used by every demo for response analysis
- `backend/app/utils/patterns.py`, `AttackPatterns`, providing system prompts by vulnerability ID and attack level
- `backend/app/utils/helpers.py`, `timing_decorator`, `clean_text_for_logging`, `create_timestamp`

### Dependencies

`backend/app/dependencies.py` exposes FastAPI dependency providers for shared services:

```python
async def get_ollama_service() -> OllamaService: ...
async def get_vulnerability_analyzer(
    ollama_service: OllamaService = Depends(get_ollama_service)
) -> VulnerabilityAnalyzer: ...
async def get_rag_components(request: Request) -> Tuple[any, any]: ...
async def get_vector_store(request: Request) -> any: ...
async def get_rag_system(request: Request) -> any: ...
```

`get_ollama_service` and `get_vulnerability_analyzer` maintain module-level singletons (`_ollama_service`, `_vulnerability_analyzer`). `get_rag_components` reads RAG state from `request.app.state`, returning `503` with "RAG system is still loading" or "RAG system is not available" depending on the `rag_loading` flag. `get_vector_store` additionally applies `require_rag_write_authorization`. `cleanup_services()` is called at shutdown to close the Ollama `aiohttp` session.

### Middleware and exception handling

The middleware modules are:

- `backend/app/middleware/cors.py`, `add_cors_middleware(app)`
- `backend/app/middleware/logging.py`, `LoggingMiddleware`
- `backend/app/middleware/error_handling.py`, `ErrorHandlingMiddleware` and `global_exception_handler`

`create_app()` also registers a dedicated handler that converts LLM backend failures into structured `503` responses:

```python
app.add_exception_handler(OllamaError, ollama_error_handler)
app.add_exception_handler(Exception, global_exception_handler)
```

`ollama_error_handler()` logs the failing method and path and returns `{"error": "LLM backend unavailable", "detail": ..., "ollama_host": ..., "timestamp": ...}` so clients can diagnose an unreachable LLM backend.

### Request authentication

Two independent authentication layers guard the API:

- **API key for all routers.** `create_app()` attaches `verify_api_key` to every router. It reads the `X-API-Key` header (`APIKeyHeader`, `auto_error=False`) and compares it with `secrets.compare_digest`. A missing or wrong key returns `401` with `WWW-Authenticate: ApiKey`. The key comes from the `API_KEY` environment variable; when it's unset, `main.py` generates a temporary key with `secrets.token_urlsafe(32)` and logs it as a warning.
- **Bearer token for RAG writes.** `require_rag_write_authorization()` in `backend/app/dependencies.py` allows `GET`, `HEAD` and `OPTIONS` through and requires an `HTTPBearer` token for mutating methods, matched against `settings.rag_api_key`, `settings.api_key`, `RAG_API_KEY` or `API_KEY`. It returns `503` when no key is configured, `401` when the token is missing, and `403` when it doesn't match.

Figure: Authenticated request path
```mermaid
sequenceDiagram
    participant C as Client
    participant M as Middleware stack
    participant R as Router
    participant D as verify_api_key
    participant S as Service
    participant O as Ollama
    C->>M: HTTP request with X-API-Key
    M->>R: forward after CORS, logging, errors
    R->>D: dependency check
    D-->>R: 401 if key missing or wrong
    R->>S: handler body
    S->>O: POST /api/chat
    O-->>S: model response
    S-->>R: VulnerabilityResponse
    R-->>C: JSON payload
```

## Application lifespan and startup flow

The `lifespan` context manager in `backend/app/main.py` controls initialization. On startup it launches two background tasks without awaiting them:

- `load_heavy_components(app)`, initializes `GitHubScraper`, `VectorStore`, and `RAGSystem`, then seeds demo embeddings if the collection is empty.
- `ensure_models(app)`, when `settings.ollama_auto_pull` is enabled, checks `test_connection()` and pulls each model listed in `settings.ollama_models` via `OllamaService.pull_model()`.

Before the tasks start, both flags are reset so requests during warmup see a consistent state: `rag_available`, `rag_loading`, `ollama_available` and `models_ready` all default to `False` on `app.state`. If importing the RAG modules raises `ImportError` (or initialization fails), `load_heavy_components()` logs the reason and leaves `rag_available` false so RAG endpoints report `503` instead of crashing the app.

Figure: Startup and shutdown flow
```mermaid
sequenceDiagram
    participant U as Uvicorn
    participant F as FastAPI lifespan
    participant H as load_heavy_components
    participant O as ensure_models
    U->>F: startup
    F->>F: reset app.state flags
    F->>H: create_task (background)
    F->>O: create_task if auto_pull
    H->>H: init GitHubScraper, VectorStore, RAGSystem
    H-->>F: set app.state.rag_available
    O->>O: test connection and pull models
    F->>F: serve requests
    U->>F: shutdown
    F->>F: await cleanup_services()
```

Module-level setup in `main.py` also configures audit logging before the app is created: `os.umask(0o077)` plus a `logging.config.dictConfig` call with three handlers for the `vulnerable_llms` and `uvicorn` loggers, `console` (`StreamHandler` to stdout), `audit_file` (`TimedRotatingFileHandler` writing `logs/app_audit.log`, rotating at midnight with `backupCount=AUDIT_RETENTION_DAYS`, default `365`), and `syslog_critical` (`SysLogHandler` at `CRITICAL`, default address `127.0.0.1:514`). The audit directory is created with mode `0o700` and files with `0o600`.

## Persistence and AI layer

The AI persistence layer lives in `backend/vector_store.py`, imported by `load_heavy_components()` together with the scraper:

```python
from github_scraper import GitHubScraper
from vector_store import VectorStore, RAGSystem

app.state.github_scraper = GitHubScraper()
app.state.vector_store = VectorStore()
app.state.rag_system = RAGSystem(app.state.vector_store)
```

### Vector store

`VectorStore` wraps **ChromaDB** with a persistent client and the `all-MiniLM-L6-v2` SentenceTransformer embedding model:

```python
self.client = chromadb.PersistentClient(
    path=str(self.persist_directory),
    settings=Settings(anonymized_telemetry=False, allow_reset=True)
)
self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
self.collection = self.client.get_or_create_collection(
    name="github_content",
    metadata={"description": "GitHub issues, PRs, and comments for RAG demo"}
)
```

The default persistence directory is `./chroma_db`, the collection is named `github_content`, and documents carry metadata fields `type`, `author`, `created_at`, `url` and `comment_id`. Two data-protection measures are applied on write: author names are pseudonymized to a SHA-256 hex digest via `_pseudonymize_author()`, and the text itself is encrypted with `Fernet` (`_encrypt_text()` / `_decrypt_text()`) using a key from `VECTOR_STORE_ENCRYPTION_KEY` or a generated `chroma_db/.encryption_key` file. Embeddings are computed from the plaintext before encryption. Deletion helpers `delete_by_author()`, `delete_by_url()` and `purge_expired()` operate on the hashed/plain metadata accordingly. The file also patches NumPy attributes (`np.float_`, `np.int_`, `np.uint`, `np.NaN`) at import time for ChromaDB compatibility, so import it before using NumPy 2.x code paths.

### RAG system

`RAGSystem` sits on top of `VectorStore`. Its `generate_context(query, max_context_length=2000)` calls `vector_store.query(query, n_results=3)` and concatenates the retrieved snippets into the prompt context. The method is documented in code as "intentionally vulnerable to prompt injection", retrieved content is inserted verbatim, which is the injection point the RAG attack scenario exploits. The end-to-end data flow belongs to [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4).

### Seeding

If the vector collection is empty at startup, `load_heavy_components()` inserts three demo chunks covering password encryption, database privacy, and authentication topics. These allow the vector store to be queried immediately, even before any GitHub content is scraped.

## API versioning scheme

The API prefix used by the application is `/api/v1/2025`. The backend reports it through the development root endpoint (`api_base`) and the routers are organized under this prefix. Versioning is expressed in the URL path rather than through headers or query parameters.

### Static serving in production

When `settings.is_production` is true, `create_app()` mounts the compiled frontend:

```python
static_dir = get_static_dir()  # backend/static, working-directory independent
app.mount("/assets", StaticFiles(directory=str(static_dir / "assets")), name="assets")

@app.get("/")
async def serve_react_app():
    return FileResponse(str(static_dir / "index.html"))

@app.get("/{path:path}")
async def serve_react_files(path: str):
    if path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    ...
```

`get_static_dir()` resolves to `backend/static` relative to `main.py`, so static serving works regardless of the working directory. The catch-all route resolves the requested path against the static directory, serves the file only if `file_path.is_relative_to(base)` and it exists, and otherwise falls back to `index.html` for client-side routing. It explicitly refuses `api/` paths so API 404s are not masked as SPA routes. If the directory is missing, `create_app()` logs `Static directory not found` and skips the mount.

### Development frontend selection

In development the frontend and backend run on different origins: the Vite dev server at `http://localhost:3000` and the FastAPI backend at port `5000`. The backend's development root endpoint explicitly advertises the frontend origin and API prefix. In production both are served from the same FastAPI origin, so no separate frontend base URL is required. The build and serving details are covered in [Frontend Build and Express Serving Runtime (Dev, HTTP/HTTPS, Production)](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159).

## Docker multi-stage build

The `Dockerfile` defines three stages.

Figure: Docker build stages
```mermaid
graph LR
    Builder["builder"] --> Development["development"]
    Builder --> Production["production"]
```

### Stage 1: Builder

Based on `python:3.11-slim`, this stage:

1. Installs system dependencies and Node.js 22.
2. Installs Python dependencies from `requirements.txt`.
3. Copies `backend/` and `scripts/`.
4. Runs `python backend/scripts/precompute_common_word_embeddings.py`.
5. Installs frontend dependencies with `npm ci` and builds the frontend with `npm run build`.

### Stage 2: Development

Built `FROM builder`, this stage adds the development toolchain:

- Installs `watchdog` for file watching.
- Sets `ENVIRONMENT=development` and `NODE_ENV=development`.
- Sets `PYTHONPATH=/app:/app/backend`.
- Exposes ports `5000` (backend) and `3000` (frontend dev server).
- Runs `/app/scripts/docker-dev-start.sh` as the container command.

### Stage 3: Production

Built from a fresh `python:3.11-slim` base, this stage keeps the runtime lean:

- Copies Python packages from the builder's `/usr/local`.
- Copies the backend source.
- Copies the built frontend from `/app/frontend/build` into `/app/backend/static/`.
- Sets `PYTHONPATH=/app:/app/backend`.
- Runs Uvicorn directly:

```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]
```

The `WORKDIR` is `/app/backend`, so `main:app` resolves through the configured `PYTHONPATH`. For the model provisioning side of the stack, see [LLM Runtime and Model Provisioning (Ollama, Embeddings Cache, Offline Operation)](doc:36b9b554-5934-4fbb-ab15-dc05017c1a34).

## Where changes belong

Use this map to locate where a change should be made.

| Change | Primary location |
|---|---|
| Add a new endpoint or API route | `backend/app/routers/` and `create_app()` in `backend/app/main.py` |
| Add a new vulnerability demo | `backend/app/services/vulnerability_analyzer.py`; register it in `_register_demos()` |
| Change system prompts or attack patterns | `backend/app/utils/patterns.py` or the demo class in `vulnerability_analyzer.py` |
| Change LLM transport behavior | `backend/app/services/ollama.py` |
| Change RAG context building or storage | `backend/vector_store.py` |
| Change ingestion from GitHub | `GitHubScraper`, initialized in `load_heavy_components()` in `backend/app/main.py` |
| Add or change configuration | `backend/app/config.py` |
| Change API key or RAG write authentication | `verify_api_key` in `backend/app/main.py` and `require_rag_write_authorization` in `backend/app/dependencies.py` |
| Change CORS, logging, or error middleware | `backend/app/middleware/` |
| Change log handlers or audit retention | `logging_config` and `AUDIT_LOG_*` in `backend/app/main.py` |
| Change startup/shutdown behavior | `lifespan()` in `backend/app/main.py` |
| Change static serving or SPA fallback | `create_app()` and `get_static_dir()` in `backend/app/main.py` |
| Change container or build steps | `Dockerfile` |

## Related

- [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641)
- [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4)
- [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6)
- [How to Add a New RAG Content Source or Poisoned Document](doc:16f585d5-9d17-4451-aca2-612fabc13f36)
- [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9)