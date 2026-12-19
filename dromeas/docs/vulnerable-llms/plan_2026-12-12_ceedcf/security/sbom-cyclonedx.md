# SBOM (CycloneDX)

> [!NOTE]
> This SBOM inventory is agent-drafted from a partial source snapshot: the root `package.json`, `README.md`, and `docker-compose.override.yml`. It requires human review. Before you rely on it for vulnerability scanning or licence review, verify it against the full repository, including `frontend/package.json`, `requirements.txt`, lockfiles, and the Dockerfiles.

## Purpose

Use this inventory to support supply-chain exposure assessment, vulnerability scanning, and licence review for `vulnerable-llms`. It uses CycloneDX concepts: component type, version, package URL (purl), licence, and dependency relationships. It covers the Node.js tooling, frontend, Python backend, ML models, and container services that the analyzed manifests and README describe.

The component list is built from manifests and the README only. Lockfile-resolved versions and transitive dependencies aren't part of this inventory, so every unresolved pin is marked **not found in scope**.

## Source evidence

| Source file | What it shows |
| --- | --- |
| root `package.json` | Project metadata, `MIT` licence, Node.js engine requirement, `tsx` and `typescript` dev dependencies, install, build, and test scripts |
| `README.md` | Declared technology stack: React, TypeScript, Vite, FastAPI, Pydantic, ChromaDB, ONNX embeddings, Ollama models, Express production server, Debian slim base image |
| `docker-compose.override.yml` | Ollama service image, `app` service build context (`Dockerfile.dev`), service dependency, environment variables, volumes |

## Component inventory

| Component | CycloneDX type | Declared version or range | PURL | Licence | Source evidence |
| --- | --- | --- | --- | --- | --- |
| `vulnerable-llms` | application | `1.0.0` | `pkg:npm/vulnerable-llms@1.0.0` | MIT | root `package.json` |
| `tsx` | library | `^4.19.4` | `pkg:npm/tsx` | not found in scope | root `package.json` `devDependencies` |
| `typescript` | library | `^5.8.3` | `pkg:npm/typescript` | not found in scope | root `package.json` `devDependencies` |
| Node.js runtime | platform | `>=22.0.0` | `pkg:generic/node@22.0.0` | not found in scope | root `package.json` `engines` |
| Express | library | not found in scope | `pkg:npm/express` | not found in scope | `README.md` production server steps, `build:server` script |
| Vitest | library | not found in scope | `pkg:npm/vitest` | not found in scope | root `package.json` `test` script (`cd frontend && vitest`) |
| pytest | library | not found in scope | `pkg:pypi/pytest` | not found in scope | root `package.json` `test:backend` script |
| React | library | not found in scope | `pkg:npm/react` | not found in scope | `README.md` technical stack |
| Vite | library | not found in scope | `pkg:npm/vite` | not found in scope | `README.md` technical stack |
| TypeScript (frontend) | library | not found in scope | `pkg:npm/typescript` | not found in scope | `README.md` technical stack |
| FastAPI | framework | not found in scope | `pkg:pypi/fastapi` | not found in scope | `README.md` technical stack |
| Pydantic | library | not found in scope | `pkg:pypi/pydantic` | not found in scope | `README.md` technical stack |
| ChromaDB | library | not found in scope | `pkg:pypi/chromadb` | not found in scope | `README.md` technical stack |
| ONNX runtime | library | not found in scope | `pkg:pypi/onnxruntime` | not found in scope | `README.md` technical stack |
| `sentence-transformers/all-MiniLM-L6-v2` | machine-learning-model | not found in scope | `pkg:generic/sentence-transformers/all-MiniLM-L6-v2` | not found in scope | `README.md` technical stack |
| `llama3.2:1b` | machine-learning-model | tag `1b` | `pkg:generic/ollama/llama3.2@1b` | not found in scope | `README.md` Ollama models |
| `qwen3:0.6b` | machine-learning-model | tag `0.6b` | `pkg:generic/ollama/qwen3@0.6b` | not found in scope | `README.md` Ollama models |
| `ollama/ollama` | container | tag not found in scope | `pkg:docker/ollama/ollama` | not found in scope | `docker-compose.override.yml` `ollama` service `image` |
| Application container image | container | build from `Dockerfile.dev` | not found in scope | not found in scope | `docker-compose.override.yml` `app` service `build` |
| Debian slim base image | operating-system | not found in scope | not found in scope | not found in scope | `README.md` technical stack |

