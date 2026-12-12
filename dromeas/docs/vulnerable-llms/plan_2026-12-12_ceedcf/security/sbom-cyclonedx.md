# SBOM (CycloneDX)

> [!NOTE]
> This SBOM inventory is agent-drafted from a partial source snapshot. Review it against the full repository, including `frontend/package.json`, `requirements.txt`, lockfiles, and Dockerfiles, before relying on it for vulnerability scanning or licence review.

## Purpose

Use this inventory to support supply-chain exposure assessment, vulnerability scanning, and licence review for `vulnerable-llms`. It follows CycloneDX structure and covers the Node.js tooling, frontend, Python backend, and container services that appear in the provided evidence.

## Evidence in scope

| Source file | What it shows |
| --- | --- |
| root `package.json` | Root project metadata, MIT licence, Node.js engine requirement, `tsx` and `typescript` dev dependencies, install and build scripts |
| `README.md` | Declared technology stack: React, TypeScript, Vite, FastAPI, Pydantic, ChromaDB, ONNX, Ollama models, Debian slim base |
| `docker-compose.override.yml` | Ollama service image, app service build context, service dependencies and environment variables |

Resolved dependency versions are not available from these files alone. The frontend manifest, Python requirements file, Dockerfiles, and lockfiles are not part of this evidence set.

## Component inventory

| Component | CycloneDX type | Declared version or range | PURL | Licence | Source evidence |
| --- | --- | --- | --- | --- | --- |
| `vulnerable-llms` | application | `1.0.0` | `pkg:npm/vulnerable-llms@1.0.0` | MIT | root `package.json` |
| `tsx` | library | `^4.19.4` | `pkg:npm/tsx` | not found in scope | root `package.json` `devDependencies` |
| `typescript` | library | `^5.8.3` | `pkg:npm/typescript` | not found in scope | root `package.json` `devDependencies` |
| Node.js runtime | framework | `>=22.0.0` | `pkg:generic/node` | not found in scope | root `package.json` `engines` |
| React | library | not found in scope | `pkg:npm/react` | not found in scope | `README.md` technical stack |
| Vite | library | not found in scope | `pkg:npm/vite` | not found in scope | `README.md` technical stack |
| FastAPI | framework | not found in scope | `pkg:pypi/fastapi` | not found in scope | `README.md` technical stack |
| Pydantic | library | not found in scope | `pkg:pypi/pydantic` | not found in scope | `README.md` technical stack |
| ChromaDB | library | not found in scope | `pkg:pypi/chromadb` | not found in scope | `README.md` technical stack |
| ONNX runtime | library | not found in scope | `pkg:pypi/onnxruntime` | not found in scope | `README.md` technical stack |
| `sentence-transformers/all-MiniLM-L6-v2` | machine-learning-model | not found in scope | `pkg:generic/sentence-transformers/all-MiniLM-L6-v2` | not found in scope | `README.md` technical stack |
| `llama3.2:1b` | machine-learning-model | not found in scope | `pkg:generic/llama3.2:1b` | not found in scope | `README.md` Ollama models |
| `qwen3:0.6b` | machine-learning-model | not found in scope | `pkg:generic/qwen3:0.6b` | not found in scope | `README.md` Ollama models |
| `ollama/ollama` | container | not found in scope | `pkg:docker/ollama/ollama` | not found in scope | `docker-compose.override.yml` `ollama` service image |
| Application container build | container | not found in scope | not found in scope | not found in scope | `docker-compose.override.yml` `app` build context `Dockerfile.dev` |
| Debian slim base image | operating-system | not found in scope | not found in scope | not found in scope | `README.md` technical stack "Debian slim base" |

## Dependency graph

The following diagram shows the dependency relationships that the provided evidence supports. Only the root package and the Ollama container are directly evidenced by manifests; frontend and backend dependencies are derived from the README technical stack and remain unresolved in version terms.

Figure: Dependency relationships shown by the provided evidence

```mermaid
graph TD
    ROOT["vulnerable-llms 1.0.0 (MIT)"] --> TSX["tsx ^4.19.4"]
    ROOT --> TSC["typescript ^5.8.3"]
    ROOT --> NODE["node >=22.0.0"]

    FRONTEND["Frontend application (npm)"] --> REACT["React"]
    FRONTEND --> VITE["Vite"]
    FRONTEND --> TSFRONT["TypeScript"]

    BACKEND["Backend application (pip)"] --> FASTAPI["FastAPI"]
    BACKEND --> PYDANTIC["Pydantic"]
    BACKEND --> CHROMA["ChromaDB"]
    BACKEND --> ONNX["ONNX runtime"]
    BACKEND --> MODEL["all-MiniLM-L6-v2 model"]

    DOCKER["Docker Compose stack"] --> OLLAMA["ollama/ollama image"]
    DOCKER --> APP["app build ("Dockerfile.dev")"]
    DOCKER --> DEBIAN["Debian slim base image"]

    OLLAMA --> LLAMA["llama3.2:1b"]
    OLLAMA --> QWEN["qwen3:0.6b"]
```

