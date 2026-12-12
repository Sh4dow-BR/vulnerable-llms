# Troubleshooting and debugging

This guide covers failure modes you can reproduce with the root scripts, Dockerfile, and frontend configuration in this repository. Use it to diagnose build, dependency, startup, runtime, and test failures.

## Diagnostic workflow

Start from the command that failed. The root `package.json` scripts delegate most frontend commands to `frontend/`, while backend tests run directly with `pytest`.

Figure: Troubleshooting entry points from root scripts

```mermaid
graph TD
A[Failure report] --> B{"Which command?"}
B -->|build| C[npm run build]
B -->|start dev| D["npm run dev:http"]
B -->|start Docker dev| E["npm run dev:docker"]
B -->|test| F["npm run test:all"]
C --> G[vite build -> build/]
D --> H[Vite dev on 3000]
E --> I[compose override up]
F --> J[pytest]
F --> K[eslint]
F --> L[tsc --noEmit]
F --> M[vitest run]
```

## Build and dependency failures

### Node version is too old

The root `package.json` declares `engines.node: ">=22.0.0"`. Vite 5 and Vitest 3 run in the frontend. Check the installed version:

```
node --version
```

If the result is Node 20 or earlier, install Node 22 or use a version manager. Then run `npm run install:frontend` before rebuilding.

### Missing frontend dependencies or lockfile

`npm run build` from the root executes:

```
cd frontend && npm run build
```

The frontend script is `vite build`. Vite requires `frontend/node_modules`. Install dependencies with:

```
npm run install:frontend
```

The Dockerfile builder uses `npm ci` after copying `frontend/package*.json`. `npm ci` fails when `frontend/package-lock.json` is missing or out of date. Regenerate it locally with `npm install` and commit the lockfile before building the image.

### Docker image build fails during python precompute

The Dockerfile builder stage runs:

```
python backend/scripts/precompute_common_word_embeddings.py
```

This executes after `requirements.txt` is installed. The environment includes `sentence-transformers>=2.7.0`. If the image build stops at this step, check network access and available disk space, because model weights may be downloaded during precompute.

Rebuild with either:

```
docker-compose build
```

or:

```
npm run build:docker
```

### Frontend TypeScript server build fails

`npm run build` does not run `tsc`; it only runs `vite build`. To compile the Express-based server in `frontend/src/index.ts`, run:

```
npm run build:server
```

This runs `tsc` from `frontend/` and writes output to `dist/`, as configured by `frontend/tsconfig.json`:

- `outDir: "./dist"`
- `rootDir: "./src"`

If this command reports missing inputs or module errors, verify that `src/index.ts` exists and that `npm run install:frontend` completed.

## Development runtime failures

### Browser cannot reach the backend API

The Vite dev server proxies `/api` requests to `http://localhost:5000`. This proxy is defined in `frontend/vite.config.ts`. If the frontend loads but API calls fail, confirm that the backend is listening on port 5000. From the backend directory, run:

```
uvicorn main:app --host 0.0.0.0 --port 5000
```

The production Dockerfile uses the same host, port, and application path.

Figure: Vite dev server proxying API requests

```mermaid
sequenceDiagram
participant Browser
participant Vite as "Vite:3000"
participant Backend as "FastAPI:5000"
Browser->>Vite: GET /
Vite-->>Browser: React page
Browser->>Vite: GET /api/...
Vite->>Backend: proxy to http://localhost:5000
Backend-->>Vite: response
Vite-->>Browser: response
```

If the backend is running in a container and Vite runs on the host, the backend container must publish port 5000 to the host for the proxy to connect.

### Vite dev server is not reachable from other machines

`npm run dev` starts Vite without setting `--host`. The root `dev:http` script uses:

```
vite --host 0.0.0.0 --port 3000
```

Use `npm run dev:http` when you need to access the dev server from another machine or from inside a container.

## Docker startup failures

### Production container does not accept connections on port 5000

The production Dockerfile exposes port 5000 and defines:

```
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]
```

If the server does not respond, verify that the container runtime mapped port 5000 to the host. Also verify that `main:app` imports correctly from the container working directory `/app/backend`. The Dockerfile sets:

```
ENV PYTHONPATH=/app:/app/backend
```

This makes modules under both `/app` and `/app/backend` importable.

### Development container exits immediately after start

The development stage runs `/app/scripts/docker-dev-start.sh` as its `CMD` and installs `watchdog` during the image build. The root `dev:docker` script starts the development compose configuration:

```
docker-compose -f docker-compose.override.yml up --build
```

If the container exits, inspect its logs with `docker logs <container>` and verify that the compose build completed before startup.

## Test failures

### Backend test run fails

`npm run test:backend` runs `pytest` from the repository root. Before running tests, install Python dependencies:

```
npm run install:backend
```

This command runs:

```
pip install --upgrade pip && pip install -r requirements.txt
```

The backend tests use pinned packages from `requirements.txt`, including `fastapi`, `pytest`, `chromadb`, and `httpx<0.24`. If imports or test collection fail, verify that you are using the same Python version as the Dockerfile builder, which is `python:3.11-slim`.

### Frontend test run fails

`npm run test:frontend` runs:

```
cd frontend && npm run test:run
```

The frontend script is `vitest run`. If tests cannot start, install dependencies with `npm run install:frontend` and check that Node meets the `engines.node` requirement in `frontend/package.json`.

### `test:all` stops after the first failing phase

The root `test:all` script is:

```
npm run test:backend && npm run lint && npm run typecheck && npm run test:frontend
```

The `&&` operators stop execution at the first non-zero exit code. Fix the current phase, rerun that phase directly, and then rerun `npm run test:all`.

### Lint or typecheck reports errors

- `npm run lint` runs `eslint src/**/*.{ts,tsx}` from `frontend/`.
- `npm run typecheck` runs `tsc --noEmit` from `frontend/`.

To apply automatic ESLint fixes, run from `frontend/`:

```
npm run lint:fix
```

The TypeScript configuration in `frontend/tsconfig.json` sets:

- `strict: false`
- `noImplicitAny: false`
- `noUnusedLocals: false`
- `noUnusedParameters: false`

These settings limit which type errors are reported, so a passing typecheck does not guarantee strict type safety. Use the reported line numbers to investigate only the errors the compiler emits.

## Configuration pitfalls

### Build output is `build/`, not `dist/`

`frontend/vite.config.ts` specifies:

```
build: {
  outDir: 'build'
}
```

After `npm run build`, the frontend assets are in `frontend/build/`. The Dockerfile production stage copies this directory into `backend/static/`. If a deployment or script expects `dist/`, run `npm run build:server` for the compiled TypeScript server output or adjust the target directory.

### Development proxy target is fixed to localhost:5000

The Vite proxy block in `frontend/vite.config.ts` targets:

```
http://localhost:5000
```

If the backend runs on a different host, update the proxy target in `frontend/vite.config.ts`. The proxy only affects the Vite dev server; production traffic is served from the same port 5000 as the FastAPI app.

### Static assets are not present in the production container

The production stage copies the Vite build output into `backend/static/`:

```
RUN mkdir -p backend/static
COPY --from=builder /app/frontend/build /app/backend/static/
```

If the frontend loads but returns a blank page or 404 for assets, verify that `npm run build` succeeded in the builder stage and that `backend/static/` exists in the final image. Rebuild with `npm run build:docker` or clear the Docker build cache if stale files remain.

## Runtime checklist

Use this ordered list when a running instance misbehaves:

1. Confirm Node and Python versions with `node --version` and `python --version`.
2. Check that `npm run install:frontend` and `npm run install:backend` completed without errors.
3. Start the backend on port 5000 before starting the Vite dev server.
4. Run `npm run dev:http` to expose the frontend on `0.0.0.0:3000`.
5. Inspect browser developer tools for proxy errors to `http://localhost:5000`.
6. For Docker, run `docker ps` to confirm containers are running and ports are mapped.

Figure: Common failure diagnosis sequence

```mermaid
graph TD
A[App not working] --> B[Version check]
B -->|Node < 22| C[Upgrade Node]
B -->|OK| D["Deps installed?"]
D -->|no| E["npm run install:frontend"]
D -->|yes| F["Backend on 5000?"]
F -->|no| G[start uvicorn]
F -->|yes| H["Dev server exposed?"]
H -->|no| I["npm run dev:http"]
H -->|yes| J[Check browser network]
J --> K[Inspect proxy response]
```


After resolving a startup or build failure, use the following pages to verify configuration and run the full test suite:

- [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003) for installation prerequisites and first run steps.
- [Development & Configuration](doc:213fdc7b-e003-4b03-b643-b451164601d8) for script and environment variable reference.
- [Testing & Quality Assurance](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922) for running the complete test suite.
- [Architecture & Design](doc:c903aff6-fa65-413e-8631-4e962084c3ec) for how the frontend, backend, and Docker tiers connect.