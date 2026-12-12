# Scripts, configuration, and environment variables

This page covers the development tooling, scripts, and environment variables that drive the vulnerable-llms project. Use it to run, configure, and tune the development environment. For first-time setup, see [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003).

## Root npm scripts

The root `package.json` is the monorepo entry point. It defines `"private": true`, `"type": "module"` on the frontend, and requires Node.js `>=22.0.0`.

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

The `typecheck` script is an alias for the frontend `type-check` script. The `test` script delegates to the same `vitest` command as the frontend `test` script; use `test:frontend` to run tests once without watch mode.

## Frontend package.json scripts and vite setup

The frontend has its own `package.json` under `frontend/`. It declares `"type": "module"` and lists these scripts:

| Script | Command | Purpose |
| --- | --- | --- |
| `dev` | `vite` | Starts the Vite dev server with default configuration. |
| `dev:http` | `vite --host 0.0.0.0 --port 3000` | Starts Vite bound to all interfaces on port 3000. |
| `dev:watch` | `vite --host 0.0.0.0 --port 3000` | Same as `dev:http`; both use the same command. |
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

- The React plugin enables JSX transform and Fast Refresh.
- `build.outDir` redirects production output to `build` instead of Vite's default `dist`.
- The dev server binds to `0.0.0.0:3000` so it is reachable from inside Docker.
- `watch.usePolling: true` with `interval: 500` ensures file changes are detected on filesystems that do not emit native events (common in Docker bind mounts).
- The watch `ignored` pattern `'!**/node_modules/**'` tells Vite to include `node_modules` in the watched paths (the `!` negates the default exclusion), which is needed when dependencies are symlinked or mounted.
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

## Environment variables

The project uses environment variables at three layers: Docker Compose services, the frontend build and dev server, and the Python backend via `pydantic-settings`.

### Docker compose environment

Both `docker-compose.yml` (production) and `docker-compose.override.yml` (development) set environment variables for the `ollama` and `app` services.

**Ollama service**, `docker-compose.yml` sets tuning variables:

| Variable | Value | Purpose |
| --- | --- | --- |
| `OLLAMA_KEEP_ALIVE` | `24h` | Keeps models loaded in memory for 24 hours after the last request. |
| `OLLAMA_NUM_PARALLEL` | `2` | Limits the number of parallel model requests. |
| `OLLAMA_LOAD_TIMEOUT` | `300` | Sets a 5-minute timeout for loading models. |
| `OLLAMA_MAX_QUEUE` | `10` | Sets the maximum request queue size to prevent overload. |
| `OLLAMA_MAX_LOADED_MODELS` | `2` | Limits the number of models Ollama loads concurrently. |

`docker-compose.override.yml` sets only `OLLAMA_KEEP_ALIVE=24h` for the Ollama service. When the override file is used (as with `dev:docker`), the other tuning variables are not set, so Ollama uses its own defaults unless provided elsewhere.

**App service**:

| Variable | Production value (`docker-compose.yml`) | Development value (`docker-compose.override.yml`) |
| --- | --- | --- |
| `OLLAMA_HOST` | `http://ollama:11434` | `${OLLAMA_HOST:-http://ollama:11434}` (defaults to `http://ollama:11434`, overridable from the shell) |
| `ENVIRONMENT` | `production` | `development` |
| `NODE_ENV` | `production` | `development` |

The development override uses `${OLLAMA_HOST:-http://ollama:11434}`, so you can override the Ollama endpoint from your host shell when running `docker-compose -f docker-compose.override.yml up`.

### Backend configuration with pydantic-settings

The backend settings are defined in `backend/app/config.py` using `pydantic-settings`. The `Settings` class inherits from `BaseSettings`, which reads environment variables automatically. The global instance is `settings = Settings()`.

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

This tells `pydantic-settings` to load variables from a `.env` file at the project root and to treat field names case-insensitively when matching environment variables. Because `case_sensitive` is `False`, the environment variable `ENVIRONMENT` maps to the field `environment`.

Computed properties on `Settings`:

- `ollama_models` returns the distinct list `[ollama_model, ollama_tool_model]` in order.
- `is_production` returns `self.environment == "production"`.
- `is_development` returns `self.environment == "development"`.

`settings.cors_origins` defaults to `["*"]` and is used by the FastAPI CORS middleware. The code comment warns that this is intentionally permissive for educational demos and that production should replace `["*"]` with specific origins.

### Frontend environment variables

