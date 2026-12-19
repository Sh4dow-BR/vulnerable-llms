# Troubleshooting and debugging

This guide covers failure modes you can reproduce with the root scripts, the `Dockerfile`, and the frontend configuration in this repository. Use it to diagnose build, dependency, startup, runtime, and test failures.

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
C --> G["vite build -> build/"]
D --> H["Vite dev on 3000"]
E --> I["compose override up"]
F --> J[pytest]
F --> K[eslint]
F --> L["tsc --noEmit"]
F --> M["vitest run"]
```

## Build and dependency failures

### Node version is too old

The root `package.json` declares `engines.node: ">=22.0.0"`. Vite 5 (`vite: ^5.0.0`) and Vitest 3 (`vitest: ^3.1.4`) run in the frontend. Check the installed version:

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

The `Dockerfile` builder stage copies `frontend/package*.json` and then runs `npm ci`:

```
COPY frontend/package*.json frontend/
WORKDIR /app/frontend
RUN npm ci
```

`npm ci` requires a `frontend/package-lock.json` that matches `package.json`. If the lockfile is missing or out of date, generate it locally with `npm install` and commit it before building the image.

### Docker image build fails during python precompute

The `Dockerfile` builder stage installs `requirements.txt` and then runs:

```
python backend/scripts/precompute_common_word_embeddings.py
```

If the image build stops at this step, run the script locally in the same Python version used by the builder (`python:3.11-slim`) so you can see the full traceback. Confirm that `pip install --no-cache-dir -r requirements.txt` completed in the builder stage, because the script depends on those packages, including `sentence-transformers>=2.7.0`.

Rebuild with either:

```
docker-compose build
```

or:

```
npm run build:docker
```

### Frontend TypeScript server build fails

`npm run build` doesn't run `tsc`; it only runs `vite build`. To compile the Express-based server in `frontend/src/index.ts`, run:

```
npm run build:server
```

This runs `tsc` from `frontend/` and writes output to `dist/`, as configured by `frontend/tsconfig.json`:

- `"outDir": "./dist"`
- `"rootDir": "./src"`
- `"include": ["src/**/*"]`

If this command reports missing inputs or module errors, verify that `src/index.ts` exists and that `npm run install:frontend` completed.

### `npm run start` fails because `dist/index.js` is missing

The root `start` script runs:

```
cd frontend && node dist/index.js
```

The `dist/` directory is produced by `npm run build:server`, not by `npm run build`. Run `npm run build:server` before `npm run start` or `npm run start:http`.

## Development runtime failures

### Browser cannot reach the backend API

The Vite dev server proxies `/api` requests to `http://localhost:5000`. This proxy is defined in `frontend/vite.config.ts`:

```ts
proxy: {
  '/api': {
    target: 'http://localhost:5000',
    changeOrigin: true,
    secure: false
  }
}
```

If the frontend loads but API calls fail, confirm that the backend is listening on port 5000. From the `backend/` directory, run:

```
uvicorn main:app --host 0.0.0.0 --port 5000
```

The production `Dockerfile` uses the same host, port, and application path.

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

The proxy target is fixed in `frontend/vite.config.ts`. For the proxy to work, the process running Vite must be able to reach the backend at `localhost:5000`. If the backend runs in a container and Vite runs on the host, publish port 5000 from the container to the host.

### Vite dev server isn't reachable from another machine or container

`frontend/vite.config.ts` already sets the dev server host and port:

```ts
server: {
  host: '0.0.0.0',
  port: 3000
}
```

The root `dev:http` script also passes these values explicitly:

```
vite --host 0.0.0.0 --port 3000
```

If you can't reach the dev server from another machine or container, check that port 3000 is published or forwarded, and check local firewall rules. The same configuration sets `hmr.host` to `0.0.0.0` and `hmr.port` to `3000`, so browser hot-reload connections also need port 3000 to be reachable.

### File changes aren't detected in a container

`frontend/vite.config.ts` enables polling for file watching:

```ts
watch: {
  usePolling: true,
  interval: 500,
  ignored: ['!**/node_modules/**']
}
```

If hot reload doesn't react to edits, confirm that the container sees the changed files through its bind mount or copied volume. If polling is still too slow or too aggressive, adjust `interval` in `frontend/vite.config.ts`.

## Docker startup failures

### Production container doesn't accept connections on port 5000

The production stage of the `Dockerfile` exposes port 5000 and defines:

```
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5000"]
```

It also sets the working directory to `/app/backend` and sets:

```
ENV PYTHONPATH=/app:/app/backend
```

If the server doesn't respond, verify that the container runtime mapped port 5000 to the host. Also verify that `main:app` imports correctly from `/app/backend`; `PYTHONPATH` makes modules under both `/app` and `/app/backend` importable, but an import error in `main.py` still stops `uvicorn` at startup. Check the container logs for the traceback.

### Development container exits immediately after start

The `development` stage runs `/app/scripts/docker-dev-start.sh` as its `CMD` and installs `watchdog` during the image build:

```
RUN pip install --no-cache-dir watchdog
ENV PYTHONPATH=/app:/app/backend
ENV ENVIRONMENT=development
ENV NODE_ENV=development
EXPOSE 5000 3000
RUN chmod +x /app/scripts/docker-dev-start.sh
CMD ["/app/scripts/docker-dev-start.sh"]
```

The root `dev:docker` script starts the development compose configuration:

```
docker-compose -f docker-compose.override.yml up --build
```

If the container exits, inspect its logs with `docker logs <container>` and confirm that the compose build completed before startup.

### Static assets aren't present in the production container

The production stage copies the Vite build output into `backend/static/`:

```
RUN mkdir -p backend/static
COPY --from=builder /app/frontend/build /app/backend/static/
```

If the frontend loads but returns a blank page or 404 for assets, verify that `npm run build` succeeded in the builder stage and that `frontend/build` exists there. `frontend/vite.config.ts` sets `build.outDir: 'build'`, so the source directory for the copy is `/app/frontend/build`. Rebuild with `npm run build:docker` or clear the Docker build cache if stale files remain.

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

The backend tests use packages pinned in `requirements.txt`, including `fastapi==0.104.1`, `pytest>=7.0.0`, `chromadb==0.4.18`, and `httpx<0.24`. If imports or test collection fail, verify that you're using Python 3.11, which is the version in the `Dockerfile` builder stage (`python:3.11-slim`).

### Frontend test run fails

`npm run test:frontend` runs:

```
cd frontend && npm run test:run
```

The frontend script is `vitest run`. If tests can't start, install dependencies with `npm run install:frontend` and check that Node meets `engines.node: ">=22.0.0"` in the root `package.json`.

### `npm test` appears to hang

The root `test` script runs:

```
cd frontend && vitest
```

Without `run`, Vitest stays in watch mode and waits for file changes. Use `npm run test:frontend` or `npm run test:all` for a one-shot run.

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

- `"strict": false`
- `"noImplicitAny": false`
- `"noUnusedLocals": false`
- `"noUnusedParameters": false`

These settings limit which type errors are reported, so a passing typecheck doesn't guarantee strict type safety. Use the reported line numbers to investigate the errors the compiler emits.

## Configuration pitfalls

### Build output is `build/`, not `dist/`

`frontend/vite.config.ts` specifies:

```ts
build: {
  outDir: 'build'
}
```

After `npm run build`, the frontend assets are in `frontend/build/`. The `Dockerfile` production stage copies this directory into `backend/static/`. The root `package.json` also points `main` at `frontend/dist/index.js`, which comes from `npm run build:server`. If a deployment or script expects `dist/` for frontend assets, run `npm run build:server` for the compiled TypeScript server output or adjust `build.outDir`.

### Frontend package scripts use ESM

`frontend/package.json` sets `"type": "module"`. Scripts that run compiled output use `node dist/index.js`, and the Express server source is `frontend/src/index.ts` (run with `tsx src/index.ts` in `server:dev`). If you add a CommonJS file that uses `require`, either rename it with a `.cjs` extension or use ESM imports instead.

### Development proxy target is fixed to localhost:5000

The Vite proxy block in `frontend/vite.config.ts` targets:

```
http://localhost:5000
```

If the backend runs on a different host, update the proxy target in `frontend/vite.config.ts`. The proxy only affects the Vite dev server. In the production image, `uvicorn` serves the FastAPI app on port 5000 and the built frontend assets are copied into `backend/static/`.

## Runtime checklist

Use this ordered list when a running instance misbehaves:

1. Confirm Node and Python versions with `node --version` and `python --version`.
2. Check that `npm run install:frontend` and `npm run install:backend` completed without errors.
3. Start the backend on port 5000 before starting the Vite dev server.
4. Run `npm run dev:http` or `npm run dev` to start the frontend on port 3000.
5. Inspect browser developer tools for failed requests to `/api` and check the proxy response from `http://localhost:5000`.
6. For Docker, run `docker ps` to confirm containers are running and ports 5000 (and 3000 for development) are mapped.
7. For production frontend issues, verify `backend/static/` contains the files from `frontend/build`.

Figure: Common failure diagnosis sequence

```mermaid
graph TD
A[App not working] --> B[Version check]
B -->|Node below 22| C[Upgrade Node]
B -->|OK| D["Deps installed?"]
D -->|no| E["npm run install:frontend"]
D -->|yes| F["Backend on 5000?"]
F -->|no| G["Start uvicorn"]
F -->|yes| H["Dev server exposed?"]
H -->|no| I["Check port 3000 mapping"]
H -->|yes| J["Check browser network"]
J --> K["Inspect proxy response"]
```

After resolving a startup or build failure, use the following pages to verify configuration and run the full test suite:

- [Getting Started](doc:4006e3bb-0f38-4161-aac0-ae84e22ef003) for installation prerequisites and first run steps.
- [Development & Configuration](doc:213fdc7b-e003-4b03-b643-b451164601d8) for script and environment variable reference.
- [Testing & Quality Assurance](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922) for running the complete test suite.
- [Architecture & Design](doc:c903aff6-fa65-413e-8631-4e962084c3ec) for how the frontend, backend, and Docker tiers connect.