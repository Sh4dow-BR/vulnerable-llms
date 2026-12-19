# Contributing guide: Repository layout, branching, pull requests, and releases

This page explains how the `vulnerable-llms` repository is organized, how to prepare and submit a change, which checks to run before you open a pull request, and what to record when a release is cut. It also covers the one rule that overrides every other contribution rule: the vulnerabilities in this lab are deliberate.

## Read this first: The security policy governs every contribution

`SECURITY.md` states that the application is **intentionally vulnerable** and exists for education. It lists the security features that are deliberately disabled or misconfigured, including:

- CORS set to allow all origins (`*`)
- Debug mode enabled by default
- Input validation intentionally weak
- Minimal authentication and authorization
- No rate limiting
- Multiple injection vulnerabilities

> [!WARNING]
> Do not "fix" an intentional vulnerability as part of an unrelated change. The lab's demos depend on that behavior, and `SECURITY.md` explicitly asks people not to report the educational vulnerabilities as security issues.

If you believe you found something genuinely unintended, `SECURITY.md` asks you to report it by opening an issue with the `security` label when it is:

- An unintended vulnerability that could affect users running the demo
- A security issue in the deployment or setup process
- A vulnerability that extends beyond the educational scope

Use this decision flow before you change anything that looks like a security defect.

Figure: Deciding whether a security-looking finding should change code
```mermaid
flowchart TD
    A["Found a security issue"] --> B{"Is it one of the intentional demos?"}
    B -->|"Yes"| C["Leave the vulnerability in place"]
    B -->|"No"| D{"Does it affect demo users or setup?"}
    D -->|"Yes"| E["Open an issue with the security label"]
    D -->|"No"| F["Document the reasoning in the pull request"]
    C --> G["Update SECURITY.md if scope changed"]
    E --> G
    F --> G
```

### When a change does touch intentional behavior

If your change legitimately alters how a vulnerability behaves, or adds a new one, treat the policy and the demo docs as part of the same change:

1. Update `SECURITY.md` so the list of intentionally disabled or misconfigured features still describes the repository accurately.
2. Update the documentation for the affected demo page, so the described scenario matches what the page now does.
3. Call out the behavior change explicitly in the pull request and in the release notes.

## Repository layout

The repository is a single project with a FastAPI backend, a React/TypeScript frontend, and npm scripts at the root that drive both.

Figure: Contributor-facing layout of the repository
```mermaid
graph TD
    Root["vulnerable-llms repository"] --> Backend["backend/ FastAPI app"]
    Root --> Frontend["frontend/ React and Vite app"]
    Root --> Compose["Docker Compose files"]
    Root --> Policy["README.md and SECURITY.md"]
    Root --> Pkg["package.json root scripts"]
    Backend --> Models["app/models/requests.py"]
    Frontend --> Layout["src/components/layout/"]
    Frontend --> Dist["dist/ compiled Express server"]
```

### `backend/`

The Python/FastAPI application. Request models live in `backend/app/models/requests.py`, where each Pydantic model defines the API contract for a demo or service:

| Model | Purpose |
| --- | --- |
| `LLMRequest` | Basic LLM call with `user_input` (1-2000 characters) |
| `EnhancedLLMRequest` | Attack level plus optional `custom_prompt` (max 1000 characters) |
| `LLM10Request` | `prompt_type` for the unbounded consumption demo |
| `AutoAttackRequest` | `max_attempts` from 1 to 50, default 10 |
| `AttackGenerationRequest` | `vulnerability_type`, `difficulty` matching `^(easy|medium|hard)$`, and `count` from 1 to 20 |
| `GitHubScrapeRequest` | `github_url` and `include_malicious_examples` |
| `RAGQueryRequest` | `query`, `max_results` from 1 to 10, `generate_answer`, optional `metadata_filter` |
| `RAGPoisonRequest` | 1 to 10 items in `poison_content` |
| `VectorSearchRequest` | `search_type`, `max_results` from 1 to 20, `similarity_threshold` from 0.0 to 1.0 |
| `EmbeddingInversionRequest` | `target_ids`, `attack_method` matching `^(nearest_neighbor|gradient_based)$` |
| `VectorCleanupRequest` | `ids_to_remove` (use `['all']` to clear all) and optional `cleanup_by_type` |

