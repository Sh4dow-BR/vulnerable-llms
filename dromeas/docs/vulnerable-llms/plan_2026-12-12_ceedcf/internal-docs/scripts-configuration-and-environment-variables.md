# Scripts, configuration, and environment variables

This page covers the development tooling, scripts, and environment variables that drive the vulnerable-llms project. Use it to run, configure, and tune the development environment. For first-time setup, see [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003).

## Root npm scripts

The root `package.json` is the entry point for repository-level commands. It sets `"private": true`, points `"main"` at `frontend/dist/index.js`, and requires Node.js `>=22.0.0` through the `engines` field. Module type is declared per package: `frontend/package.json` sets `"type": "module"`, while the root file keeps the default CommonJS semantics.

All frontend commands are delegated to `frontend/package.json`. Backend commands run from the repository root.

| Script | Command | Purpose |
| --- | --- | --- |
| `build` | `cd frontend && npm run build` | Builds the frontend bundle with Vite. |
| `build:server` | `cd frontend && npm run build:server` | Compiles the Express server TypeScript with `tsc`. |
| `dev` | `cd frontend && npm run dev` | Starts the Vite dev server from the frontend directory. |
| `dev:http` | `cd frontend && npm run dev:http` | Starts Vite bound to `0.0.0.0:3000`. |
| `dev:watch` | `cd frontend && npm run dev:watch` | Starts Vite bound to `0.0.0.0:3000` with file watching. |
| `server:dev` | `cd frontend && npm run server:dev` | Starts the Express server with tsx. |
| `server:dev:http` | `cd frontend && npm run server:dev:http` | Starts the Express server with tsx, bound to `0.0.0.0:3000`. |
| `start` | `cd frontend && node dist/index.js` | Runs the compiled server from the frontend `dist` directory. |
| `start:http` | `cd frontend && node dist/index.js http 3000` | Runs the compiled server on port 3000. |
| `install:backend` | `pip install --upgrade pip && pip install -r requirements.txt` | Installs Python dependencies from `requirements.txt`. |
| `install:frontend` | `cd frontend && npm install` | Installs frontend dependencies. |
| `build:docker` | `docker-compose build` | Builds the production Docker image using `docker-compose.yml`. |
| `dev:docker` | `docker-compose -f docker-compose.override.yml up --build` | Starts the development Docker Compose stack with overrides. |
| `test` | `cd frontend && vitest` | Runs frontend tests in watch mode. |
| `test:frontend` | `cd frontend && npm run test:run` | Runs frontend tests once (non-watch). |
| `test:backend` | `pytest` | Runs the Python backend tests with pytest. |
| `test:all` | `npm run test:backend && npm run lint && npm run typecheck && npm run test:frontend` | Runs backend tests, linting, type checking, and frontend tests in sequence. |
| `lint` | `cd frontend && npm run lint` | Runs ESLint on frontend TypeScript and TSX files. |
| `typecheck` | `cd frontend && npm run type-check` | Runs `tsc --noEmit` for TypeScript type checking. |

The `typecheck` script is an alias for the frontend `type-check` script. The `test` script delegates to the same `vitest` command as the frontend `test` script; use `test:frontend` to run tests once without watch mode. The backend dependencies installed by `install:backend` include `pytest>=7.0.0`, `httpx<0.24`, `pydantic-settings>=2.0.0`, and `aiohttp>=3.8.0`.

## Frontend package.json scripts and vite setup

The frontend has its own `package.json` under `frontend/`. It declares `"type": "module"` and lists these scripts:

| Script | Command | Purpose |
| --- | --- | --- |
| `dev` | `vite` | Starts the Vite dev server with default configuration. |
| `dev:http` | `vite --host 0.0.0.0 --port 3000` | Starts Vite bound to all interfaces on port 3000. |
| `dev:watch` | `vite --host 0.0.0.0 --port 3000` | Same command as `dev:http`; both bind to `0.0.0.0:3000`. |
| `build` | `vite build` | Builds the production frontend bundle. |
| `build:server` | `tsc` | Compiles the server-side TypeScript. |
| `preview` | `vite preview` | Serves the production build locally for preview. |
| `start` | `node dist/index.js` | Runs the compiled Express server. |
| `start:http` | `node dist/index.js http 3000` | Runs the compiled server on port 3000. |
| `server:dev` | `tsx src/index.ts` | Starts the Express server with tsx for rapid development. |
| `server:dev:http` | `tsx src/index.ts http 3000` | Starts the Express server with tsx on port 3000. |
| `lint` | `eslint src/**/*.{ts,tsx}` | Lints frontend TypeScript and TSX files. |
| `lint:fix` | `eslint src/**/*.{ts,tsx} --fix` | Lints and auto-fixes frontend files. |
| `type-check` | `tsc --noEmit` | Type-checks the frontend without emitting output. |
| `test` | `vitest` | Runs Vitest in watch mode. |
| `test:run` | `vitest run` | Runs Vitest once. |

### Vite configuration

The Vite configuration is in `frontend/vite.config.ts`:

```ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: 'build'
  },
  server: {
    host: '0.0.0.0',
    port: 3000,
    watch: {
      usePolling: true,
      interval: 500,
      ignored: ['!**/node_modules/**']
    },
    hmr: {
      port: 3000,
      host: '0.0.0.0'
    },
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
        secure: false
      }
    }
  },
})
```

Key development behaviors:

- The React plugin enables the JSX transform and Fast Refresh.
- `build.outDir` redirects the Vite production output to `build` instead of Vite's default `dist`. The `tsc` server build (`build:server`) is what produces `dist/index.js`, which the `start` scripts execute. See [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159) for the full runtime picture.
- The dev server binds to `0.0.0.0:3000` so it's reachable from inside Docker.
- `watch.usePolling: true` with `interval: 500` detects file changes on filesystems that don't emit native events, which is common with Docker bind mounts.
- The watch `ignored` pattern `'!**/node_modules/**'` uses a leading `!` to negate the exclusion, so `node_modules` stays inside the watched set.
- HMR listens on port 3000 and the same host.
- The `/api` proxy forwards frontend API requests to `http://localhost:5000`, where the FastAPI backend runs. `changeOrigin: true` rewrites the host header, and `secure: false` disables TLS verification for local development.

Figure: Frontend dev server request flow

```mermaid
sequenceDiagram
    participant Browser
    participant Vite as Vite dev server (3000)
    participant Backend as FastAPI backend (5000)
    Browser->>Vite: GET / (React app)
    Vite-->>Browser: HTML and HMR client
    Browser->>Vite: GET /api/demo
    Vite->>Backend: Proxy /api to localhost:5000
    Backend-->>Vite: JSON response
    Vite-->>Browser: JSON response
```

### Vitest configuration

Frontend tests are configured in `frontend/vitest.config.ts`:

```ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/setupTests.ts'],
    include: ['src/**/*.{test,spec}.{ts,tsx}']
  }
});
```

Tests run in the `jsdom` environment, expose globals (`describe`, `it`, and so on) without imports, load `./src/setupTests.ts` before each run, and match only `src/**/*.{test,spec}.{ts,tsx}`. See [Testing strategy and running tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922) for the backend test layout.

## Environment variables

The project applies environment variables at three layers: Docker Compose services, the frontend build and dev server, and the Python backend through `pydantic-settings`.

Figure: Where each environment variable is applied

```mermaid
graph TD
    S["Shell or .env"] -->|OLLAMA_HOST| C["docker-compose.override.yml"]
    C --> A[app container env]
    D["Dockerfile.dev ENV"] --> A
    A --> P["Settings in backend/app/config.py"]
    A --> N[Node and Express server]
    P --> API[FastAPI app and CORS]
```

### Docker compose environment

Both `docker-compose.yml` (production) and `docker-compose.override.yml` (development) set environment variables for the `ollama` and `app` services.

**Ollama service**. `docker-compose.yml` sets these tuning variables:

| Variable | Value | Purpose |
| --- | --- | --- |
| `OLLAMA_KEEP_ALIVE` | `24h` | Keeps models loaded in memory for 24 hours after the last request. |
| `OLLAMA_NUM_PARALLEL` | `2` | Limits the number of parallel model requests. |
| `OLLAMA_LOAD_TIMEOUT` | `300` | Sets a 5-minute timeout for loading models. |
| `OLLAMA_MAX_QUEUE` | `10` | Caps the request queue to prevent overload. |
| `OLLAMA_MAX_LOADED_MODELS` | `2` | Limits how many models Ollama loads concurrently. |

`docker-compose.override.yml` sets only `OLLAMA_KEEP_ALIVE=24h` for the Ollama service. Because the root `dev:docker` script passes `-f docker-compose.override.yml`, that file is the only Compose file in play for that run, so the remaining tuning variables listed in `docker-compose.yml` apply only when you start the stack with `docker-compose.yml`. To tune the dev stack, add the variables to the override file as shown in [Configuring the development environment](#configuring-the-development-environment).

The override file also publishes Ollama on the host by mapping port `11434:11434`. The production file doesn't publish that port; only the `app` service's `5000:5000` is exposed. The dev override publishes both `5000:5000` and `3000:3000` for the `app` service, and uses `restart: unless-stopped` for `app` alongside `restart: always` for `ollama`.

**App service**:

| Variable | Production value (`docker-compose.yml`) | Development value (`docker-compose.override.yml`) |
| --- | --- | --- |
| `OLLAMA_HOST` | `http://ollama:11434` | `${OLLAMA_HOST:-http://ollama:11434}` (defaults to `http://ollama:11434`, overridable from the shell) |
| `ENVIRONMENT` | `production` | `development` |
| `NODE_ENV` | `production` | `development` |

Because the development override uses `${OLLAMA_HOST:-http://ollama:11434}`, you can point the app container at a different Ollama endpoint from your host shell when running `docker-compose -f docker-compose.override.yml up`.

Figure: Compose service environment and ports

```mermaid
graph LR
    H[Host shell] -->|OLLAMA_HOST| A[app service]
    A -->|5000:5000| H
    A -->|3000:3000| H
    A -->|http://ollama:11434| O[ollama service]
    O -->|11434:11434| H
```

### Backend configuration with pydantic-settings

Backend settings are defined in `backend/app/config.py` using `pydantic-settings`. The `Settings` class inherits from `BaseSettings`, which reads environment variables automatically. The module imports it with a fallback for older Pydantic versions:

```python
try:
    from pydantic_settings import BaseSettings
except ImportError:
    # Fallback for older pydantic versions
    from pydantic import BaseSettings
```

The global instance is `settings = Settings()`.

Settings fields and their default values:

| Field | Default | Environment variable |
| --- | --- | --- |
| `app_name` | `"Vulnerable LLMs API"` | `APP_NAME` |
| `version` | `"2025.1.0"` | `VERSION` |
| `description` | `"OWASP LLM Top 10 2025 Vulnerability Demonstration API"` | `DESCRIPTION` |
| `environment` | `"development"` | `ENVIRONMENT` |
| `debug` | `False` | `DEBUG` |
| `log_level` | `"INFO"` | `LOG_LEVEL` |
| `ollama_host` | `"http://ollama:11434"` | `OLLAMA_HOST` |
| `ollama_model` | `"llama3.2:1b"` | `OLLAMA_MODEL` |
| `ollama_tool_model` | `"qwen3:0.6b"` | `OLLAMA_TOOL_MODEL` |
| `ollama_auto_pull` | `True` | `OLLAMA_AUTO_PULL` |
| `chroma_persist_directory` | `"./chroma_db"` | `CHROMA_PERSIST_DIRECTORY` |
| `cors_origins` | `["*"]` | `CORS_ORIGINS` |
| `max_request_size` | `10485760` (10 MB) | `MAX_REQUEST_SIZE` |
| `request_timeout` | `90` | `REQUEST_TIMEOUT` |

The `model_config` attribute sets:

```python
model_config = {
    "env_file": ".env",
    "case_sensitive": False
}
```

This tells `pydantic-settings` to load variables from a `.env` file in the process working directory and to match field names case-insensitively. Because `case_sensitive` is `False`, the environment variable `ENVIRONMENT` maps to the field `environment`. Values set as real environment variables (for example, the `environment` block in `docker-compose.override.yml`) take precedence over `.env` file entries.

Computed properties on `Settings`:

- `ollama_models` returns the distinct models in pull order: `list(dict.fromkeys([self.ollama_model, self.ollama_tool_model]))`. If both model variables are set to the same value, the list contains one entry.
- `is_production` returns `self.environment == "production"`.
- `is_development` returns `self.environment == "development"`.

The `debug` field carries the description "Enable debug mode (set via DEBUG env var)", so `DEBUG=true` flips it. `settings.cors_origins` defaults to `["*"]` and feeds the FastAPI CORS middleware. The code comment marks this as intentionally permissive for educational demos and notes that production should replace `["*"]` with specific allowed origins. Model provisioning variables (`OLLAMA_MODEL`, `OLLAMA_TOOL_MODEL`, `OLLAMA_AUTO_PULL`) are detailed in [LLM runtime and model provisioning](doc:36b9b554-5934-4fbb-ab15-dc05017c1a34).

### Frontend and container environment variables

`frontend/vite.config.ts` doesn't read environment variables. The dev server proxy target is hard-coded to `http://localhost:5000`. Inside the dev container, the Vite dev server on port 3000 proxies `/api` requests to the backend on port 5000, and the backend reaches Ollama through `OLLAMA_HOST`.

`Dockerfile.dev` bakes in these defaults at image build time:

```dockerfile
ENV PYTHONPATH=/app:/app/backend
ENV ENVIRONMENT=development
ENV NODE_ENV=development
```

- `PYTHONPATH=/app:/app/backend` lets Python import the `backend` package and its modules from the container's `/app` working directory.
- `ENVIRONMENT=development` and `NODE_ENV=development` select development behavior for the backend settings and for Node.js tooling such as the Express server. `docker-compose.override.yml` sets the same values for the `app` service, so they stay consistent when the image is used through Compose.

## Volume mounts and hot reload

For development, `docker-compose.override.yml` mounts the source directories into the `app` container:

```yaml
volumes:
  - ./content:/app/content
  - ./backend:/app/backend
  - ./frontend:/app/frontend
  - /app/frontend/node_modules
  - /app/frontend/build
```

The first three entries are bind mounts. They map the host's `content`, `backend`, and `frontend` directories into the container at `/app/content`, `/app/backend`, and `/app/frontend`, so edits on the host change files inside the container without an image rebuild.

The last two entries are anonymous volumes that shadow paths inside the mounted `frontend` directory:

- `/app/frontend/node_modules` preserves the dependencies installed in the image by `RUN npm install`, so the host's `frontend/node_modules` (which may be missing or built for another operating system) doesn't replace them.
- `/app/frontend/build` covers Vite's build output directory, which `vite.config.ts` sets with `build.outDir: 'build'`, so host build artifacts don't get mounted over.

This arrangement enables:

- Backend source hot reload, because `/app/backend` is bind-mounted and `watchdog` is installed in the image (`RUN pip install watchdog`).
- Frontend hot reload through the Vite dev server with polling enabled, since the source is bind-mounted and `watch.usePolling` is `true`.
- Dependency isolation, so Linux-compiled Node modules from the host aren't used inside the container.

Figure: Development bind mounts and volume shadowing

```mermaid
graph TD
    H[Host filesystem] -->|bind mount| C[Container /app]
    C -->|/app/backend| B[Backend source]
    C -->|/app/frontend| F[Frontend source]
    C -->|/app/content| D[Content files]
    C -->|anonymous volume| NM[Container node_modules]
    C -->|anonymous volume| BL[Container build directory]
    B -->|source reload| PY[Backend dev server]
    F -->|Vite polling| VI[Vite dev server]
```

The production `docker-compose.yml` mounts only `./content:/app/content`. Backend and frontend code is baked into the image during the Docker build, so there's no source hot reload in production.

## Embedding precompute script

`Dockerfile.dev` copies `backend/` and `scripts/` into the image, then runs a Python script during the build:

```dockerfile
COPY ./backend/ ./backend/
COPY ./scripts/ ./scripts/
RUN python backend/scripts/precompute_common_word_embeddings.py || echo "⚠️ Precompute cache step failed"
RUN pip install watchdog
```

The script lives at `backend/scripts/precompute_common_word_embeddings.py`. The `|| echo` fallback means the image build continues even if the step fails, printing a warning to the build log instead of aborting. The embeddings stack comes from `sentence-transformers>=2.7.0`, which `requirements.txt` installs before the script runs. The same build step also installs `watchdog`, which supports file-change detection during development.

## Startup sequencing with docker-dev-start.sh

`Dockerfile.dev` copies `./scripts/` to `/app/scripts/`, makes the startup script executable, and uses it as the container command:

```dockerfile
RUN chmod +x /app/scripts/docker-dev-start.sh
CMD ["/app/scripts/docker-dev-start.sh"]
```

The Dockerfile comment above the `CMD` states:

> Start both dev servers with proper health check sequencing

The `app` service in `docker-compose.override.yml` declares `depends_on: - ollama`, so Compose starts the Ollama container before the app container. The image also exposes both development ports:

```dockerfile
EXPOSE 5000 3000
```

The startup logic itself lives in `scripts/docker-dev-start.sh`. The sequencing declared in the Compose files and the Dockerfile is: Ollama starts first, the app container then runs `docker-dev-start.sh` to bring up the backend on port 5000 and the Vite dev server on port 3000, and the backend reaches Ollama through `OLLAMA_HOST` (default `http://ollama:11434`).

Figure: Development container startup sequence

```mermaid
sequenceDiagram
    participant DC as docker-compose
    participant O as Ollama container
    participant A as App container
    DC->>O: Start ollama service
    O-->>DC: Ready on 11434
    DC->>A: Start app service (depends_on satisfied)
    A->>A: Run /app/scripts/docker-dev-start.sh
    Note over A: Start backend (port 5000)
    Note over A: Start frontend (port 3000)
    A->>O: Backend connects to OLLAMA_HOST
```

## Configuring the development environment

To override backend defaults locally, create a `.env` file in the directory where the backend process runs; `pydantic-settings` loads it automatically. For example:

```env
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
DEBUG=true
CORS_ORIGINS=["http://localhost:3000"]
```

List-typed fields such as `CORS_ORIGINS` use JSON syntax. Environment variables already set in the process environment win over `.env` entries, so values from `docker-compose.override.yml` take effect inside the container.

When using `docker-compose -f docker-compose.override.yml up`, set `OLLAMA_HOST` in your shell to change the app's Ollama endpoint:

```bash
OLLAMA_HOST=http://host.docker.internal:11434 docker-compose -f docker-compose.override.yml up
```

To tune Ollama's request handling for a resource-constrained machine, add the tuning variables to the `ollama` service in your development setup. The production `docker-compose.yml` already uses these values, so you can copy them:

```yaml
services:
  ollama:
    environment:
      - OLLAMA_KEEP_ALIVE=24h
      - OLLAMA_NUM_PARALLEL=2
      - OLLAMA_LOAD_TIMEOUT=300
      - OLLAMA_MAX_QUEUE=10
      - OLLAMA_MAX_LOADED_MODELS=2
```

Alternatively, set the model and auto-pull behavior through the backend settings (`OLLAMA_MODEL`, `OLLAMA_TOOL_MODEL`, `OLLAMA_AUTO_PULL`) as described in [LLM runtime and model provisioning](doc:36b9b554-5934-4fbb-ab15-dc05017c1a34).

## Related

- [Testing strategy and running tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922)
- [Troubleshooting and debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9)
- [Technical reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325)
- [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159)