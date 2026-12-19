# Prerequisites, installation and first run

Set up the Vulnerable LLMs lab on an isolated machine, start the stack, and verify a working demo. The application intentionally includes exploitable LLM endpoints, so keep it off production networks and only run it in environments you control.

> [!WARNING]
> The application is deliberately vulnerable. Run it only on isolated or authorized networks, and never expose its ports to untrusted traffic.

## Prerequisites

Install these before choosing a setup flow:

- Docker and Docker Compose, for the Docker flow
- Node.js 22+ and npm, for the local development flow
- Python 3.11+, for the Python backend and tests
- At least 8GB of available RAM, for Ollama and the `llama3.2:1b` and `qwen3:0.6b` models

The root `package.json` also declares an engine requirement of `node >=22.0.0`.

## Setup options

Choose the Docker flow if you want the full stack with Ollama included. Choose local development when you want hot reload and direct control over the Python backend.

Figure: Full stack container topology for the Docker flow

```mermaid
graph TD
    Host["Host machine"]
    App["App (frontend + backend)"]
    Ollama["Ollama (port 11434)"]
    Host -->|"localhost:3000"| App
    Host -->|"localhost:5000"| App
    Host -->|"localhost:11434"| Ollama
    App -->|"OLLAMA_HOST<br/>http://ollama:11434"| Ollama
```

The exposed ports are:

- `3000`: React frontend
- `5000`: FastAPI backend
- `11434`: Ollama LLM service

## Option 1: Docker flow

This option runs frontend, backend, and Ollama together with a single command.

1. Clone the repository and enter it:
   ```bash
   git clone https://github.com/AImaginationLab/vulnerable-llms.git
   cd vulnerable-llms
   ```
2. Start the full stack:
   ```bash
   docker-compose -f docker-compose.override.yml up
   ```
3. Wait for startup to complete. The backend health check passes in about 7 seconds, and RAG/ML components continue loading asynchronously in the background for roughly 10 more seconds.
4. On first start, the backend pulls the configured Ollama models (`llama3.2:1b` and `qwen3:0.6b`, roughly 1.5GB total). Don't run demos until the pull finishes.

`docker-compose.override.yml` defines two services:

- `ollama`, using `ollama/ollama`, with a persistent `ollama_data` volume mounted at `/root/.ollama`, port `11434`, and `OLLAMA_KEEP_ALIVE=24h`
- `app`, built from `Dockerfile.dev`, exposing ports `5000` and `3000`, mounting `./content`, `./backend`, and `./frontend`, and setting `OLLAMA_HOST` to `http://ollama:11434` by default

The `app` service also declares anonymous volumes for `/app/frontend/node_modules` and `/app/frontend/build`, and sets `ENVIRONMENT` and `NODE_ENV` to `development`. It also mounts `./scripts` into the image during the build so the startup script at `/app/scripts/docker-dev-start.sh` is present.

The `app` container runs `/app/scripts/docker-dev-start.sh`, which sequences backend health checks before starting the frontend. For Docker startup failure cases and the model pull settings, see [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9).

## Option 2: Local development flow

Use this flow for hot reload and a directly managed Python backend.

1. Install root dependencies:
   ```bash
   npm ci
   ```
2. Install frontend dependencies:
   ```bash
   npm run install:frontend
   ```
   This maps to `cd frontend && npm install`.
3. Install backend Python dependencies:
   ```bash
   npm run install:backend
   ```
   This maps to:
   ```bash
   pip install --upgrade pip && pip install -r requirements.txt
   ```
4. Start the React development server:
   ```bash
   npm run dev
   ```
   This maps to `cd frontend && npm run dev` and serves the UI on port `3000`.
5. In a separate terminal, start the Python backend:
   ```bash
   cd backend && python main.py
   ```
6. Ensure Ollama is available. The Docker override file provides a standalone Ollama service, or use an Ollama installation reachable on your configured host through `OLLAMA_HOST`.

> [!NOTE]
> The README also shows a virtual environment route: create a Python 3.11 venv, activate it, install `requirements.txt`, then run `cd backend && python main.py`. The `install:backend` script installs the same requirements through `pip`.

The root scripts referenced above are defined in `package.json`. For the full list of development, build, lint, and test scripts, see [Scripts, Configuration and Environment Variables](doc:213fdc7b-e003-4b03-b643-b451164601d8). For the Express serving runtime used by `server:dev` and `start:http`, see [Frontend Build and Express Serving Runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159).

## Pull ollama models and verify readiness

On Docker startup the models are pulled automatically. For local development, or when you see an `LLM backend unavailable` error, pull the models explicitly.

Pull the demo model:
```bash
docker compose exec ollama ollama pull llama3.2:1b
```

Check backend readiness:
```text
GET http://localhost:5000/health/ready
```

The readiness response includes a `models_ready` field. Wait until `models_ready: true` before starting a demo.

Default model selection uses configured model names. To use different models, set `OLLAMA_MODEL` and `OLLAMA_TOOL_MODEL`; set `OLLAMA_AUTO_PULL=false` to skip the automatic pull on startup. For the full Ollama and embedding cache setup, see [LLM Runtime and Model Provisioning](doc:36b9b554-5934-4fbb-ab15-dc05017c1a34).

Figure: First-run readiness sequence

```mermaid
sequenceDiagram
    participant You
    participant Stack as Compose stack
    participant Backend as Backend (5000)
    participant Ollama as Ollama (11434)
    You->>Stack: docker-compose up
    Backend->>Ollama: Pull llama3.2:1b and qwen3:0.6b
    You->>Backend: GET /health/ready
    Backend-->>You: models_ready: false (still pulling)
    You->>Backend: GET /health/ready
    Backend-->>You: models_ready: true
    You->>Stack: Open http://localhost:3000
```

## First-run smoke check

After the stack is running and the models are ready, verify a complete demo path.

1. Open the UI at `http://localhost:3000`.
2. Confirm the sidebar shows the vulnerability list.
3. Open one vulnerability, such as **Prompt Injection (LLM01)**.
4. Submit the demo input and confirm the UI displays a model response without an unavailable-backend error.

The available demos cover the OWASP LLM Top 10 2025 categories, including:

- Prompt Injection (`LLM01`)
- Indirect Prompt Injection (`LLM01-RAG`)
- Sensitive Information Disclosure (`LLM02`)
- Insecure Output Handling (`LLM05`)
- Excessive Agency (`LLM06`)
- System Prompt Leakage (`LLM07`)
- Vector/Embedding Attacks (`LLM08`)
- Misinformation (`LLM09`)
- Resource Exhaustion (`LLM10`)

Expected endpoints for the smoke check are:

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:5000`
- Ollama LLM service: `http://localhost:11434`

## Security boundaries for first use

The application is designed to demonstrate real vulnerabilities and runs entirely offline. Use it only for education and authorized security testing, and follow responsible disclosure practices. Restrict access to the three exposed ports to your local machine or an isolated lab network.

For common startup errors such as ChromaDB compilation failures on macOS, model pull delays, and port conflicts, see [Troubleshooting & Debugging](doc:16dceba0-d7ac-453d-aa5a-fd8525f26fd9). For repository layout and contribution workflow, see [Contributing Guide](doc:9fdf762c-05db-4f40-986c-f06953fc6fe9). To validate your setup with the test suites, see [Testing Strategy and Running Tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922).