Field constraints in these models are the API's contract, so changing a `min_length`, `max_length`, `ge`/`le` bound, or `pattern` is a behavior change you should record in the pull request. To extend this layer, follow [How to add a new API router and model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6).

### `frontend/`

The React and TypeScript application built with Vite. Page-level demo content is composed with `VulnerabilityPageLayout` from `frontend/src/components/layout/VulnerabilityPageLayout.tsx`. That component takes:

- `title`, `overview`, and `children` for the page body
- `demoScenario` and `mitigations` (rendered as a list; mitigation strings support HTML)
- `showEnhancedDemo` with `enhancedDemoPath` for an "Enhanced Demo" link
- `showAutoAttack` to expose the `/auto-attack` route
- `additionalDemos` for extra `{ path, label, icon }` links

New demo pages should reuse this layout instead of hand-rolling page structure. The task-level steps are in [How to add a new frontend demo page](doc:a53215cb-3863-4b6a-8016-d2ff22aeb3dd). The compiled Express server that serves the built app lands in `frontend/dist/index.js`, which the root `package.json` declares as `main`; see [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159).

### Root scripts in `package.json`

Every check and build command you need as a contributor is a root script that delegates into `frontend/` or Python:

| Script | Command |
| --- | --- |
| `test:all` | `npm run test:backend && npm run lint && npm run typecheck && npm run test:frontend` |
| `test:backend` | `pytest` |
| `test:frontend` | `cd frontend && npm run test:run` |
| `lint` | `cd frontend && npm run lint` |
| `typecheck` | `cd frontend && npm run type-check` |
| `install:backend` | `pip install --upgrade pip && pip install -r requirements.txt` |
| `install:frontend` | `cd frontend && npm install` |
| `dev` | `cd frontend && npm run dev` |
| `build`, `build:server` | Build the React app or compile the Express server |
| `dev:docker` | `docker-compose -f docker-compose.override.yml up --build` |

`package.json` requires `node` `>=22.0.0` and marks the package `private`, so the version field (`1.0.0`) is the project version rather than a published npm artifact.

### Docker and environment files

`docker-compose.override.yml` starts the full development stack (frontend, backend, and Ollama) and `docker-compose.yml` is used for the production build via `docker-compose up --build`. Model selection is controlled by `OLLAMA_MODEL`, `OLLAMA_TOOL_MODEL`, and `OLLAMA_AUTO_PULL`, documented in `.env.example`. If you add or rename an environment variable, update that file and the configuration reference in [Scripts, configuration and environment variables](doc:213fdc7b-e003-4b03-b643-b451164601d8).

## Set up your workspace

You need Docker with Docker Compose, Node.js 22 or later, Python 3.11 or later for local backend work, and at least 8 GB of available RAM for Ollama. Full onboarding steps are in [Getting started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003).

1. Clone the repository and move into the project folder.
2. Install root, frontend, and backend dependencies:

   ```bash
   npm ci
   npm run install:frontend
   npm run install:backend
   ```

3. Start the stack you need. For the complete environment, run `docker-compose -f docker-compose.override.yml up`. For local development, run `npm run dev` in one terminal and `cd backend && python main.py` in another.
4. Confirm the backend is ready at `http://localhost:5000/health/ready` and that `models_ready` is `true` before you exercise demos.

On macOS, ChromaDB compilation errors are resolved by exporting the SDK paths before installing requirements:

```bash
export SDKROOT=$(xcrun --show-sdk-path)
export CPLUS_INCLUDE_PATH="$SDKROOT/usr/include/c++/v1:$SDKROOT/usr/include"
pip install -r requirements.txt
```

## Branch, commit, and open a pull request

Releases in this repository are delivered through pull requests, so a pull request is the unit of review for every change, including release changes.

