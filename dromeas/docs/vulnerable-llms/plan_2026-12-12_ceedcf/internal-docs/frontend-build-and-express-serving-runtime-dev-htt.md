# Frontend build and serving runtime reference

This page explains how the React/TypeScript frontend is compiled and served at runtime: the Vite dev server on port 3000, the compiled Node/Express entry point `frontend/dist/index.js`, the multi-stage Docker build, and how the browser resolves the FastAPI API base URL in development versus production.

The frontend has two independent build outputs that both land in `frontend/dist` in the container layout:

- **Browser assets**, `npm run build` (`vite build`) in `frontend/package.json`.
- **Node serving entry**, `npm run build:server` (`tsc`), which compiles `frontend/src/index.ts` to `frontend/dist/index.js`, declared as the root package `main` in `package.json`.

The Node server depends on `express` (`^4.18.0`) and `@types/express` in `frontend/package.json`, and is run directly with `node dist/index.js` or transpiled on the fly with `tsx src/index.ts`.

## Runtime topology

The diagram shows the two serving modes: the developer loop (Vite on 3000 plus uvicorn on 5000) and the production container (a single uvicorn process on 5000 serving built assets).

Figure: Dev and production serving topology

```mermaid
graph LR
  subgraph Dev["Development ("Dockerfile.dev")"]
    Vite["Vite dev server :3000"]
    Uvicorn["uvicorn main:app :5000"]
    Vite -->|"absolute URL<br/>localhost:5000"| Uvicorn
  end
  subgraph Prod["Production (Dockerfile)"]
    API["uvicorn main:app :5000"]
    Static["backend/static"]
    API --> Static
  end
  Browser["Browser"] --> Vite
  Browser -->|"relative /api/v1/2025"| API
```

## npm scripts

Root `package.json` wraps every frontend script with `cd frontend && ...`, so you can run them from the repository root or from `frontend/`.

| Root script | Frontend script | Command | Purpose |
| --- | --- | --- | --- |
| `dev` | `dev` | `vite` | Vite dev server with hot module reload on Vite's default port |
| `dev:http` / `dev:watch` | `dev:http` / `dev:watch` | `vite --host 0.0.0.0 --port 3000` | Vite bound to all interfaces on port 3000 (container-friendly) |
| `build` | `build` | `vite build` | Compile browser assets |
| `build:server` | `build:server` | `tsc` | Compile `src/index.ts` to `dist/index.js` |
| `server:dev` | `server:dev` | `tsx src/index.ts` | Run the Express entry from TypeScript without a build step |
| `server:dev:http` | `server:dev:http` | `tsx src/index.ts http 3000` | Same, in HTTP mode on port 3000 |
| `start` | `start` | `node dist/index.js` | Run the compiled Express entry |
| `start:http` | `start:http` | `node dist/index.js http 3000` | Run the compiled Express entry in HTTP mode on port 3000 |
| `preview` | `preview` | `vite preview` | Serve the built assets with Vite's preview server |
| `lint` | `lint` | `eslint src/**/*.{ts,tsx}` | Lint frontend sources |
| `typecheck` | `type-check` | `tsc --noEmit` | Type check without emitting |
| `test:frontend` | `test:run` | `vitest run` | Single-run frontend test suite |

The `start:http` / `server:dev:http` forms pass two positional arguments to the server entry: the literal `http` and the port `3000`. `start` and `server:dev` pass no arguments, so the default mode and port come from `frontend/src/index.ts`, which isn't included in this reference set.

The root `engines` field requires Node.js `>=22.0.0`; the Docker images install Node 22 from the NodeSource `setup_22.x` script, matching that requirement.

## API base URL resolution

Every frontend page that calls the backend resolves its base URL from Vite's compile-time `import.meta.env.DEV` flag. Development builds call the backend at an absolute URL on port 5000, and production builds call a same-origin relative path.

Figure: API base URL resolution in the browser