The frontend does not read environment variables directly in `vite.config.ts`. The dev server proxy target is hard-coded to `http://localhost:5000`. When running inside Docker, the Vite dev server (port 3000) proxies API requests to the backend on port 5000; the backend then talks to Ollama via `OLLAMA_HOST`.

`NODE_ENV=development` is set in the Docker Compose override and in `Dockerfile.dev`, which influences Node.js behavior for the Express server and frontend tooling.

`PYTHONPATH=/app:/app/backend` is set in `Dockerfile.dev` so that Python can import the `backend` package and modules directly from the container's working directory.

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

The first three mounts bind the host's `content`, `backend`, and `frontend` directories into the container at `/app/content`, `/app/backend`, and `/app/frontend`. This gives live code updates: editing files on the host changes the files inside the container without rebuilding the image.

The last two entries are anonymous volumes that shadow the corresponding directories inside the mounted `frontend` volume:

- `/app/frontend/node_modules` preserves the container's installed dependencies, overriding the host `frontend/node_modules` (which may not exist or may be incompatible with the container's operating system).
- `/app/frontend/build` preserves the Vite build output directory, preventing the host's build artifacts (if any) from being mounted over.

This arrangement enables:

- Backend hot reload through the uvicorn server if it runs with `--reload` (the `docker-dev-start.sh` script is responsible for starting the backend; see below).
- Frontend hot reload through the Vite dev server with polling enabled (see `vite.config.ts`), because the source is bind-mounted.
- Dependency isolation so that Linux-compiled Node modules from the host are not used inside the container.

Figure: Development bind mounts and volume shadowing

```mermaid
graph TD
    H[Host filesystem] -->|bind mount| C[Container /app]
    C -->|/app/backend| B[Backend source]
    C -->|/app/frontend| F[Frontend source]
    C -->|/app/content| D[Content files]
    C -->|anonymous volume| NM[Container node_modules]
    C -->|anonymous volume| BL[Container build directory]
    B -->|hot reload| PY[uvicorn dev server]
    F -->|Vite polling| VI[Vite dev server]
```

The production `docker-compose.yml` only mounts `./content:/app/content`; the backend and frontend code are baked into the image during the Docker build, so there is no source hot reload in production.

## Embedding precompute script

The development Dockerfile (`Dockerfile.dev`) runs a Python script during image build:

```dockerfile
RUN python backend/scripts/precompute_common_word_embeddings.py || echo "⚠️ Precompute cache step failed"
```

The script is located at `backend/scripts/precompute_common_word_embeddings.py` (the source path is `./backend/` copied into the image). It precomputes common word embeddings using `sentence-transformers`, a dependency listed in `requirements.txt`. The `|| echo` fallback means the image build continues even if the precompute step fails; the warning is printed to the build log.


## Startup sequencing with docker-dev-start.sh

`Dockerfile.dev` ends with:

```dockerfile
RUN chmod +x /app/scripts/docker-dev-start.sh
CMD ["/app/scripts/docker-dev-start.sh"]
```

The script `scripts/docker-dev-start.sh` is copied into the image from the repository root (the Dockerfile copies `./scripts/` to `/app/scripts/`). It is marked executable and used as the container's entry command.

The Dockerfile comment above the `CMD` states:

> Start both dev servers with proper health check sequencing


The `docker-compose.override.yml` `app` service has `depends_on: - ollama`, so the Ollama container is expected to be running before the app container starts. The startup script can then start the backend, which connects to `OLLAMA_HOST` (default `http://ollama:11434`).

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

To override default settings locally, create a `.env` file at the repository root. `pydantic-settings` loads it automatically. For example:

```env
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
DEBUG=true
CORS_ORIGINS=["http://localhost:3000"]
```

When using `docker-compose -f docker-compose.override.yml up`, set `OLLAMA_HOST` in your shell to change the app's Ollama endpoint:

```bash
OLLAMA_HOST=http://host.docker.internal:11434 docker-compose -f docker-compose.override.yml up
```

To tune Ollama's request handling for a resource-constrained machine, edit the Ollama service environment in `docker-compose.yml`, or create a `docker-compose.override.yml` entry that overrides the values. The provided production file already contains `OLLAMA_NUM_PARALLEL=2`, `OLLAMA_LOAD_TIMEOUT=300`, `OLLAMA_MAX_QUEUE=10`, and `OLLAMA_MAX_LOADED_MODELS=2`; copy these into the override if you need them during development.

For more details on tests and debugging, see [Testing & Quality Assurance](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922) and [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9). A full field reference is available in [Technical Reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325).