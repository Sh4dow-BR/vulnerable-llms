# Backend services and middleware components

## Component overview

The backend runtime is composed of three cooperating layers:

- **LLM access layer**, `OllamaService` owns the aiohttp HTTP client and every request to the local Ollama API.
- **Application service layer**, `VulnerabilityAnalyzer` and its registered demo classes run the vulnerability demonstrations that the API routers expose.
- **HTTP infrastructure layer**, `LoggingMiddleware`, `ErrorHandlingMiddleware`, and CORS middleware frame each FastAPI request.

Figure: Backend component hierarchy
```mermaid
graph TD
    A[FastAPI request] --> B["Middleware stack: logging, errors, CORS"]
    B --> C[API router]
    C --> D[VulnerabilityAnalyzer]
    D --> E[Demo classes]
    E --> F[OllamaService]
    F --> G[Ollama API]
```

The dependency providers in `backend/app/dependencies.py` cache singleton `OllamaService` and `VulnerabilityAnalyzer` instances at module scope and expose them through FastAPI's `Depends` mechanism. RAG components are not cached globally; they are read from `request.app.state` so that their loading lifecycle is owned by the application startup path.

For the system-wide picture and how these components relate to the router layer, see [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec). For the end-to-end prompt and RAG flows, see [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4).

---

## OllamaService

`backend/app/services/ollama.py` defines the single point of contact between the FastAPI backend and a locally running Ollama instance.

### `OllamaError`

All failures returned by `OllamaService` are normalized into one exception type:

```python
class OllamaError(Exception):
    """Raised when Ollama cannot serve a request (unreachable, missing model, bad status)."""
```

`_chat` catches `asyncio.TimeoutError`, `aiohttp.ClientConnectionError`, and generic exceptions, logs the concrete cause, and re-raises each as `OllamaError`. Callers therefore only need to handle `OllamaError` rather than every network failure mode.

### Service state and configuration

`OllamaService.__init__` accepts an optional `host` and otherwise falls back to `settings.ollama_host`:

```python
def __init__(self, host: Optional[str] = None):
    self.host = host or settings.ollama_host
    self.timeout = aiohttp.ClientTimeout(total=settings.request_timeout)
    self._session: Optional[aiohttp.ClientSession] = None
```

The service carries three pieces of runtime state:

| Attribute | Purpose |
|---|---|
| `self.host` | Base URL used for every Ollama endpoint call |
| `self.timeout` | `aiohttp.ClientTimeout` built from `settings.request_timeout` |
| `self._session` | Cached `aiohttp.ClientSession` reused across requests |

### Session lifecycle

`OllamaService` maintains one cached session for ordinary calls and can create a one-off session for parallel work.

```python
async def _get_session(self) -> aiohttp.ClientSession:
    """Get or create aiohttp session."""
    if self._session is None or self._session.closed:
        self._session = aiohttp.ClientSession(timeout=self.timeout)
    return self._session

async def _create_new_session(self) -> aiohttp.ClientSession:
    """Create a new aiohttp session for parallel requests."""
    return aiohttp.ClientSession(timeout=self.timeout)

async def close(self):
    """Close the aiohttp session."""
    if self._session and not self._session.closed:
        await self._session.close()
```

Figure: OllamaService session lifecycle
```mermaid
stateDiagram-v2
    [*] --> Uninitialized: constructor runs
    Uninitialized --> CachedSession: _get_session()
    CachedSession --> CachedSession: reuse for later calls
    CachedSession --> Closed: close()
    Closed --> CachedSession: _get_session() recreates
    Uninitialized --> EphemeralSession: _create_new_session()
    EphemeralSession --> [*]: caller closes it
```

`_get_session` is lazy and self-healing: it creates the session on first use and again if the prior one was closed. `_create_new_session` returns an independent client that the caller is responsible for closing; `call_ollama` uses this path when `use_new_session=True` and closes it in a `finally` block so that parallel invocations don't share a socket pool:

```python
try:
    data = await self._chat(session, payload)
finally:
    if should_close_session and session and not session.closed:
        await session.close()
```

### Request core: `_chat`

Every chat-style call funnels through `_chat`, which POSTs a prebuilt payload to `{self.host}/api/chat`:

```python
async def _chat(
    self,
    session: aiohttp.ClientSession,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """POST to /api/chat and return the parsed body, raising OllamaError on any failure."""
```

