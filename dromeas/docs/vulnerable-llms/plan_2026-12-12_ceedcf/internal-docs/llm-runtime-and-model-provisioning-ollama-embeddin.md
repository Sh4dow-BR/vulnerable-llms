# LLM runtime and model provisioning

This page explains how the local LLM stack runs: the Ollama container configuration, how the backend discovers, pulls, and calls models, and how the embedding cache is precomputed so the app can run offline. Use it when you're setting up the stack for the first time or diagnosing model-loading failures.

## Service topology

Two Compose files define the runtime. `docker-compose.yml` is the production base: it starts an `ollama` service and an `app` service built from the `production` target of `Dockerfile`, binding port `5000`. `docker-compose.override.yml` is the development overlay, which swaps the app to the `Dockerfile.dev` target, adds port `3000` for the Vite dev server, and mounts `./backend` and `./frontend` for hot reload.

```mermaid
graph TD
    Browser["Browser"]
    App["app service<br/>5000 / 3000"]
    Ollama["ollama service<br/>11434"]
    Vol["ollama_data volume<br/>/root/.ollama"]
    Cache["wordlists/<br/>common_words_embs.npy"]
    Browser --> App
    App -->|"OLLAMA_HOST"| Ollama
    Ollama --> Vol
    App --> Cache
```

Figure: Runtime services and their dependencies

| Concern | Production (`docker-compose.yml`) | Development (`docker-compose.override.yml`) |
|---|---|---|
| `ollama` image | `ollama/ollama` | `ollama/ollama` |
| Ollama port | not published | `11434:11434` |
| Ollama volume | `ollama_data:/root/.ollama` | `ollama_data:/root/.ollama` |
| `OLLAMA_HOST` | `http://ollama:11434` | `${OLLAMA_HOST:-http://ollama:11434}` |
| App ports | `5000:5000` | `5000:5000`, `3000:3000` |
| App restart policy | default | `unless-stopped` |

The development overlay publishes port `11434`, so you can select the Ollama API directly from your host (`curl http://localhost:11434/api/tags`) or run `ollama` CLI commands against it. In production the Ollama port stays internal to the Compose network and the app reaches it by service name.

## Ollama environment settings

The `ollama` service in `docker-compose.yml` sets five tuning variables:

| Variable | Value | Effect |
|---|---|---|
| `OLLAMA_KEEP_ALIVE` | `24h` | Keeps a loaded model resident in memory between requests instead of unloading after the default idle window. The dev overlay sets the same value. |
| `OLLAMA_NUM_PARALLEL` | `2` | Caps concurrent requests per model; the comment in the file says this limits parallelism "for better performance". |
| `OLLAMA_LOAD_TIMEOUT` | `300` | Allows 5 minutes for a cold model load before Ollama aborts it. |
| `OLLAMA_MAX_QUEUE` | `10` | Smaller queue, which the file describes as preventing overload. |
| `OLLAMA_MAX_LOADED_MODELS` | `2` | Limits how many models can be resident at once. |

> [!IMPORTANT]
> `ollama_data` is a named Docker volume holding `/root/.ollama`, where pulled model weights live. Deleting the volume forces a fresh download of every model on next start.

Because up to two models can be resident and a cold load can take up to five minutes, give the Ollama container at least 8 GB of RAM. With `OLLAMA_KEEP_ALIVE=24h` and `OLLAMA_MAX_LOADED_MODELS=2`, the models stay in memory for the life of the session, so less memory leads to eviction churn and repeated load timeouts.

## Backend model lifecycle

`backend/app/services/ollama.py` implements `OllamaService`. A single instance is created lazily by `get_ollama_service` in `backend/app/dependencies.py` and reused for the lifetime of the process:

```python
async def get_ollama_service() -> OllamaService:
    global _ollama_service

    if _ollama_service is None:
        _ollama_service = OllamaService(settings.ollama_host)

    return _ollama_service
```

The service reads `settings.ollama_host` (which comes from `OLLAMA_HOST`) and `settings.request_timeout` in the constructor.

### Session handling

`OllamaService` keeps one shared `aiohttp.ClientSession` for normal calls, and can create a temporary one for parallel work:

- `_get_session()` returns the shared session, creating it if it's `None` or already `closed`. The stored session uses `aiohttp.ClientTimeout(total=settings.request_timeout)`.
- `_create_new_session()` returns a fresh `ClientSession` with the same timeout. `call_ollama(..., use_new_session=True)` builds one, uses it, then closes it in the `finally` block.
- `close()` closes the shared session if it's open. `cleanup_services()` in `dependencies.py` awaits `_ollama_service.close()` on application shutdown and then sets `_ollama_service = None`.

```mermaid
sequenceDiagram
    participant Caller as Router or demo
    participant Service as OllamaService
    participant Ollama as ollama:11434
    Caller->>Service: call_ollama("prompt, model")
    Service->>Service: _get_session()
    Service->>Ollama: POST /api/chat
    alt status 200
        Ollama-->>Service: message.content
        Service-->>Caller: response text
    else status 404
        Service-->>Caller: OllamaError with ollama pull hint
    else timeout or connection error
        Service-->>Caller: OllamaError
    end
```

Figure: Chat request path through OllamaService

### Discovery and provisioning methods

| Method | HTTP call | Purpose |
|---|---|---|
| `list_models()` | `GET {host}/api/tags` | Returns the installed-model listing, or `{"error": ...}` on non-200 status or exception. |
| `test_connection()` | delegates to `list_models()` | Returns `True` when the result has no `error` key. No inference is performed. |
| `get_model_info(model)` | `POST {host}/api/show` | Returns model metadata, or an `error` dict. |
| `pull_model(model)` | `POST {host}/api/pull` with `{"model": model, "stream": false}` | Asks Ollama to download the model. Returns `True` on status 200 and `False` otherwise. Never raises, because it runs in the background at startup. |
| `call_ollama(...)` | `POST {host}/api/chat` | Returns the assistant message content. |
| `call_ollama_full_response(...)` | `POST {host}/api/chat` | Returns the full response body, including `message.tool_calls`. |

`pull_model` uses a dedicated `_PULL_TIMEOUT = aiohttp.ClientTimeout(total=None)` so a multi-minute first download isn't cut off by `settings.request_timeout`.

### Chat payload defaults

`call_ollama` defaults to `settings.ollama_model`, sends a system message and a user message with `stream: False`, and sets these options:

```python
"options": {
    "num_ctx": 4096,
    "temperature": 0.7,
    "top_k": 40,
    "top_p": 0.9
}
```

If you pass `tools`, the payload gains a `tools` key. `call_ollama_full_response` defaults to `settings.ollama_tool_model` and omits the `options` block.

### Error handling

`OllamaError` is raised by the shared `_chat` helper for every failure mode. The 404 branch appends the hint produced by `_pull_hint(model)`:

```python
def _pull_hint(model: str) -> str:
    return f"Run: ollama pull {model} (or set OLLAMA_MODEL / OLLAMA_TOOL_MODEL to an installed model)"
```

Other branches produce a timeout message naming `settings.request_timeout` and the model, a `Cannot connect to Ollama at {host}` message for `aiohttp.ClientConnectionError`, and a generic `Error calling Ollama: ...` message.

## Models the demos expect

Model names come from two settings, `settings.ollama_model` and `settings.ollama_tool_model`, exposed as the `OLLAMA_MODEL` and `OLLAMA_TOOL_MODEL` environment variables named in the pull hint. The service itself doesn't hardcode a model list; whichever names those settings hold must exist in the Ollama volume.

To provision them:

1. Start the stack with `docker compose up -d` (dev) or `docker compose -f docker-compose.yml up -d` (production).
2. Confirm Ollama is reachable: `curl http://localhost:11434/api/tags` from a dev host, or check the app logs for the results of `test_connection`.
3. Pull each configured model, for example `docker compose exec ollama ollama pull <model>`, or let the backend's background `pull_model` call do it.
4. Confirm the pull by calling `GET /api/tags` again and checking that the model appears.

The ONNX embedding model used for the word-embedding cache isn't fetched by the backend at runtime, it's baked into the image at build time, covered in the next section.

## Offline embedding cache

`backend/scripts/precompute_common_word_embeddings.py` builds a NumPy cache of word embeddings so the vector/embedding path doesn't need to download a `sentence-transformers` model when the app runs.