The root `package.json` declares the `^` ranges for `tsx` and `typescript`, so the purl version qualifiers above are deliberately left off. A resolved SBOM should record the concrete versions that `npm ci` installs rather than the ranges shown here. For the container rows, no image digest or tag is available in scope, so record the digest after you pull the image.

CycloneDX also lets you mark dependency role. Treat the two root `devDependencies` and the test tooling as `scope: "excluded"` (not shipped at runtime), and the frontend, backend, model, and container components as `scope: "required"`.

## CycloneDX document shape

The root component carries the metadata that the analyzed manifest confirms: name, version, licence, and the two declared dev dependencies. The snippet below is illustrative and shows only the fields that the analyzed sources can fill.

```json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.5",
  "metadata": {
    "component": {
      "type": "application",
      "name": "vulnerable-llms",
      "version": "1.0.0",
      "licenses": [{ "license": { "id": "MIT" } }]
    }
  },
  "components": [
    { "type": "library", "name": "tsx", "version": "^4.19.4", "purl": "pkg:npm/tsx", "scope": "excluded" },
    { "type": "library", "name": "typescript", "version": "^5.8.3", "purl": "pkg:npm/typescript", "scope": "excluded" },
    { "type": "container", "name": "ollama/ollama", "purl": "pkg:docker/ollama/ollama" }
  ],
  "dependencies": [
    { "ref": "pkg:npm/vulnerable-llms@1.0.0", "dependsOn": ["pkg:npm/tsx", "pkg:npm/typescript"] }
  ]
}
```

Fill every omitted `version`, `licenses`, and image digest from the resolved lockfiles and pulled images before you publish the BOM.

## Dependency graph

The diagram shows the package dependency relationships that the analyzed sources support. Only the root package comes directly from a manifest; frontend and backend groups are derived from the README stack declaration and stay unresolved in version terms.

Figure: Package dependency relationships supported by the analyzed sources

```mermaid
graph TD
    ROOT["vulnerable-llms 1.0.0"] --> TSX["tsx ^4.19.4"]
    ROOT --> TSC["typescript ^5.8.3"]
    ROOT --> NODE["node >=22.0.0"]

    FRONTEND["Frontend npm install"] --> REACT["React"]
    FRONTEND --> VITE["Vite"]
    FRONTEND --> TSFRONT["TypeScript"]

    BACKEND["Backend pip requirements.txt"] --> FASTAPI["FastAPI"]
    BACKEND --> PYDANTIC["Pydantic"]
    BACKEND --> CHROMA["ChromaDB"]
    BACKEND --> ONNX["ONNX runtime"]
```

The next diagram shows the container and model side of the stack, as declared in `docker-compose.override.yml` and the README.

Figure: Container services and model artifacts in the development stack

```mermaid
graph LR
    STACK["Compose stack"] --> OLLAMA["ollama/ollama: untagged"]
    STACK --> APP["app: Dockerfile.dev"]
    STACK --> VOL["ollama_data volume"]
    OLLAMA --> LLAMA["llama3.2:1b"]
    OLLAMA --> QWEN["qwen3:0.6b"]
    OLLAMA --> EMBED["all-MiniLM-L6-v2 ONNX"]
    APP --> DEBIAN["Debian slim base"]
```

The root manifest doesn't depend directly on frontend or backend packages: the install scripts delegate to `cd frontend && npm install` and `pip install -r requirements.txt`. Declare those as separate sub-projects in the CycloneDX document rather than as children of `vulnerable-llms`.

## Producing this SBOM

A complete CycloneDX document for `vulnerable-llms` needs these inputs:

- `package.json` at the repository root, application metadata, `devDependencies`, and the `engines` constraint
- `frontend/package.json` plus `frontend/package-lock.json`, frontend component versions and the transitive tree
- `requirements.txt` at the repository root, as consumed by `install:backend`, backend component versions and pins
- `Dockerfile` and `Dockerfile.dev`, base OS image and OS package layers for the `app` service
- `docker-compose.yml` and `docker-compose.override.yml`, service images and build contexts
- Model identifiers for `sentence-transformers/all-MiniLM-L6-v2`, `llama3.2:1b`, and `qwen3:0.6b`, resolved digests