```mermaid
flowchart TD
  A["Component mounts"] --> B{"import.meta.env.DEV"}
  B -->|"true"| C["apiBase = http://localhost:5000/api/v1/2025"]
  B -->|"false"| D["apiBase = /api/v1/2025"]
  C --> E["axios.get(apiBase + /vulnerabilities)"]
  D --> E
  E --> F{"response.data is an array"}
  F -->|"yes"| G["Render list"]
  F -->|"no"| H["error = Invalid data format"]
  E -->|"request throws"| I["Fallback to 8 built-in vulnerabilities"]
```

### `Sidebar` API base resolution

**Purpose**, Use this reference when a page needs the backend vulnerability list, or when you add a new page that must pick the correct API host in dev and production builds.

**Signature**, The component is the default export of `frontend/src/components/Sidebar.tsx`:

```ts
const Sidebar: () => JSX.Element;
export default Sidebar;
```

The base-URL selection it performs is:

```ts
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.get(`${apiBase}/vulnerabilities`);
```

**Parameters and return**, The component takes no props. It reads `import.meta.env.DEV` (injected by Vite at build time) and issues one `axios.get` to `${apiBase}/vulnerabilities` on mount, storing results in the `vulnerabilities` state as `Vulnerability[]` from `../types`.

**Usage**, This is the production and development call site in `frontend/src/components/Sidebar.tsx`:

```ts
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.get(`${apiBase}/vulnerabilities`);
```

**Edge cases**, If `response.data` is not an array, the component logs `API response is not an array:` and sets `error` to `Invalid data format from API` while keeping the list empty. If the request throws, it sets `error` to `Failed to load vulnerabilities - using offline mode` and populates eight fallback entries (`LLM01_2025` through `LLM10_2025`, subset listed in code: Prompt Injection, Sensitive Information Disclosure, Improper Output Handling, Excessive Agency, System Prompt Leakage, Vector and Embedding Weaknesses, Misinformation, Unbounded Consumption). Both paths clear `loading` in the `finally` block.

> [!NOTE]
> `import.meta.env.DEV` is false in `vite build` output and in `vite preview`, so built assets always use the relative `/api/v1/2025` path. In development the browser makes a cross-origin request from port 3000 to port 5000, which the FastAPI CORS configuration must allow; see [Frontend API Client and Error Handling Reference](doc:6439e93a-e505-43e0-801b-05f6668e2186) for the client-side integration details.

## Ports and environment variables

| Port | Process | Where it's declared |
| --- | --- | --- |
| `3000` | Vite dev server, or Express server in HTTP mode | `dev:http`, `start:http`, `docker-compose.override.yml` (`3000:3000`), `Dockerfile.dev` (`EXPOSE 5000 3000`), `Dockerfile` development stage |
| `5000` | FastAPI backend via `uvicorn main:app --host 0.0.0.0 --port 5000` | `docker-compose.override.yml` (`5000:5000`), production `Dockerfile` (`EXPOSE 5000`), `backend/dev_server.py` |

| Variable | Value | Source | Effect |
| --- | --- | --- | --- |
| `NODE_ENV` | `development` | `Dockerfile.dev`, `Dockerfile` development stage, `docker-compose.override.yml` | Marks the container as a development runtime |
| `ENVIRONMENT` | `development` | Same files, plus `backend/dev_server.py` (`os.environ['ENVIRONMENT'] = 'development'`) | Selects backend development behavior |
| `PYTHONPATH` | `/app:/app/backend` | `Dockerfile` development stage and `Dockerfile.dev` (also production stage) | Lets `main:app` and `backend/scripts/*` resolve |
| `OLLAMA_HOST` | `${OLLAMA_HOST:-http://ollama:11434}` | `docker-compose.override.yml` | Points the backend at the Ollama service |

## Multi-stage docker build

`Dockerfile` defines three stages. `Dockerfile.dev` is the single-stage alternative used by the Compose override for development.

Figure: Docker build stages in Dockerfile