The script computes these paths relative to `backend/`:

- Input wordlist: `wordlists/common_words.txt`
- Cache output: `wordlists/common_words_embs.npy`

Its behavior:

1. It checks whether `common_words_embs.npy` already exists. If it does, it prints `Embeddings loaded from cache at ...` and exits without recomputing.
2. Otherwise it reads the wordlist, stripping blank lines: `words = [line.strip() for line in f if line.strip()]`.
3. It loads `SentenceTransformer('all-MiniLM-L6-v2')`, encodes the words, and saves the resulting array with `np.save(emb_cache_path, arr)`.
4. NumPy and its compatibility shim come from `vector_store`, imported after inserting the parent directory onto `sys.path`.

Because the cache check is existence-based, delete `wordlists/common_words_embs.npy` after editing `common_words.txt` to force a rebuild.

The Docker build runs this script so the `.npy` file ships in the image. Combined with `ollama_data` holding the pulled model weights, the app can then serve requests without outbound network access at runtime, the sentence-transformer weights are only needed at build time.

```mermaid
graph LR
    Build["docker build"] --> Script["precompute_common_word_embeddings.py"]
    Script --> Words["common_words.txt"]
    Script --> Model["all-MiniLM-L6-v2"]
    Script --> Npy["common_words_embs.npy"]
    Npy --> Image["app image"]
    Pull["ollama pull"] --> Volume["ollama_data"]
    Image --> Runtime["Offline runtime"]
    Volume --> Runtime
```

Figure: Build-time cache and runtime offline assets

## Troubleshooting checklist

Use this checklist for model-load timeouts and missing-model errors.

1. **Check reachability first.** Call `GET {OLLAMA_HOST}/api/tags`. In development, run `curl http://localhost:11434/api/tags`; in production, run the call inside the Compose network. A connection error surfaces as `Cannot connect to Ollama at <host>` in the logs.
2. **Verify the model name.** A 404 from `/api/chat` means the model isn't installed. Pull it with `ollama pull <model>`, or set `OLLAMA_MODEL` / `OLLAMA_TOOL_MODEL` to a model that's already present in `/api/tags`.
3. **Check whether the pull succeeded.** `pull_model` returns `False` and logs the status and body on failure; it never raises. If the model is absent after startup, look for `Failed to pull model <name>` in the logs.
4. **Raise memory before raising timeouts.** A load timeout usually means the container couldn't hold the weights. Confirm the Ollama container has at least 8 GB and check the current residency limit, `OLLAMA_MAX_LOADED_MODELS=2`.
5. **Use the load-timeout lever.** `OLLAMA_LOAD_TIMEOUT=300` gives 5 minutes for a cold load. Increase it if you're loading a large model on slow storage.
6. **Compare against the request timeout.** A cold model load longer than `settings.request_timeout` will fail the chat call with `Ollama API timeout after <n> seconds (model '<name>')` even if Ollama would eventually have loaded it. Warm the model with your first request or raise the timeout, and remember `OLLAMA_KEEP_ALIVE=24h` then keeps it resident.
7. **Watch the concurrency limits.** With `OLLAMA_NUM_PARALLEL=2` and `OLLAMA_MAX_QUEUE=10`, bursts of concurrent demo calls queue or get rejected. Stagger parallel demo runs if you see queue pressure.
8. **Rebuild or re-pull after volume changes.** If `ollama_data` was recreated, every model must be pulled again.
9. **Check the embedding cache if RAG/vector operations fail.** Confirm `backend/wordlists/common_words_embs.npy` exists in the running image; if you changed the wordlist, delete the cache file and rerun `precompute_common_word_embeddings.py` (or rebuild the image).

## Related

- [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641), the full `OllamaService` lifecycle and other backend services
- [Scripts, Configuration and Environment Variables](doc:213fdc7b-e003-4b03-b643-b451164601d8), how `OLLAMA_HOST`, `OLLAMA_MODEL`, and other variables reach the backend
- [Prerequisites, Installation and First Run](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003), initial stack setup
- [Attack and RAG Data Flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4), how demo and RAG requests reach `call_ollama`
- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec), where these services sit in the overall tiers