The analyzed set contains the root manifest and the development Compose override, so this inventory is a partial composition, not a resolved SBOM.

## Regenerating the SBOM

The root `package.json` defines the dependency materialization entry points:

```json
"install:backend": "pip install --upgrade pip && pip install -r requirements.txt",
"install:frontend": "cd frontend && npm install"
```

Figure: Regeneration pipeline from manifests to a scan-ready SBOM

```mermaid
graph LR
    M["Manifests: package.json, requirements.txt"] --> R["npm ci + install scripts"]
    R --> L["Lockfiles: package-lock.json, pip freeze"]
    L --> G["CycloneDX generators"]
    D["Dockerfiles + Compose files"] --> G
    G --> SBOM["sbom.cdx.json"]
    SBOM --> SCAN["Vulnerability scan + licence review"]
```

1. Run `npm ci` from the repository root to install the pinned root dev dependencies (`tsx`, `typescript`).
2. Run `npm run install:frontend` to resolve and install the frontend packages. This may create or update `frontend/package-lock.json`.
3. Run `npm run install:backend` to install the Python backend packages from `requirements.txt`, then export the resolved set to a lockfile, for example with `pip freeze --format=json`.
4. Run `npm run build:docker` (`docker-compose build`) so image-layer components reflect the resolved software, and record the resulting image digests.
5. Run a CycloneDX generator over each resolved input. Typical paths are `@cyclonedx/cyclonedx-npm` for the root and frontend manifests, `cyclonedx-py` for the backend lockfile, and image scanning for the OCI layers of the `app` and `ollama/ollama` images.
6. Merge the per-ecosystem results into one document, keeping the purls and the dependency edges shown in the previous diagrams.

The analyzed files don't name a dedicated SBOM generation script or CI job. Every step above is derived from the existing install and build scripts, so check the repository for an existing generation pipeline before you rely on manual regeneration.

## Unknown version pins

Because this inventory was analyzed from manifests and documentation rather than lockfiles, the following values are unresolved and must be treated as **not found in scope**, not as absent:

- **Frontend packages**: React, Vite, and frontend TypeScript appear only as stack names in `README.md`.
- **Backend packages**: FastAPI, Pydantic, ChromaDB, and the ONNX embedding runtime appear only as stack names in `README.md`; no version pins from `requirements.txt` are in scope.
- **Test tooling**: Vitest, pytest, and Express are named in scripts or README steps only, with no declared versions.
- **ML models**: `sentence-transformers/all-MiniLM-L6-v2`, `llama3.2:1b`, and `qwen3:0.6b` are named, including the `1b` and `0.6b` Ollama tags, but no model digests or registry identifiers are in scope.
- **Container components**: the `ollama` service uses `image: ollama/ollama` with no tag, so its resolved version is unknown. The `app` service builds from `Dockerfile.dev`, and the Debian slim base image tag isn't in scope.
- **Licences**: only the root package declares a licence (`MIT`). Every other licence value is not found in scope until the corresponding manifests and lockfiles are examined.

Don't use the `not found in scope` values as version pins or licence conclusions. Once you have `frontend/package.json`, `requirements.txt`, `Dockerfile`, `Dockerfile.dev`, and the lockfiles, replace each unresolved version, purl, and licence, then re-run the vulnerability scan.

## Using this SBOM for vulnerability scanning and licence review

For vulnerability scanning, feed the CycloneDX document into a scanner that consumes CycloneDX components and purls. Start with the root package and the resolved frontend and backend trees, then scan the container images separately: the Compose override names an untagged `ollama/ollama` image and a mutable `Dockerfile.dev` build context, so container findings can change between builds. The `OLLAMA_MODEL` and `OLLAMA_TOOL_MODEL` overrides described in `README.md` also mean the deployed model set can differ from the two models listed here.

For licence review, `MIT` is the only confirmed licence in this inventory. The frontend, backend, and model components may carry licences that create redistribution obligations, especially the ML models and the base operating system image. Obtain resolved licence data before you approve distribution or embed this application in a larger product.

## Related pages

- [Dependency and Container Vulnerability Remediation (Snyk)](doc:34f4ae90-c354-4a16-a6e6-f0ee86df450d)
- AI Bill of Materials (AI-BOM)
- Security Policies
- SOC 2 Readiness
- Readiness Summary