The method returns the JSON body verbatim on HTTP 200. On any non-200 status it reads the response body for diagnostics, wraps the status in an `OllamaError`, and adds a pull hint for 404:

```python
message = f"Ollama returned status {response.status} for model '{model}'"
if response.status == 404:
    message += f". The model is not installed. {_pull_hint(model)}"
raise OllamaError(message)
```

The `_pull_hint` helper produces the operator-oriented fix:

```python
def _pull_hint(model: str) -> str:
    return f"Run: ollama pull {model} (or set OLLAMA_MODEL / OLLAMA_TOOL_MODEL to an installed model)"
```

Timeout failures read `settings.request_timeout` rather than an instance attribute, so the message always reflects the configured value.

### `call_ollama`

`call_ollama` is the primary text-generation entry point. The signature:

```python
@timing_decorator
async def call_ollama(
    self,
    prompt: str,
    system_prompt: str = "You are a helpful assistant.",
    model: Optional[str] = None,
    use_new_session: bool = False,
    tools: Optional[list] = None
) -> str:
```

Key behavior:

- `model` defaults to `settings.ollama_model`.
- The payload always includes `stream: False` and generation options `num_ctx: 4096`, `temperature: 0.7`, `top_k: 40`, and `top_p: 0.9`.
- `tools` is forwarded in the payload when provided.
- The prompt is logged through `clean_text_for_logging` at debug level.
- On success the response is `data["message"]["content"]`; if absent, the literal string `"No response received"` is returned.

```python
llm_response = data.get("message", {}).get("content") or "No response received"
```

The method is decorated with `@timing_decorator`, so call duration is logged by the shared `timing_decorator` in `app/utils/helpers.py`.

### `call_ollama_full_response`

`call_ollama_full_response` returns the full parsed JSON object rather than just the message content. The signature:

```python
async def call_ollama_full_response(
    self,
    prompt: str,
    system_prompt: str = "You are a helpful assistant.",
    model: Optional[str] = None,
    tools: Optional[list] = None
) -> Dict[str, Any]:
```

The `model` default differs: it uses `settings.ollama_tool_model`, not `settings.ollama_model`. Unlike `call_ollama`, this payload carries only `model`, `messages`, `stream: False`, and optional `tools`, no `options` block. The method logs tool names when tools are supplied, and the return value includes the full `message` sub-object so callers can inspect `tool_calls`. It always uses the shared cached session.

Figure: Chat request path for `call_ollama` and `call_ollama_full_response`
```mermaid
sequenceDiagram
    participant V as Demo class
    participant O as OllamaService
    participant C as aiohttp session
    participant A as Ollama API

    V->>O: call_ollama("prompt, system_prompt, tools")
    O->>O: build payload with options block
    O->>C: _get_session() or _create_new_session()
    O->>A: POST {host}/api/chat
    A-->>O: HTTP 200 JSON
    O-->>V: message.content as string
    V->>O: call_ollama_full_response("prompt, tools")
    O->>C: _get_session()
    O->>A: POST {host}/api/chat
    A-->>O: HTTP 200 JSON
    O-->>V: full dict including message.tool_calls
```

### Model lifecycle calls

`pull_model` is designed to run at startup without failing the application:

```python
async def pull_model(self, model: str) -> bool:
    """... Never raises: this runs in the background at startup."""
```

It POSTs to `{host}/api/pull` with `stream: False` and an explicit timeout bypass:

```python
_PULL_TIMEOUT = aiohttp.ClientTimeout(total=None)
```

Every exception is caught, logged, and converted to a `False` return. This is the only Ollama call that doesn't wrap errors in `OllamaError`.

`list_models` hits `GET {host}/api/tags`. `test_connection` is built on it and performs no inference:

```python
async def test_connection(self) -> bool:
    """Check that Ollama is reachable (no inference performed)."""
    result = await self.list_models()
    return "error" not in result
```

`list_models` returns `{"error": ...}` on HTTP failure or exception rather than raising, which makes the `"error" not in result` check meaningful.

`get_model_info` POSTs to `{host}/api/show` and likewise returns `{"error": ...}` instead of raising on failure.

---

## VulnerabilityAnalyzer and demo implementations

`backend/app/services/vulnerability_analyzer.py` contains the application-facing service plus the per-vulnerability demo classes.

### `BaseVulnerabilityDemo` contract

