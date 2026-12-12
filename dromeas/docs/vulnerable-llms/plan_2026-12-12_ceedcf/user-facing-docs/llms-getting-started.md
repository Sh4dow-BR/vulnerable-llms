# Getting started with vulnerable LLMs

Vulnerable LLMs is a hands-on AI security lab that runs on your own computer. It teaches you how AI language models can be attacked by letting you try realistic attack demos in a safe, isolated place. You type prompts, the AI answers, and the app explains what happened, why it succeeded, and what an attacker could do with it.

You can run the app two ways:

- **Docker** (recommended), one command starts everything
- **Local install**, useful if you want to change code or run tests

Figure: Quick start options at a glance

```mermaid
graph LR
    A[Start here] --> B{Install style}
    B -->|Fewest steps| C[Docker path]
    B -->|Edit code or run tests| D[Local path]
    C --> E[Open the app]
    D --> E
    E --> F[Model download finishes]
    F --> G[Vulnerability demos]
```

## Prerequisites

Before you begin, make sure you have:

- **Docker** (such as Docker Desktop) with Docker Compose, or Node.js and Python for the local path
- **Node.js 22 or newer** if you plan to run the app locally
- **Python 3.11 or newer** for the local backend
- **At least 8 GB of available memory** for the AI model service
- About **1.5 GB of disk space** for the AI models that download automatically

The app runs everything on your computer. It downloads two AI models, `llama3.2:1b` and `qwen3:0.6b`, the first time it starts.

## Local installation

Choose this path if you want to change the app, run tests, or work without Docker. You need both a browser-based frontend and the backend running.

1. Install the frontend and backend dependencies:
   ```bash
   npm ci
   npm run install:frontend
   npm run install:backend
   ```

2. Start the browser app with live reload:
   ```bash
   npm run dev
   ```

3. In a separate terminal, start the backend:
   ```bash
   cd backend && python main.py
   ```

4. Open `http://localhost:3000` in your browser.

For the local path to run demos, the Ollama AI service must also be running and reachable. When it is not running, the demos start but the AI cannot answer until the service is available.

Figure: What is running when you launch the app

```mermaid
graph TD
    A[Your browser] --> B[Learning app]
    B --> C[Ollama AI service]
    C --> D["llama3.2 1b"]
    C --> E["qwen3 0.6b"]
```

The AI models are downloaded automatically unless you turn off automatic download in the app settings.

## What you can do

After the app opens, use the left-hand navigation to reach the vulnerability demos. Each demo is an interactive scenario with its own prompt box, example prompt suggestions, and explanation content.

You can explore demo scenarios for:

- **Prompt Injection**, bypass instructions and security controls
- **Indirect Prompt Injection**, poison external data used by the AI
- **Sensitive Information Disclosure**, extract data the model should not reveal
- **Insecure Output Handling**, generate harmful payloads through model output
- **Excessive Agency**, discover and exploit over-privileged tool access
- **System Prompt Leakage**, extract hidden instructions
- **Vector and Embedding**, reverse-engineer embeddings to recover source text
- **Misinformation**, generate false but convincing content
- **Resource Exhaustion**, place heavy computing demands on the model

There is also an **Auto Attack** page for automated attack generation.

Figure: Navigating from the home page to a demo

```mermaid
graph LR
    A[Home page] --> B[Sidebar navigation]
    B --> C[Prompt Injection]
    B --> D[Sensitive Information Disclosure]
    B --> E[Insecure Output Handling]
    B --> F[Excessive Agency]
    B --> G[System Prompt Leakage]
    B --> H[Vector and Embedding]
    B --> I[Misinformation]
    B --> J[Resource Exhaustion]
    C --> K[Run prompt]
    D --> K
    E --> K
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L[Read "why it happened"]
```

## Check that the models are ready

The app launches quickly, but the AI models may still be downloading in the background. If a demo shows a **backend unavailable** message, the model is probably not ready yet.

The clearest ready signal is the health ready page. Open `http://localhost:5000/health/ready` and look for a status that indicates models are ready. Wait a few minutes and check again if download is still in progress.

> [!NOTE]
> On a slower machine, the AI models may take several minutes to load. Startup continues while they load in the background, so you do not need to restart anything.

Figure: Deciding whether you can run a demo yet

```mermaid
graph TD
    A[Open a demo] --> B{"AI answer appears?"}
    B -->|Yes| C["Read prompt, response, and explanation"]
    B -->|No, backend unavailable| D[Open health ready page]
    D --> E{"Models ready?"}
    E -->|Not yet| F[Wait a few minutes]
    F --> D
    E -->|Yes| G[Return to demo]
    G --> B
```

## Running tests

You can run the full test suite from the project folder:

```bash
npm run test:all
```

To run test groups separately:

```bash
npm run test:backend
npm run test:frontend
npm run lint
npm run typecheck
```

Backend tests require the Python dependencies to be installed. Activate your Python environment and run `pip install -r requirements.txt` first.

## Troubleshooting

### Docker fails to start

Make sure Docker can use at least 8 GB of memory. On some systems, model loading takes longer but does not block startup.

### "Backend unavailable" or model errors

The model is probably still downloading. Wait for the automatic download to finish, or use `docker compose exec ollama ollama pull llama3.2:1b` if the automatic pull is disabled.

To use different models, change the `OLLAMA_MODEL` and `OLLAMA_TOOL_MODEL` settings. To skip the automatic download, set `OLLAMA_AUTO_PULL=false`.

### Python package errors on macOS

If local installation fails while compiling Python packages on an Apple Silicon Mac, set the SDK path and retry:

```bash
export SDKROOT=$(xcrun --show-sdk-path)
export CPLUS_INCLUDE_PATH="$SDKROOT/usr/include/c++/v1:$SDKROOT/usr/include"
pip install -r requirements.txt
```

## Safety note

> [!WARNING]
> This app is intentionally vulnerable for learning. Use it only in an isolated environment you control, and never put real data or real services into a demo.