```mermaid
graph TD
  B["builder ("python:3.11-slim + Node 22")"] --> D["development stage"]
  B --> P["production ("python:3.11-slim")"]
  B --> X["npm ci + npm run build"]
  D --> Y["CMD docker-dev-start.sh"]
  P --> Z["COPY frontend/build to backend/static"]
  Z --> W["CMD uvicorn main:app :5000"]
```

1. **builder**, Starts from `python:3.11-slim`, adds Node.js 22 via NodeSource, installs `requirements.txt`, copies `backend/` and `scripts/`, runs `python backend/scripts/precompute_common_word_embeddings.py` to warm the embeddings cache, then copies `frontend/package*.json` and runs `npm ci` and `npm run build` inside `/app/frontend`.
2. **development**, `FROM builder`, adds `watchdog`, sets `PYTHONPATH=/app:/app/backend`, `ENVIRONMENT=development`, `NODE_ENV=development`, exposes `5000` and `3000`, and starts `/app/scripts/docker-dev-start.sh` (made executable with `chmod +x`).
3. **production**, A clean `python:3.11-slim` that copies `/usr/local` (Python packages) and `/app/backend` from the builder, creates `backend/static`, copies the built frontend into it, sets `PYTHONPATH`, exposes only `5000`, and starts `uvicorn main:app --host 0.0.0.0 --port 5000` from `/app/backend`.

`Dockerfile.dev` performs the same Node 22 and dependency installation in one stage, but runs `npm install` (not `npm ci`) and tolerates a precompute failure with `RUN python backend/scripts/precompute_common_word_embeddings.py || echo "⚠️ Precompute cache step failed"`.

> [!IMPORTANT]
> The build and compose files reference the compiled asset directory as `/app/frontend/build`: the production stage runs `COPY --from=builder /app/frontend/build /app/backend/static/`, and `docker-compose.override.yml` mounts an anonymous volume at `/app/frontend/build`. The local build script is `vite build`, and the Vite output directory setting lives in a Vite configuration file that isn't part of this reference set, check it before changing where assets are emitted.

## Compose development override

`docker-compose.override.yml` builds the `app` service from `Dockerfile.dev` and wires the two-port development runtime:

```yaml
app:
  build:
    context: .
    dockerfile: Dockerfile.dev
  ports:
    - "5000:5000"
    - "3000:3000"
  depends_on:
    - ollama
  environment:
    OLLAMA_HOST: ${OLLAMA_HOST:-http://ollama:11434}
    ENVIRONMENT: development
    NODE_ENV: development
  volumes:
    - ./content:/app/content
    - ./backend:/app/backend
    - ./frontend:/app/frontend
    - /app/frontend/node_modules
    - /app/frontend/build
```

The bind mounts on `./backend` and `./frontend` make source edits visible inside the container, while the two anonymous volumes shield the image's `node_modules` and compiled assets from the host directories. Start it with the root script `npm run dev:docker`, which runs `docker-compose -f docker-compose.override.yml up --build`.

## Backend development server

`backend/dev_server.py` is the standalone entry for running the API tier outside Docker. It prepends the backend directory to `sys.path`, forces `ENVIRONMENT=development`, runs `backend/scripts/precompute_common_word_embeddings.py` (printing `⚠️ Precompute script failed:` on a non-zero exit instead of aborting), then starts:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 5000 --reload
```

Port 5000 and `--host 0.0.0.0` here are what make the Vite dev-server base URL `http://localhost:5000/api/v1/2025` reachable from the browser.

## Related

- [Frontend API Client and Error Handling Reference](doc:6439e93a-e505-43e0-801b-05f6668e2186)
- [Scripts, Configuration and Environment Variables](doc:213fdc7b-e003-4b03-b643-b451164601d8)
- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec)
- [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003)
- [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9)
- [How to Add a New Frontend Demo Page](doc:a53215cb-3863-4b6a-8016-d2ff22aeb3dd)