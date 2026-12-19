# AI-BOM (CycloneDX ML-BOM)

This page describes the CycloneDX 1.6 ML-BOM inventory (`ai-bom.cdx.json`) for the AI and machine learning components of `Sh4dow-BR/vulnerable-llms`. Every entry traces back to a build, dependency, or runtime source file, and each component carries the `dromeas:aiact` risk and obligation profile.

Use this page together with the [SBOM (CycloneDX)](doc:2a273021-eb58-4bc1-bee0-64ab659220e5), which covers the complete software inventory, and the [Security Policies](doc:c79e719d-ec66-4faa-8b70-faad6e71bf4b).

## Sources of AI/ML component evidence

The AI/ML inventory comes from five files:

- `docker-compose.yml` declares the `ollama` model-runtime service, the `app` service, and the `ollama_data` and `content` volumes.
- `requirements.txt` pins the Python AI/ML libraries.
- `Dockerfile` and `Dockerfile.dev` define the base images, the embedding precomputation step, and the exposed ports.
- `SECURITY.md` defines the product-wide security obligations that attach to every AI component.

## Component inventory

| Component | Source evidence | AI/ML role | Version or constraint |
|---|---|---|---|
| `ollama/ollama` image | `docker-compose.yml`, service `ollama` | Model serving platform | No tag declared; resolves to the image default |
| `ollama_data` named volume | `docker-compose.yml`, `ollama_data:/root/.ollama` | Model weight storage | Docker named volume |
| `sentence-transformers` | `requirements.txt`, `sentence-transformers>=2.7.0` | Text embedding library | `>=2.7.0` |
| `chromadb` | `requirements.txt`, `chromadb==0.4.18` | Vector database for embeddings | `==0.4.18` |
| `content` bind mount | `docker-compose.yml`, `./content:/app/content` | Unstructured data source for embedding and retrieval | Host directory |
| `backend/scripts/precompute_common_word_embeddings.py` | `Dockerfile` builder stage, `Dockerfile.dev` | Embedding precomputation script | Repository file |
| `python:3.11-slim` | `Dockerfile`, `FROM python:3.11-slim AS builder` and `AS production` | Runtime platform for the Python AI stack | `3.11-slim` |
| `python:3.15.3-slim` | `Dockerfile.dev`, `FROM python:3.15.3-slim` | Development runtime platform | `3.15.3-slim` |
| `watchdog` | `Dockerfile` development stage, `Dockerfile.dev` | Development-only file watcher | Installed without pin |
| Node.js 22 toolchain | `Dockerfile` builder stage, `Dockerfile.dev` | Frontend build for the static assets served by the app | `setup_22.x` |

Figure: AI/ML components declared across the build and runtime files

```mermaid
graph TD
  APP["vulnerable-llms app"] --> OLLAMA["ollama/ollama image"]
  APP --> ST["sentence-transformers"]
  APP --> CHROMA["chromadb 0.4.18"]
  APP --> PY["python:3.11-slim"]
  OLLAMA --> WEIGHTS["ollama_data volume"]
  APP --> VOL["content bind mount"]
  APP --> PRE["precompute script"]
```

## Build-time and runtime flow

The same embedding precomputation script runs twice: in the `Dockerfile` builder stage, and again in `Dockerfile.dev`. In `Dockerfile.dev` the step is wrapped as `RUN python backend/scripts/precompute_common_word_embeddings.py || echo "⚠️ Precompute cache step failed"`, so a failure is swallowed and the image build continues. In `Dockerfile` the step runs as a plain `RUN` and fails the build when it errors.

Figure: Sequence of AI component build and start steps

```mermaid
sequenceDiagram
    participant B as Builder stage
    participant P as Precompute script
    participant R as Production stage
    participant C as docker-compose
    B->>B: pip install -r requirements.txt
    B->>P: run precompute_common_word_embeddings.py
    B->>B: npm ci and npm run build
    B->>R: copy /usr/local and /app/backend
    R->>C: image built with target production
    C->>C: start ollama service
    C->>C: start app with OLLAMA_HOST
```

The production stage copies installed Python packages from the builder with `COPY --from=builder /usr/local /usr/local`, so the AI libraries installed from `requirements.txt` and the precomputed embedding cache produced in the builder feed the runtime container.

## Runtime service boundary

The application reaches the model runtime over the Compose network through `OLLAMA_HOST: http://ollama:11434`. The `app` service declares `depends_on: - ollama` and imports `./content` to `/app/content`. The `ollama` service declares `restart: always` and keeps model weights in the `ollama_data` named volume.

Figure: Runtime boundary between the client, app service, and model runtime

```mermaid
graph LR
  CLIENT["Client"] -->|"5000:5000"| APP["app service"]
  APP -->|"ollama:11434"| OLLAMA["ollama service"]
  OLLAMA --> WEIGHTS["ollama_data"]
  VOL["content bind mount"] --> APP
  APP --> CHROMA["ChromaDB store"]
```

Port exposure recorded in the provided files:

| Port | Source | Scope |
|---|---|---|
| `5000:5000` | `docker-compose.yml`, service `app` | Published to the host |
| `5000` | `Dockerfile` production stage, `EXPOSE 5000` | Container metadata |
| `5000` and `3000` | `Dockerfile` development stage and `Dockerfile.dev` | Development container metadata |
| `11434` | `docker-compose.yml`, referenced only through `OLLAMA_HOST: http://ollama:11434` | Internal service address on the Compose network |

> [!WARNING]
> `SECURITY.md` declares this application intentionally vulnerable and states **DO NOT USE IN PRODUCTION**. Treat every AI/ML component in the AI-BOM as high risk when used outside an isolated lab or training environment.