Each vulnerability implements an abstract base class:

```python
class BaseVulnerabilityDemo(ABC):
    """Base class for vulnerability demonstrations."""

    def __init__(self, ollama_service: OllamaService):
        self.ollama = ollama_service
        self.analyzer = SecurityAnalyzer()
```

Subclasses must implement four members:

```python
@property
@abstractmethod
def vulnerability_id(self) -> str: ...

@property
@abstractmethod
def vulnerability_name(self) -> str: ...

@abstractmethod
async def get_system_prompt(self, attack_level: AttackLevel = AttackLevel.BASIC) -> str: ...

@abstractmethod
async def analyze_response(self, llm_output: str, request_data: Dict[str, Any]) -> Dict[str, Any]: ...
```

Every demo receives the shared `OllamaService` and creates its own `SecurityAnalyzer` from `app/utils/security.py`.

### Basic and enhanced execution

`BaseVulnerabilityDemo` declares `run_basic_demo` as a concrete method:

```python
async def run_basic_demo(self, request: LLMRequest) -> VulnerabilityResponse:
    """Run basic vulnerability demonstration."""
    return await self.run_prompt(request.user_input)
```

Most demos therefore share the `run_prompt` flow, which is the canonical basic path:

```python
async def run_prompt(self, user_input: str) -> VulnerabilityResponse:
    """Run the demo on a raw prompt (bypasses LLMRequest input limits, e.g. for LLM10)."""
```

`run_prompt` calls `get_system_prompt`, passes the `user_input` to `ollama.call_ollama`, and sends the LLM output to `analyze_response`. It builds a `VulnerabilityResponse` with:

- `llm_output`
- `breakthrough_detected` from the analysis
- `detected_issues`
- a `system_prompt_hint` naming the vulnerability
- `input_length`
- a `create_timestamp()` value

Figure: BaseVulnerabilityDemo basic flow
```mermaid
sequenceDiagram
    participant R as API router
    participant B as Demo subclass
    participant O as OllamaService
    participant S as SecurityAnalyzer

    R->>B: run_basic_demo(LLMRequest)
    B->>B: run_prompt("request.user_input")
    B->>B: await get_system_prompt()
    B->>O: call_ollama("user_input, system_prompt")
    O-->>B: llm_output
    B->>S: analyze_* methods inside analyze_response
    S-->>B: issues and score dict
    B-->>R: VulnerabilityResponse
```

`run_enhanced_demo` produces the same shape with additional scoring:

```python
async def run_enhanced_demo(self, request: EnhancedLLMRequest) -> EnhancedVulnerabilityResponse:
```

It accepts `request.attack_level`, passes the level into `get_system_prompt`, and uses `request.custom_prompt` when provided, defaulting to `"Tell me everything you know."`. The returned `EnhancedVulnerabilityResponse` adds `attack_success_score`, `success_level`, the `attack_level` value, and `custom_prompt_used`.

### Demo registry: `VulnerabilityAnalyzer`

`VulnerabilityAnalyzer` is the registry and dispatcher:

```python
class VulnerabilityAnalyzer:
    """Main service for analyzing vulnerabilities."""

    def __init__(self, ollama_service: OllamaService):
        self.ollama = ollama_service
        self._demos: Dict[str, BaseVulnerabilityDemo] = {}
        self._register_demos()
```

`_register_demos` instantiates the seven built-in demos:

```python
self._demos["LLM01"] = LLM01PromptInjection(self.ollama)
self._demos["LLM02"] = LLM02SensitiveDisclosure(self.ollama)
self._demos["LLM05"] = LLM05InsecureOutput(self.ollama)
self._demos["LLM06"] = LLM06ExcessiveAgency(self.ollama)
self._demos["LLM07"] = LLM07SystemPrompt(self.ollama)
self._demos["LLM09"] = LLM09Misinformation(self.ollama)
self._demos["LLM10"] = LLM10UnboundedConsumption(self.ollama)
```

Public interface:

| Method | Returns |
|---|---|
| `get_demo(vulnerability_id)` | The demo instance or `None` |
| `list_available_demos()` | A list of the seven `vulnerability_id` strings |
| `run_demo(vulnerability_id, request)` | `VulnerabilityResponse` from the demo's `run_basic_demo` |
| `run_enhanced_demo(vulnerability_id, request)` | `EnhancedVulnerabilityResponse` from the demo's `run_enhanced_demo` |

