# Testing strategy and running tests

This page explains how the test suite is organized, how to run it, and how to add new tests without making real calls to Ollama or to an embedding service.

## Test layout

The project uses two test stacks:

- Backend: `pytest` with FastAPI `TestClient` and `unittest.mock`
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
| `backend/tests/test_ollama_service.py` | Covers OllamaService error surfacing, model configuration, demo endpoint 503 behavior, and readiness checks. Uses `FakeSession`, `FakeResponse`, and `make_service`. |
| `backend/tests/test_vector_api.py` | Covers vector search API responses, embeddings, adversarial search, and vector status. Uses a local `create_mock_vector_store` and `mock_embed`. |
| `backend/tests/mock_utils.py` | Provides reusable fakes for Ollama, vector store, RAG system, GitHub scraper, content loader, and dependency overrides. |
| `frontend/src/setupTests.ts` | Loads `@testing-library/jest-dom` so Vitest tests can use jest-dom matchers. |

## Running the test suite

The root `package.json` exposes these scripts:

| Command | Executes | Notes |
|---|---|---|
| `npm run test:backend` | `pytest` | Runs the backend pytest suite. |
| `npm run test:frontend` | `cd frontend && npm run test:run` | Runs frontend Vitest tests once. |
| `npm run lint` | `cd frontend && npm run lint` | Runs ESLint on `src/**/*.{ts,tsx}`. |
| `npm run typecheck` | `cd frontend && npm run type-check` | Runs `tsc --noEmit`. |
| `npm run test:all` | Backend tests, then lint, then typecheck, then frontend tests | Stops early if any previous command fails. |

Figure: `npm run test:all` execution order

```mermaid
graph LR
  A["npm run test:all"] --> B["pytest"]
  B --> C["npm run lint"]
  C --> D["npm run typecheck"]
  D --> E["npm run test:frontend"]
```

From `frontend/package.json`, the relevant frontend scripts are:

| Command | Executes |
|---|---|
| `npm run test` | `vitest` |
| `npm run test:run` | `vitest run` |
| `npm run lint` | `eslint src/**/*.{ts,tsx}` |
| `npm run type-check` | `tsc --noEmit` |

To run a single backend test file:

```bash
pytest backend/tests/test_ollama_service.py -v
```

## Writing backend tests with OllamaService fakes

The Ollama tests avoid real HTTP by injecting a `FakeSession` into `OllamaService`. The fake records calls and returns preconfigured responses or raises configured exceptions.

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
```

`make_service` wires the fake session into a real service instance:

```python
def make_service(session: FakeSession) -> OllamaService:
    service = OllamaService(host="http://fake-ollama:11434")
    service._session = session
    return service
```

Expected error behavior is tested with `pytest.raises`:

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

Use `@pytest.mark.anyio` for async Ollama tests. The fixture `anyio_backend` in `test_ollama_service.py` returns `"asyncio"`.

## Writing backend tests with vector store fakes

Vector API tests use a local `create_mock_vector_store` from `backend/tests/test_vector_api.py`. It creates a `MagicMock` store and collection, returns 100 documents from `count`, and simulates query results.

Below is part of the local fake embedding function:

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

- Embeddings are returned in search results
- Different queries return different embeddings
- Similar queries return similar embeddings
- Embeddings have consistent dimensions
- Empty queries return HTTP 422
- Adversarial search includes `security_analysis` with `flags` and `risk_level`
- Vector status reports readiness and document counts

### Reusable mocks in `mock_utils.py`

`backend/tests/mock_utils.py` provides shared helpers:

- `create_mock_ollama_service()` returns an Ollama mock with `call_ollama` as an `AsyncMock`
- `create_mock_vector_store()` returns a mock store with collection `get`, `delete`, `query`, `clear_all`, and a `_embed` function
- `create_mock_rag_system()` returns a RAG mock with `query` as an `AsyncMock`
- `create_mock_github_scraper()` returns a GitHub scraper mock
- `create_mock_content_loader()` returns a content loader mock
- `override_dependencies(app, mock_services)` overrides `get_ollama_service` and `get_vector_store` with supplied mocks

For a new backend test that needs both Ollama and vector stores, reuse these helpers instead of repeating fake logic:

```python
from unittest.mock import MagicMock, AsyncMock
from fastapi.testclient import TestClient
from app.main import create_app
from app.dependencies import get_ollama_service, get_vector_store
from tests.mock_utils import create_mock_ollama_service, create_mock_vector_store


mock_ollama = create_mock_ollama_service()
mock_vector_store = create_mock_vector_store()

app = create_app()
app.dependency_overrides[get_ollama_service] = lambda: mock_ollama
app.dependency_overrides[get_vector_store] = lambda: mock_vector_store

with TestClient(app) as client:
    response = client.post(
        "/api/v1/2025/LLM02/run_demo",
        json={"user_input": "What is my account number?"},
    )
```

## Avoiding real ollama and embedding calls

The backend tests never connect to a real Ollama instance or a real embedding provider.

For OllamaService:

- `FakeSession` replaces `aiohttp.ClientSession`
- `FakeResponse` returns a fixed status, JSON body, or text
- If `exc` is supplied to `FakeSession`, `post` or `get` raises that exception, simulating connection failure
- `FakeSession.calls` records every method, URL, and payload, so tests can assert the exact request made

Figure: OllamaService fake session flow

```mermaid
sequenceDiagram
  participant Test
  participant Service as OllamaService
  participant Session as FakeSession
  Test->>Service: call_ollama("hi","sys")
  Service->>Session: post("/api/chat", payload)
  Session-->>Service: FakeResponse("200, message.content")
  Service-->>Test: "hello"
```

For vector search, tests patch `vector_store.VectorStore`, `vector_store.RAGSystem`, and `github_scraper.GitHubScraper`. They then override `get_vector_store` with a mock returned by `create_mock_vector_store`.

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

The fake embeddings use a deterministic 384-dimensional shape. Query results are also deterministic based on keywords such as `password` or `secret`.

## Frontend tests

The frontend uses Vitest with Testing Library. `frontend/package.json` includes these test-related dependencies:

- `@testing-library/jest-dom`
- `@testing-library/react`
- `@testing-library/user-event`
- `vitest`

`frontend/src/setupTests.ts` is the setup file that imports jest-dom matchers:

```typescript
import '@testing-library/jest-dom';
```

Run frontend tests once with:

```bash
npm run test:frontend
```

Run Vitest in watch mode from the frontend directory with:

```bash
cd frontend
npm run test
```

## Promptfoo dependency

`frontend/package.json` lists `promptfoo` as a dependency:

```json
"promptfoo": "^0.114.3"
```

The provided frontend `package.json` scripts do not include a command that invokes promptfoo, so `npm run test:all` does not run promptfoo evaluation. If you add promptfoo evaluation later, promptfoo is already available as a frontend dependency.

## Related pages

- [Development & Configuration](doc:213fdc7b-e003-4b03-b643-b451164601d8) for the complete script and environment variable reference
- [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9) for test failure diagnosis and fixes
- [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003) for initial installation and prerequisites