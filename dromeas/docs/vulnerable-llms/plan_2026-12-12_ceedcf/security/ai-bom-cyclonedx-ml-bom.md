# AI-BOM (CycloneDX ML-BOM)

This page describes the CycloneDX 1.6 ML-BOM inventory for the AI and machine learning components of `Sh4dow-BR/vulnerable-llms`. Each component is traceable to the build, dependency, and runtime sources. The BOM records the `dromeas:aiact` risk and obligation profile for AI-relevant components.

Use this page with the [SBOM (CycloneDX)](doc:2a273021-eb58-4bc1-bee0-64ab659220e5) that covers the complete software inventory, and the [Security Policies](doc:c79e719d-ec66-4faa-8b70-faad6e71bf4b).

## AI and machine learning component sources

The AI/ML components are declared in these source files:

- `docker-compose.yml` defines the `ollama` model-runtime service and the `content` data volume.
- `requirements.txt` fixes the Python AI/ML libraries.
- `Dockerfile` and `Dockerfile.dev` run the embedding precomputation script and base runtime image.
- `SECURITY.md` defines the security obligations that apply to all AI/ML components.

### Component inventory

| Component | Source evidence | AI/ML role | Version or constraint |
|---|---|---|---|
| `ollama/ollama` Docker image | `docker-compose.yml`, service `ollama` | Model serving platform | No tag pinned; defaults to `latest` |
| `sentence-transformers` | `requirements.txt` line `sentence-transformers>=2.7.0` | Text embedding library | `>=2.7.0` |
| `chromadb` | `requirements.txt` line `chromadb==0.4.18` | Vector database for embeddings | `==0.4.18` |
| `content` bind mount | `docker-compose.yml`, volume `./content:/app/content` | Unstructured data source for embedding and retrieval | Host directory |
| `backend/scripts/precompute_common_word_embeddings.py` | `Dockerfile` build stage: `RUN python backend/scripts/precompute_common_word_embeddings.py` | Embedding precomputation script | Repository file |
| `python:3.11-slim` base image | `Dockerfile`, `FROM python:3.11-slim AS builder` | Runtime platform for Python AI libraries | `3.11-slim` |

Figure: AI/ML component inventory from source files

```mermaid
graph TD
  APP["vulnerable-llms application"] --> OLLAMA["ollama/ollama image"]
  APP --> ST["sentence-transformers>=2.7.0"]
  APP --> CHROMA["chromadb==0.4.18"]
  APP --> PRE["precompute_common_word_embeddings.py"]
  APP --> VOL["content volume"]
```

## Runtime service boundary

The AI runtime service and application service are connected over the internal Docker network. The application resolves Ollama through `OLLAMA_HOST: http://ollama:11434` from `docker-compose.yml`.

Figure: AI runtime service and exposed ports

```mermaid
graph TD
  CLIENT["Client"] -->|port 5000| APP["FastAPI application"]
  APP -->|internal ollama:11434| OLLAMA["Ollama runtime"]
  OLLAMA -->|host port 11434| HOST["Host network"]
  APP --> ST["sentence-transformers"]
  ST --> CHROMA["ChromaDB"]
  VOL["content volume"] --> APP
```

The compose file exposes both service ports to the host:

| Port | Service | Exposure |
|---|---|---|
| `5000:5000` | Application container | Host reachable |
| `11434:11434` | Ollama container | Host reachable |

> [!WARNING]
> The `SECURITY.md` file declares this application intentionally vulnerable and not for production. Treat every AI/ML component in the AI-BOM as high risk when used outside an isolated lab or training environment.

## `dromeas:aiact` risk and obligation profile

The `dromeas:aiact` namespace records component-level risk and obligation metadata. The obligations in the table derive from the source evidence, especially `SECURITY.md` and the runtime configuration in `docker-compose.yml`.

| Component | Risk evidence | Obligation profile |
|---|---|---|
| `ollama/ollama` | Compose file exposes port `11434` directly to the host. The service uses `restart: always`, keeps models alive for `24h`, and allows model loading without authentication settings. | Isolated environment only; do not expose the model endpoint to untrusted networks. |
| `sentence-transformers>=2.7.0` | Version range is open ended, so future installed versions are not bounded. Embedding models may be fetched from the Python ecosystem at install or run time. | Pin the exact version and model identifiers in the generated BOM. |
| `chromadb==0.4.18` | Vector data is derived from the host-mounted `content` volume. The compose file does not configure encryption or persistence boundaries for vector data. | Protect vector data and keep the `content` volume isolated. |
| `content` bind mount | Host directory `/app/content` is mounted into the application container and can influence embeddings and the AI data pipeline. | Treat content as untrusted input. |
| `backend/scripts/precompute_common_word_embeddings.py` | The script runs at container build time in both `Dockerfile` stages. | Run only in controlled build pipelines. |

The application-wide obligation from `SECURITY.md` is explicit:

- Do not use in production.
- Use only in isolated, controlled environments.
- The application contains intentional OWASP Top 10 for LLM vulnerabilities.

These obligations should be attached to every AI component in the CycloneDX ML-BOM through the `dromeas:aiact` profile.

## CycloneDX 1.6 ML-BOM type mapping

Each source component maps to a CycloneDX component type for machine-readable generation.

| Source component | CycloneDX component type |
|---|---|
| `ollama/ollama` | `platform` |
| `python:3.11-slim` | `platform` |
| `sentence-transformers` | `library` |
| `chromadb` | `library` |
| `content` bind mount | `data` |
| `backend/scripts/precompute_common_word_embeddings.py` | `file` |

The generated BOM should also capture the relationship between the `ollama` service and the application service as a CycloneDX service dependency, based on the `depends_on: - ollama` field in `docker-compose.yml`.

## Full python dependency set for AI runtime

The AI-BOM should include the complete Python dependency set from `requirements.txt`, not only the dedicated AI packages.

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

For AI risk assessment, pay particular attention to `sentence-transformers`, `chromadb`, and `aiohttp`, because they participate directly in the embedding, vector-storage, and async model-serving paths.

## Related pages

- [SBOM (CycloneDX)](doc:2a273021-eb58-4bc1-bee0-64ab659220e5)
- [Security Policies](doc:c79e719d-ec66-4faa-8b70-faad6e71bf4b)