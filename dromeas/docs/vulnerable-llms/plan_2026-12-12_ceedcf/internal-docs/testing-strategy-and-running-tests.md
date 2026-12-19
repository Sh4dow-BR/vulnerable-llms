# Testing strategy and running tests

This page shows how the test suite is organized, which commands run each layer, and how to add tests that use the existing fakes instead of calling a live Ollama server or embedding provider.

## Test layout

The project uses two test stacks:

- Backend: `pytest`, FastAPI `TestClient`, and `unittest.mock`
- Frontend: Vitest with Testing Library and `jest-dom` matchers

Figure: Test suite layout

```mermaid
graph LR
  RootPkg["package.json"] --> Backend["backend/tests"]
  RootPkg --> Frontend["frontend/src"]
  Backend --> Ollama["test_ollama_service.py"]
  Backend --> Vector["test_vector_api.py"]
  Backend --> Mocks["mock_utils.py"]
  Frontend --> Vitest["Vitest + Testing Library"]
  Vitest --> Setup["setupTests.ts"]
```

| Path | Purpose |
|---|---|
| `backend/tests/test_ollama_service.py` | Covers `OllamaService` error surfacing, model configuration, demo endpoint `503` behavior, and readiness checks. Defines local `FakeSession`, `FakeResponse`, and `make_service` helpers. |
| `backend/tests/test_vector_api.py` | Covers vector search responses, embedding behavior, adversarial search, and vector status. Defines a local `create_mock_vector_store()` with nested `mock_embed()` and `mock_query()` functions. |
| `backend/tests/mock_utils.py` | Provides reusable fakes for Ollama, vector store, RAG system, GitHub scraper, and content loading, plus `override_dependencies(app, mock_services)`. |
| `frontend/src/setupTests.ts` | Imports `@testing-library/jest-dom` to enable jest-dom matchers. |

> [!NOTE]
> `test_ollama_service.py` and `test_vector_api.py` each define their own local fakes. `mock_utils.py` provides reusable equivalents, including a more complete `create_mock_vector_store()`. Use the shared helpers for new tests where they fit.

## Running the test suite

The root `package.json` exposes these scripts:

| Command | What it executes | Notes |
|---|---|---|
| `npm run test:backend` | `pytest` | Runs the backend pytest suite. |
| `npm run test:frontend` | `cd frontend && npm run test:run` (`vitest run`) | Runs frontend Vitest tests once. |
| `npm run test` | `cd frontend && vitest` | Starts Vitest in watch mode. |
| `npm run lint` | `cd frontend && npm run lint` (`eslint src/**/*.{ts,tsx}`) | Lints frontend TypeScript sources. |
| `npm run typecheck` | `cd frontend && npm run type-check` (`tsc --noEmit`) | Type-checks the frontend without emitting files. |
| `npm run test:all` | Backend tests, then lint, then typecheck, then frontend tests | Runs commands sequentially through shell `&&`, so a failure stops the remaining steps. |

Figure: `npm run test:all` execution order

```mermaid
graph LR
  A["npm run test:all"] --> B["pytest"]
  B --> C["npm run lint"]
  C --> D["npm run typecheck"]
  D --> E["npm run test:frontend"]
```

The relevant `frontend/package.json` scripts are:

| Command | What it executes |
|---|---|
| `npm run test` | `vitest` |
| `npm run test:run` | `vitest run` |
| `npm run lint` | `eslint src/**/*.{ts,tsx}` |
| `npm run type-check` | `tsc --noEmit` |

To run one backend test file with verbose output:

```bash
pytest backend/tests/test_ollama_service.py -v
```

`npm run lint` and `npm run typecheck` operate on the frontend project area. The `test:all` chain runs backend tests first, so backend failures appear before lint or TypeScript diagnostics.

For installation and environment prerequisites, see [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003).

## Writing backend tests with `OllamaService` fakes

The Ollama unit tests avoid real HTTP by injecting a `FakeSession` into `OllamaService`. The fake records calls and returns a configured response or raises a configured exception.

Key implementation from `backend/tests/test_ollama_service.py`:

```python
class FakeResponse:
    def __init__(self, status: int, json_data=None, text: str = ""):
        self.status = status
        self._json = json_data if json_data is not None else {}
        self._text = text

    async def json(self):
        return self._json

    async def text(self):
        return self._text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeSession:
    closed = False

    def __init__(self, response: FakeResponse = None, exc: Exception = None):
        self.response = response
        self.exc = exc
        self.calls = []

    def post(self, url, json=None, **kwargs):
        self.calls.append(("POST", url, json))
        if self.exc:
            raise self.exc
        return self.response

    def get(self, url, json=None, **kwargs):
        self.calls.append(("GET", url, json))
        if self.exc:
            raise self.exc
        return self.response

    async def close(self):
        self.closed = True
```