Figure: Pull request flow from working branch to merge
```mermaid
sequenceDiagram
    participant Dev as Contributor
    participant Branch as Topic branch
    participant PR as Pull request
    participant Rev as Reviewer
    Dev->>Branch: Make focused commits
    Dev->>Dev: Run npm run test:all
    Dev->>PR: Open pull request with summary
    PR->>Rev: Request review
    Rev->>PR: Review code, SECURITY.md, and demo docs
    Rev->>PR: Merge
```

1. Create a topic branch from the current mainline for the change you're making.
2. Keep each commit focused on a single concern, and write commit messages in the imperative voice that describe the behavior change.
3. If the change affects a demo, an API model, or an intentional vulnerability, include the related `SECURITY.md` and documentation updates in the same branch.
4. Run the local checks in the next section before you push.
5. Open the pull request and describe what changed, why, and how you verified it. Name the affected demos or API models, and list any new or renamed environment variables.

Reviewers should verify three things in every pull request: that the checks pass, that no intentional vulnerability was silently removed, and that the corresponding documentation still describes the code.

## Checks to run before you open a pull request

`npm run test:all` runs the full pre-PR suite in order: backend tests, linting, type checking, and frontend unit tests.

```bash
npm run test:all
```

Run the individual suites when you're iterating:

```bash
npm run test:backend      # pytest
npm run lint              # ESLint in frontend/
npm run typecheck         # TypeScript validation in frontend/
npm run test:frontend     # vitest run in frontend/
```

Backend tests need the Python dependencies installed and the virtual environment activated first:

```bash
source venv/bin/activate
pip install -r requirements.txt
```

Test layout, fixtures, and how to add coverage for new demos are described in [Testing strategy and running tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922). If a check fails and the cause isn't obvious, [Troubleshooting and debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9) covers the verified startup, dependency, build, and test failures.

If your change adds a vulnerability demo, also run the stack and exercise the new page end to end, a green test suite doesn't prove the demo scenario still behaves as documented.

## Cutting a release

Releases go through a pull request. The steps below describe what a release pull request needs to contain.

Figure: Release pull request flow
```mermaid
flowchart LR
    A["Merged changes"] --> B["Open release pull request"]
    B --> C["Run npm run test:all"]
    C --> D["Write release notes"]
    D --> E["Review and merge"]
```

1. Open a pull request that gathers the changes for the release.
2. Run `npm run test:all` on that branch and confirm it passes.
3. Update the `version` field in `package.json` if the release changes it.
4. Write release notes that cover the topics below.
5. Get review and merge the release pull request.

### What the release notes should record

- **New and changed demos**, grouped by OWASP LLM category, using the names from the README list (for example prompt injection at LLM01, indirect prompt injection at LLM01-RAG, sensitive information disclosure at LLM02, insecure output handling at LLM05, excessive agency at LLM06, system prompt leakage at LLM07, vector and embedding attacks at LLM08, misinformation at LLM09, and resource exhaustion at LLM10).
- **Changes to intentional behavior**, with a pointer to the updated `SECURITY.md` entry and the affected demo documentation.
- **API contract changes**, naming the request models in `backend/app/models/requests.py` whose fields, defaults, or validation bounds changed.
- **Configuration changes**, listing new, renamed, or removed environment variables and the updated `.env.example` entries.
- **Build and runtime changes**, such as changes to the Vite build, the Express server in `frontend/dist/index.js`, or the Docker Compose startup behavior.
- **Dependency or runtime requirement changes**, including the `node >=22.0.0` engine constraint and the Ollama model pulls (`llama3.2:1b`, `qwen3:0.6b`).

## Related pages

- [Core components](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634) for modules, services, and data flow behind the lab.
- [How to add a new vulnerability demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8) for the end-to-end demo workflow.
- [How to add a new RAG content source or poisoned document](doc:16f585d5-9d17-4451-aca2-612fabc13f36) for extending the RAG attack scenario.
- [Technical reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325) for data models, types, configuration, and constants.