The root `package.json` does not depend directly on frontend or backend packages. The frontend and backend dependency groups shown here are inferred from the README's declared stack; their exact versions and lockfile-derived transitive dependencies are not present in the provided evidence.

## Producing this SBOM

The inventory above is built from the highest-level manifests and the project README. Production of a complete CycloneDX SBOM for `vulnerable-llms` requires the following source documents:

- `/package.json`, root application metadata and dev dependencies
- `frontend/package.json` and `frontend/package-lock.json`, frontend component versions
- `requirements.txt` or `pyproject.toml` and Python lockfiles, backend component versions
- `Dockerfile`, `Dockerfile.dev`, and `docker-compose*.yml`, container image and base OS components
- Model card or model registry entries for `sentence-transformers/all-MiniLM-L6-v2`, `llama3.2:1b`, and `qwen3:0.6b`

The provided evidence includes the root manifest and the development Compose override. It does not include the frontend manifest, Python requirements, Dockerfiles, or lockfiles, so this inventory is a partial composition, not a resolved SBOM.

## Regenerating the SBOM

The repository's root `package.json` defines these dependency materialization scripts:

```json
"install:backend": "pip install --upgrade pip && pip install -r requirements.txt",
"install:frontend": "cd frontend && npm install"
```

To regenerate a complete SBOM, first resolve the dependency graph from the original manifests and lockfiles:

1. Run `npm ci` from the repository root to install the root dev dependencies.
2. Run `npm run install:frontend` to resolve and install the frontend packages; this generates or updates `frontend/package-lock.json`.
3. Run `npm run install:backend` to resolve and install the Python backend packages; this consumes `requirements.txt` and should be followed by export to a lockfile such as `pip freeze --format=json` or `pip-tools` output.
4. Rebuild the Docker images with `docker-compose build` so the final container layers reflect the resolved software.
5. Run a CycloneDX generator over each resolved manifest and lockfile. The most common paths are `@cyclonedx/cyclonedx-npm` for the frontend, `cyclonedx-py` for the backend, and image layer scanning for the OCI container SBOM.

The provided files do not reference a dedicated SBOM generation script or CI workflow, so every regeneration step above is derived from the installation scripts and standard CycloneDX tooling. Review the repository for any existing generation pipeline before relying on manual regeneration.

## Unknown version pins

Because only the root manifest and README were analyzed, the following versions are unresolved and must be treated as **not found in scope** rather than absent:

- Frontend packages: React, Vite, and frontend TypeScript, declared in README but no version ranges appear in the provided evidence.
- Backend packages: FastAPI, Pydantic, ChromaDB, and ONNX runtime, declared in README but no version pins or requirements file content appear.
- ML models: `sentence-transformers/all-MiniLM-L6-v2`, `llama3.2:1b`, and `qwen3:0.6b`, names are declared, model digests or registry identifiers are not.
- Container components: `ollama/ollama` has no image tag in `docker-compose.override.yml`, so its resolved version is unknown. The application build references `Dockerfile.dev`, which is not in the provided evidence, and the Debian slim base image tag is not present.
- Licences: only the root package declares a licence (`MIT`). All other component licences are not found in scope until the corresponding manifests and lockfiles are examined.

Do not use the `not found in scope` values as version pins or licence conclusions. When you have access to `frontend/package.json`, `requirements.txt`, `Dockerfile`, `Dockerfile.dev`, and any lockfiles, replace each unresolved version, purl, and licence value with the resolved data, then re-run vulnerability scanning.

## Using this SBOM for vulnerability scanning and licence review

For vulnerability scanning, feed the CycloneDX document into a scanner that consumes CycloneDX components and PURLs. Start with the root package and the frontend/backend manifests once resolved; then verify the container image SBOM separately because the Compose override names an untagged Ollama image and a Dockerfile build context that may change between builds.

For licence review, treat `MIT` as the only confirmed licence in the current evidence. The frontend, backend, and model components may carry licences that affect redistribution obligations, especially the ML models and the base operating system image. Obtain the resolved licences before approving distribution or embedding this application in a larger product.

## Related pages

- [AI Bill of Materials (AI-BOM)](doc:e6fd1313-d78f-45c9-9ab5-420cf69f538b)
- [Security Policies](doc:c79e719d-ec66-4faa-8b70-faad6e71bf4b)
- [SOC 2 Readiness](doc:f9cc9d61-b807-4a55-958a-805ed26b565d)
- [Readiness Summary](doc:09b1e2e8-32c6-4513-aed5-d417f4fd5841)