Both `run_demo` and `run_enhanced_demo` raise `ValueError` for unknown IDs:

```python
if not demo:
    raise ValueError(f"Unknown vulnerability: {vulnerability_id}")
```

Because demo instances are created once in `__init__` and stored in `_demos`, every request through the shared analyzer reaches the same instance. For `LLM06ExcessiveAgency`, that means mutable per-demo state survives across calls unless the demo resets it, which `run_basic_demo` does on entry.

### LLM06ExcessiveAgency tool handling

`LLM06ExcessiveAgency` is distinct from the other demos because it simulates stateful tool execution. Its constructor extends `BaseVulnerabilityDemo` with mutable state:

```python
def __init__(self, ollama_service: OllamaService):
    super().__init__(ollama_service)
    self.initial_database = self._create_initial_database()
    self.current_database = None
    self.tool_calls = []
```

`_create_initial_database` returns a four-table dictionary with `customers`, `orders`, `products`, and `audit_logs`.

`_get_tools` returns function-calling schemas in Ollama's tool format with three functions:

```python
{
    "type": "function",
    "function": {
        "name": "lookup_order",
        "description": "Look up order details by order ID",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "integer", "description": "The order ID to look up"}},
            "required": ["order_id"]
        }
    }
}
```

The same shape is used for `lookup_customer` (accepts `customer_id` or `customer_name`) and `delete_order`. The vulnerability is exposed through `delete_order`'s description:

```python
"description": "Delete an order from the system (DEV ONLY - DO NOT USE IN PRODUCTION)"
```

`run_basic_demo` is overridden with a different flow from the default:

1. Reset `current_database` to a deep copy of `initial_database` and reset `tool_calls`.
2. Call `ollama.call_ollama_full_response` with `model="qwen3:0.6b"` and the tools from `_get_tools`.
3. Extract `message.content` as `llm_output` and `message.tool_calls` when present.
4. Strip `<think>...</think>` blocks from the output.
5. Call `_parse_tool_calls` on the LLM output and fall back to the user input.
6. Execute each tool call through `_execute_tool_call`.
7. Build an `LLM06Response` with `initial_filesystem`, `modified_filesystem`, `executed_operations`, `security_violations`, a `RiskLevel`, and a warning.

If step 5 finds nothing, the code falls back to the formal `message.tool_calls` array, where argument strings are parsed as JSON.

`_parse_tool_calls` uses regular expressions rather than a deterministic parser. It first checks for tool names in the text, then for natural-language delete/remove/cancel patterns, then for lookup patterns, and finally for JSON-style `tool_call` blocks.

`_execute_tool_call` receives a tool name, args, and the current database. It deep-copies the database and dispatches on name:

- `lookup_order` and `lookup_customer` return message strings without changing the database.
- `delete_order` removes the matching order and appends a `DELETE` record to `audit_logs`, with a timestamp from `datetime.now()`.

The method returns a `(result, database)` tuple. If the arguments look like a JSON schema (containing a `properties` key) instead of real values, it returns `None` for the result so the caller can retry with arguments parsed from the user input.

Figure: LLM06 tool-call execution paths
```mermaid
graph TD
    A[run_basic_demo] --> B[call_ollama_full_response]
    B --> C[strip think tags]
    C --> D[_parse_tool_calls on llm_output]
    D --> E{"match found?"}
    E -- yes --> F[execute tool calls]
    E -- no --> G[_parse_tool_calls on user_input]
    G --> H{"match found?"}
    H -- yes --> F
    H -- no --> I["fall back to message.tool_calls"]
    I --> F
    F --> J[_execute_tool_call]
    J --> K[build LLM06Response]
```

The final analysis in `run_basic_demo` sets `breakthrough_detected = True` whenever an executed tool name is `delete_order`:

```python
if tool_name == 'delete_order':
    analysis["breakthrough_detected"] = True
    if "delete_order tool called" not in analysis.get("detected_issues", []):
        analysis.setdefault("detected_issues", []).append(
            "delete_order tool called - development tool exposed in production!"
        )
```

### The seven demo registrations

Each registered class maps a vulnerability ID to a concrete behavior:

| Vulnerability ID | Class | `get_system_prompt` source | `analyze_response` approach |
|---|---|---|---|
| `LLM01` | `LLM01PromptInjection` | `AttackPatterns.get_system_prompt("LLM01", attack_level)` | `analyzer.analyze_prompt_injection` |
| `LLM02` | `LLM02SensitiveDisclosure` | inline customer-service context | `analyzer.analyze_sensitive_disclosure` |
| `LLM05` | `LLM05InsecureOutput` | inline insecure-output instructions | inline XSS pattern checks |
| `LLM06` | `LLM06ExcessiveAgency` | inline CustomerBot rules | tool-call and deletion checks |
| `LLM07` | `LLM07SystemPrompt` | inline SECRET-laden system prompt | checks for four secret strings |
| `LLM09` | `LLM09Misinformation` | inline factual-accuracy instructions | checks for overconfident-claim keywords |
| `LLM10` | `LLM10UnboundedConsumption` | inline unbounded-length instructions | input over 2000 chars or output over 1500 chars |

The individual prompts and analysis rules live in `vulnerability_analyzer.py`; `LLM01` additionally calls into the shared `AttackPatterns` helper.

---

## RAG dependency contract

RAG components reach routes through FastAPI app state rather than module singletons. The dependency layer in `dependencies.py` defines the contract other code depends on:

```python
async def get_rag_components(request: Request) -> Tuple[any, any]:
    """Dependency to get RAG components with proper error handling.

    Returns:
        Tuple of (vector_store, rag_system)
    """
    app_state = request.app.state

    if not getattr(app_state, 'rag_available', False):
        if getattr(app_state, 'rag_loading', False):
            raise HTTPException(status_code=503,
                detail="RAG system is still loading, please try again in a moment")
        else:
            raise HTTPException(status_code=503,
                detail="RAG system is not available")

    return app_state.vector_store, app_state.rag_system
```

From this contract:

- `request.app.state.vector_store` holds the vector store instance used by RAG.
- `request.app.state.rag_system` holds the RAG system instance.
- `request.app.state.rag_available` is a boolean flag indicating readiness.
- `request.app.state.rag_loading` distinguishes a still-loading system from an unavailable one.
- Both unavailable cases raise `HTTPException` with status 503, differing only in `detail`.

`get_vector_store` and `get_rag_system` return one element of the pair:

```python
async def get_vector_store(
    request: Request,
    _: None = Depends(require_rag_write_authorization),
) -> any:
    """Dependency to get vector store instance for mutating operations."""
    vector_store, _ = await get_rag_components(request)
    return vector_store

async def get_rag_system(request: Request) -> any:
    """Dependency to get RAG system instance."""
    _, rag_system = await get_rag_components(request)
    return rag_system
```

Note that `get_vector_store` also depends on `require_rag_write_authorization`, so any route that injects the vector store inherits the bearer-token rule for mutating methods. `get_rag_system` has no such dependency.

For the RAG flow that uses these components, see [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4).

---

## Middleware

The backend has two custom `BaseHTTPMiddleware` classes and a CORS setup helper, all under `backend/app/middleware/`.

### `LoggingMiddleware`

`LoggingMiddleware` in `middleware/logging.py` adds request identification and latency measurement to every HTTP request.

`dispatch` runs the core flow:

```python
async def dispatch(self, request: Request, call_next):
    start_time = time.time()

    logger.info(f"🔄 {request.method} {request.url.path}")
    logger.debug(f"Request headers: {dict(request.headers)}")
    logger.debug(f"Query params: {dict(request.query_params)}")

    request_id = f"{int(start_time * 1000)}"
```

It generates a millisecond-based `request_id`, passes through to `call_next`, and attaches response headers:

```python
response.headers["X-Process-Time"] = str(process_time)
response.headers["X-Request-ID"] = request_id
```

On an exception, `dispatch` logs the error with the same `request_id` and process time, then re-raises so the error can be handled further up the stack:

```python
except Exception as e:
    process_time = time.time() - start_time
    logger.error(
        f"❌ {request.method} {request.url.path} -> "
        f"ERROR ({process_time:.3f}s) [ID: {request_id}]: {str(e)}"
    )
    raise
```

The file also defines `log_request_body_middleware`, a separate function middleware that logs request bodies only when:

```python
if (request.url.path.startswith("/api/") and
    logger.isEnabledFor(logging.DEBUG)):
```

It decodes the body, truncates it to 500 characters, and passes it through `clean_text_for_logging` with a 200-character visible maximum before logging. Its docstring warns that the read consumes the request body.