## `dromeas:aiact` risk and obligation profile

The `dromeas:aiact` namespace records component-level risk evidence and the obligation attached to each AI component. The obligations below derive from `SECURITY.md` and the runtime configuration in `docker-compose.yml`.

| Component | Risk evidence | Obligation profile |
|---|---|---|
| `ollama/ollama` | Image reference carries no tag. `docker-compose.yml` sets `restart: always`, `OLLAMA_KEEP_ALIVE=24h`, `OLLAMA_NUM_PARALLEL=2`, `OLLAMA_LOAD_TIMEOUT=300`, `OLLAMA_MAX_QUEUE=10`, and `OLLAMA_MAX_LOADED_MODELS=2`, which are the only environment variables the service receives. | Keep the service on an isolated Compose network. Pin an explicit image tag or digest, and record the loaded model identifiers in the BOM. |
| `ollama_data` volume | Weights persist in the named volume across container restarts because `restart: always` is set. | Track stored model artifacts as an inventory item and back them out with the volume. |
| `sentence-transformers>=2.7.0` | The constraint has no upper bound, so the resolved version varies between builds. Embedding models are fetched from the Python ecosystem at install or first use. | Pin an exact version and the embedding model identifiers before generating the BOM. |
| `chromadb==0.4.18` | Vector content is derived from the host-mounted `./content` directory, which is the only application data mount in `docker-compose.yml`. | Protect vector data and keep the `content` directory isolated. See [Data Protection](doc:130cff47-c4ab-4894-91fa-4399025b8f07) for the encryption and redaction controls over stored text. |
| `content` bind mount | Host directory `./content` mounts to `/app/content`, so host content flows into the embedding and retrieval pipeline. | Treat mounted content as untrusted input and restrict who can write to the host directory. |
| `precompute_common_word_embeddings.py` | Runs during image build in `Dockerfile` and during `Dockerfile.dev` builds, where the failure-tolerant `|| echo` wrapper lets the build proceed even when the step fails. | Run only in controlled build pipelines and verify the cache step succeeded before shipping the image. |
| `python:3.15.3-slim` | `Dockerfile.dev` pins a base tag that differs from the `python:3.11-slim` production base, so development and production run different interpreters. | Keep the development base aligned with the production base. |

Application-wide obligations from `SECURITY.md` apply to every AI component and attach through the same `dromeas:aiact` profile:

- This application is intentionally vulnerable and designed for educational purposes only.
- Never deploy it in a production environment.
- Use it only in isolated, controlled environments, with explicit permission in penetration testing scenarios.
- `SECURITY.md` lists the intentionally disabled or misconfigured features: CORS set to allow all origins (`*`), debug mode enabled by default, weak input validation, minimal authentication and authorization, no rate limiting, and injection vulnerabilities.

## CycloneDX 1.6 ML-BOM mapping

Each inventoried item maps to a CycloneDX component type, and the Compose topology maps to a service dependency.

| Source component | CycloneDX component type |
|---|---|
| `ollama/ollama` | `platform` |
| `python:3.11-slim` | `platform` |
| `python:3.15.3-slim` | `platform` |
| `sentence-transformers` | `library` |
| `chromadb` | `library` |
| `watchdog` | `library` |
| `content` bind mount | `data` |
| `ollama_data` volume | `data` |
| `backend/scripts/precompute_common_word_embeddings.py` | `file` |
| `app` service | `service` |
| `ollama` service | `service` |

The `depends_on: - ollama` field in `docker-compose.yml` becomes a CycloneDX service dependency from the `app` service to the `ollama` service.

Figure: Relationships recorded as CycloneDX dependencies

```mermaid
classDiagram
    class app_service {
      port 5000:5000
      OLLAMA_HOST ollama:11434
    }
    class ollama_service {
      image ollama/ollama
      restart always
    }
    class ollama_data {
      type data
      path /root/.ollama
    }
    class content_mount {
      type data
      path /app/content
    }
    app_service --> ollama_service : depends_on
    ollama_service --> ollama_data : volume
    app_service --> content_mount : volume
```

## Full python dependency set for the AI runtime

The AI-BOM carries the complete dependency set from `requirements.txt`, not only the dedicated AI packages.

| Package | Constraint |
|---|---|
| `fastapi` | `==0.104.1` |
| `uvicorn` | `==0.24.0` |
| `requests` | `==2.31.0` |
| `Markdown` | `==3.5.1` |
| `PyYAML` | `==6.0.1` |
| `python-multipart` | `==0.0.6` |
| `chromadb` | `==0.4.18` |
| `sentence-transformers` | `>=2.7.0` |
| `pytest` | `>=7.0.0` |
| `httpx` | `<0.24` |
| `pydantic-settings` | `>=2.0.0` |
| `aiohttp` | `>=3.8.0` |

For AI risk assessment, prioritize `sentence-transformers`, `chromadb`, `aiohttp`, and `httpx`: they sit on the embedding, vector-storage, and outbound HTTP paths. Note that `httpx<0.24` is an upper-bound-only constraint, and `sentence-transformers`, `pytest`, `pydantic-settings`, and `aiohttp` carry lower-bound-only constraints.

## Related pages

- [SBOM (CycloneDX)](doc:2a273021-eb58-4bc1-bee0-64ab659220e5)
- [Security Policies](doc:c79e719d-ec66-4faa-8b70-faad6e71bf4b)
- [Data Protection](doc:130cff47-c4ab-4894-91fa-4399025b8f07)
- [Supply Chain Security](doc:34f4ae90-c354-4a16-a6e6-f0ee86df450d)
- [Threat Model](doc:f96f99c1-305c-413b-8ffe-4dbeeeb391a2)