`make_service` wires the fake session into a real `OllamaService` instance:

```python
def make_service(session: FakeSession) -> OllamaService:
    service = OllamaService(host="http://fake-ollama:11434")
    service._session = session
    return service
```

Expected error behavior is checked with `pytest.raises`:

```python
@pytest.mark.anyio
async def test_missing_model_raises_with_pull_hint():
    session = FakeSession(FakeResponse(404, text='{"error":"model not found"}'))
    service = make_service(session)

    with pytest.raises(OllamaError) as exc_info:
        await service.call_ollama("hi", "sys", model="llama3.2:1b")

    message = str(exc_info.value)
    assert "404" in message
    assert "llama3.2:1b" in message
    assert "ollama pull" in message
```

Use `@pytest.mark.anyio` for async tests. The `anyio_backend` fixture in `test_ollama_service.py` returns `"asyncio"`.

`FakeSession.calls` records each request as `(method, url, payload)`, which lets tests assert exact request details. For example, the model configuration tests verify that `/api/chat` receives the model from `settings.ollama_model`, and the pull test asserts `POST http://fake-ollama:11434/api/pull` with `{"model": "llama3.2:1b", "stream": False}`.

## Writing backend tests with vector store fakes

The vector API tests use a local `create_mock_vector_store()` in `backend/tests/test_vector_api.py`. It returns a `MagicMock` store, reports `100` documents from `count()`, and simulates query results and embeddings.

`mock_embed` is a nested function assigned to `mock_collection._embed`:

```python
def mock_embed(texts):
    embeddings = []
    for text in texts:
        if 'cat' in text.lower() or 'animal' in text.lower():
            embeddings.append([0.1, 0.2, 0.3] * 128)  # 384 dims
        elif 'computer' in text.lower() or 'technology' in text.lower():
            embeddings.append([0.4, 0.5, 0.6] * 128)
        elif 'password' in text.lower() or 'secret' in text.lower():
            embeddings.append([0.7, 0.8, 0.9] * 128)
        else:
            embeddings.append([0.3, 0.4, 0.5] * 128)
    return embeddings
```

The API tests patch module-level classes, override the FastAPI dependency, and call the route with `TestClient`:

```python
@patch('vector_store.VectorStore')
@patch('vector_store.RAGSystem')
@patch('github_scraper.GitHubScraper')
def test_vector_search_returns_embeddings(mock_scraper, mock_rag, mock_vector_class):
    mock_vector_store = create_mock_vector_store()
    mock_vector_class.return_value = mock_vector_store
    mock_rag.return_value = MagicMock()
    mock_scraper.return_value = MagicMock()

    from app.main import create_app
    app = create_app()

    async def override_get_vector_store():
        return mock_vector_store

    app.dependency_overrides[get_vector_store] = override_get_vector_store

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/2025/vectors/search",
            json={
                "query": "test query",
                "search_type": "semantic",
                "max_results": 1
            }
        )

        assert response.status_code == 200
```

The vector tests cover these behaviors:

- Search responses include results and an `embedding` list
- Different queries produce results with embeddings
- Similar queries produce embeddings with cosine similarity above `0.5`
- Embedding dimensions stay consistent across query lengths and content
- Empty queries return HTTP `422`
- Adversarial search returns `security_analysis` with `flags` and `risk_level`
- `/api/v1/2025/vectors/status` reports `status == "ready"`, `total_documents == 100`, and `content_types` counts

The mock embeddings use 384 dimensions, built from keyword branches such as `cat` and `animal`, `computer` and `technology`, and `password` and `secret`.

### Reusable mocks in `mock_utils.py`

`backend/tests/mock_utils.py` provides shared helpers:

| Helper | Returns or does |
|---|---|
| `create_mock_ollama_service()` | Mock with `call_ollama` as an `AsyncMock` returning `"Test response from LLM"` and `close` as an `AsyncMock`. |
| `create_mock_vector_store()` | Mock store with `count`, `peek`, `get`, `delete`, `query`, `clear_all`, and a nested `mock_embed` assigned to `collection._embed`. |
| `create_mock_rag_system()` | Mock RAG system with async `query`. |
| `create_mock_github_scraper()` | Mock scraper with async `scrape_repo`. |
| `create_mock_content_loader()` | Mock content loader with `load_content`. |
| `override_dependencies(app, mock_services)` | Overrides `get_ollama_service` and `get_vector_store` for `ollama` and `vector_store` entries. It also copies each mock to an existing `app.state` attribute with the same name. |