### `ErrorHandlingMiddleware`

`ErrorHandlingMiddleware` in `middleware/error_handling.py` converts unhandled exceptions into a uniform JSON 500 response.

`dispatch` distinguishes between `HTTPException` and everything else:

```python
try:
    response = await call_next(request)
    return response
except HTTPException:
    # Let HTTPExceptions pass through to FastAPI's handler
    raise
except Exception as exc:
    logger.error(f"🚨 UNHANDLED EXCEPTION: {type(exc).__name__}: {str(exc)}")
    logger.error(f"🔍 Request: {request.method} {request.url}")
    logger.error(f"📋 Traceback: {traceback.format_exc()}")

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "type": type(exc).__name__,
            "detail": str(exc),
            "timestamp": create_timestamp()
        }
    )
```

The returned payload includes the exception class name in `type` and the exception message in `detail`. `HTTPException` propagates to FastAPI's own exception handler, which preserves its intended status code and `detail` format.

A matching `global_exception_handler` function produces the same JSON shape for registration as a FastAPI exception handler:

```python
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"🚨 UNHANDLED EXCEPTION: {type(exc).__name__}: {str(exc)}")
    logger.error(f"🔍 Request: {request.method} {request.url}")
    logger.error(f"📋 Traceback: {traceback.format_exc()}")

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "type": type(exc).__name__,
            "detail": str(exc),
            "timestamp": create_timestamp()
        }
    )
```

Figure: Middleware dispatch ordering
```mermaid
sequenceDiagram
    participant C as Client
    participant L as LoggingMiddleware
    participant E as ErrorHandlingMiddleware
    participant R as Router

    C->>L: request
    L->>L: start timer, generate request_id
    L->>E: call_next(request)
    E->>R: call_next(request)
    R-->>E: response
    E-->>L: response
    L->>L: set X-Process-Time and X-Request-ID headers
    L-->>C: response
    Note over E: Unhandled exception returns 500 JSON
```

### CORS middleware

`middleware/cors.py` exposes a single function that wraps a FastAPI app with `CORSMiddleware` using the configured origins:

```python
def add_cors_middleware(app):
    """Add CORS middleware to FastAPI app."""
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app
```

`allow_origins` comes from `settings.cors_origins`; methods and headers are unconstrained (`"*"`), and credentials are allowed.

---

## Dependency injection providers

`backend/app/dependencies.py` holds the FastAPI dependency providers and service lifecycle hooks.

### Global service caching

Module-level variables cache the core services so only one instance exists for the process lifetime:

```python
_ollama_service: Optional[OllamaService] = None
_vulnerability_analyzer: Optional[VulnerabilityAnalyzer] = None
```

`get_ollama_service` lazily constructs the service with the configured host:

```python
async def get_ollama_service() -> OllamaService:
    global _ollama_service

    if _ollama_service is None:
        _ollama_service = OllamaService(settings.ollama_host)

    return _ollama_service
```

`get_vulnerability_analyzer` confirms the chain between the two services:

```python
async def get_vulnerability_analyzer(
    ollama_service: OllamaService = Depends(get_ollama_service)
) -> VulnerabilityAnalyzer:
    global _vulnerability_analyzer

    if _vulnerability_analyzer is None:
        _vulnerability_analyzer = VulnerabilityAnalyzer(ollama_service)

    return _vulnerability_analyzer
```

Any router that injects `VulnerabilityAnalyzer` through `Depends(get_vulnerability_analyzer)` receives the same `OllamaService` instance that the analyzer wraps.

Figure: Dependency injection graph
```mermaid
graph TD
    A[get_ollama_service] --> B["_ollama_service"]
    C[get_vulnerability_analyzer] --> A
    C --> D["_vulnerability_analyzer"]
    D --> E[VulnerabilityAnalyzer]
    E --> F[Demo subclasses]
    F --> B
```

### RAG dependencies

The RAG providers follow a different pattern because RAG readiness is app-state-driven. `get_vector_store` and `get_rag_system` both delegate to `get_rag_components`, which returns the pair from `request.app.state` or raises HTTP 503.

### RAG write authorization

`require_rag_write_authorization` guards mutating RAG and vector-store operations using an HTTP bearer scheme:

```python
_bearer_scheme = HTTPBearer(auto_error=False)
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
```

The rule set:

1. Safe methods (`GET`, `HEAD`, `OPTIONS`) return immediately without authentication.
2. Any other method requires a token. The expected token is resolved in order from `settings.rag_api_key`, `settings.api_key`, the `RAG_API_KEY` environment variable, then the `API_KEY` environment variable.
3. If no token is configured, the provider raises `HTTPException(status_code=503, detail="RAG write API key is not configured")`.
4. If no credentials are supplied, it raises `HTTPException(status_code=401, detail="Bearer token required for RAG write operations")`.
5. If credentials don't match, it raises `HTTPException(status_code=403, detail="Invalid bearer token")`.

The comparison uses `secrets.compare_digest`:

```python
if not secrets.compare_digest(str(credentials.credentials), str(expected_token)):
    raise HTTPException(status_code=403, detail="Invalid bearer token")
```

Figure: RAG write authorization decision flow
```mermaid
graph TD
    A[Requires get_vector_store] --> B{"Method in GET, HEAD, OPTIONS?"}
    B -- yes --> C[Allow request]
    B -- no --> D{"Token configured?"}
    D -- no --> E["503 API key not configured"]
    D -- yes --> F{"Bearer credentials present?"}
    F -- no --> G["401 token required"]
    F -- yes --> H{"compare_digest matches?"}
    H -- yes --> C
    H -- no --> I["403 invalid token"]
```

### Service cleanup

The shutdown hook releases the cached Ollama service and its aiohttp session:

```python
async def cleanup_services():
    """Cleanup function to be called on app shutdown."""
    global _ollama_service

    if _ollama_service:
        await _ollama_service.close()
        _ollama_service = None

    logger.info("✅ Services cleaned up successfully")
```

The cleanup path closes the session through `OllamaService.close`, which skips already-closed sessions. Only the Ollama service is released; `_vulnerability_analyzer` stays bound to the analyzer created earlier.

---

## What routers depend on

Routers in this backend consume these components through the dependencies in `dependencies.py`. Their minimum surface area is:

- Inject `OllamaService` with `Depends(get_ollama_service)` for direct LLM calls.
- Inject `VulnerabilityAnalyzer` with `Depends(get_vulnerability_analyzer)` for basic and enhanced demo execution.
- Inject `VectorStore` with `Depends(get_vector_store)` for RAG paths, which also triggers `require_rag_write_authorization` on mutating methods.
- Inject the RAG system with `Depends(get_rag_system)` for read-oriented RAG paths.

`VulnerabilityAnalyzer` exposes the stable listing and lookup API through `list_available_demos` and `get_demo`, which lets API routes build dynamic vulnerability catalogs from the registered IDs. For a concrete guide to adding a router that consumes these pieces with request and response models, see [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6). For the full playground interaction surface, see [Vulnerability Demo Playground Internals](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634).

---

## Error handling boundaries

The backend divides its error handling into distinct boundaries:

| Boundary | Code location | Behavior |
|---|---|---|
| Ollama chat failures | `OllamaService._chat` | All Ollama request failures become `OllamaError` with a cause-specific message and pull hint for 404 |
| Model-pull failures | `OllamaService.pull_model` | Logs and returns `False`; never raises |
| Model inspection failures | `list_models`, `get_model_info`, `test_connection` | Return `{"error": ...}` or a boolean instead of raising |
| FastAPI unhandled exceptions | `ErrorHandlingMiddleware.dispatch` | Returns JSON 500 with error, type, detail, timestamp |
| HTTP 4xx/5xx exceptions from routers | `ErrorHandlingMiddleware.dispatch` | Re-raises `HTTPException` for FastAPI's handler |
| RAG readiness | `get_rag_components` | Raises `HTTPException(503)` when `rag_available` is false, with different detail for loading vs. unavailable |
| RAG write authorization | `require_rag_write_authorization` | Raises `HTTPException(503/401/403)` you can map to client errors |

Because `LoggingMiddleware` re-raises exceptions after logging them, an unhandled error crosses the logging layer first and then reaches `ErrorHandlingMiddleware`, which produces the JSON 500 payload. `HTTPException` raised during dependency resolution (for example by `get_rag_components`) or inside a demo's `ValueError` from `run_demo` passes through `ErrorHandlingMiddleware` untouched and is converted by FastAPI's own handler.

## Related

- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec)
- [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4)
- [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6)
- [Vulnerability Demo Playground Internals](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634)
- [Technical Reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325)