The shared `create_mock_vector_store()` adds behaviors beyond the local test copy. Its `collection.get()` supports `where={"type": "poison"}` and explicit ID lists, and its `query()` handles `query_embeddings` and raises a simulated error for queries containing `"error"`.

To reuse the helpers in a new backend test module:

```python
from app.main import create_app
from tests.mock_utils import (
    create_mock_ollama_service,
    create_mock_vector_store,
    override_dependencies,
)

mock_ollama = create_mock_ollama_service()
mock_vector_store = create_mock_vector_store()

app = create_app()
override_dependencies(app, {
    "ollama": mock_ollama,
    "vector_store": mock_vector_store,
})
```

This overrides the FastAPI dependencies and updates matching `app.state` attributes. For routes that resolve cached services directly, follow the pattern in `TestDemoEndpointErrorSurfacing`: patch `app.dependencies._ollama_service` and `app.dependencies._vulnerability_analyzer` alongside the dependency override.

## Avoiding real ollama and embedding calls

The `OllamaService` unit tests never connect to a live Ollama server, and the vector search tests replace the store through `dependency_overrides`. Use the same approach in new tests:

- For `OllamaService`, inject `FakeSession` and return `FakeResponse` objects with the required status, JSON body, or text.
- To simulate a connection failure, pass `exc` to `FakeSession`; `post()` and `get()` raise it instead of returning a response.
- To verify requests, inspect `FakeSession.calls` for method, URL, and payload.
- For API routes, override `get_ollama_service` and `get_vector_store` with mocks.
- For vector search tests, patch `vector_store.VectorStore`, `vector_store.RAGSystem`, and `github_scraper.GitHubScraper` as shown in `test_vector_api.py`.

Figure: OllamaService fake session flow

```mermaid
sequenceDiagram
  participant Test
  participant Service as OllamaService
  participant Session as FakeSession
  Test->>Service: call_ollama("hi", "sys")
  Service->>Session: post("/api/chat", payload)
  Session-->>Service: FakeResponse(200, "hello")
  Service-->>Test: "hello"
```

Figure: Vector API test override flow

```mermaid
sequenceDiagram
  participant Test
  participant App as FastAPI app
  participant Store as MockVectorStore
  Test->>App: POST /vectors/search
  App->>Store: query("...")
  Store-->>App: deterministic results
  App-->>Test: response with embeddings
```

> [!NOTE]
> `TestReadinessReportsOllama` in `test_ollama_service.py` creates the app with `create_app()` and calls `GET /health/ready` without overriding services. When adding similar tests, override the Ollama and vector dependencies unless you intend to exercise app startup or readiness behavior.

## Frontend tests

The frontend uses Vitest with Testing Library. `frontend/package.json` includes these test-related packages:

- `@testing-library/jest-dom`
- `@testing-library/react`
- `@testing-library/user-event`
- `vitest`
- `jsdom`

`frontend/src/setupTests.ts` loads jest-dom matchers:

```typescript
// Setup file for Vitest (Jest DOM matchers)
import '@testing-library/jest-dom';
```

Run frontend tests once:

```bash
npm run test:frontend
```

Run Vitest in watch mode from the frontend directory:

```bash
cd frontend
npm run test
```

The root `npm run test` script also starts Vitest in watch mode through `cd frontend && vitest`.

## Promptfoo dependency

`frontend/package.json` lists `promptfoo` as a runtime dependency:

```json
"promptfoo": "^0.114.3"
```

The scripts in the provided `frontend/package.json` don't invoke promptfoo. The `test:all` chain runs backend tests, lint, typecheck, and frontend tests only. If you want to run promptfoo evaluations, add a dedicated script that calls the installed binary, then decide whether to chain it into `test:all`.

## Related pages

- [Development & Configuration](doc:213fdc7b-e003-4b03-b643-bcomplete script and environment variable reference
- [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9) for test failure diagnosis and fixes
- [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003) for installation and prerequisites
- [Technical Reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325) for data models, types, and configuration constants referenced by the tests
- [Contributing Guide](doc:9fdf762c-05db-4f40-986c-f06953fc6fe9) for repository layout, branching, and pull request expectations