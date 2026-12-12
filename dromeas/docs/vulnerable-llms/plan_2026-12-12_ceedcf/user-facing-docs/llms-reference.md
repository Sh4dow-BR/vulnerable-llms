# Vulnerable LLMs: reference documentation

Welcome to Vulnerable LLMs, an interactive learning lab for AI security. This reference guide explains what the platform offers, how to get it running, what you can do on each page, and how to interpret the service status.

## Overview

Vulnerable LLMs is a hands-on training environment that demonstrates real security weaknesses in large language models (LLMs). It is built around the OWASP Top 10 for LLM Applications 2025 and lets you safely experiment with attacks against live but contained AI models.

The platform runs entirely on your own hardware. It includes:

- Interactive demonstrations with real LLM responses
- Indirect prompt injection scenarios that poison data retrieved from external sources
- Detailed breakdowns of how attacks work
- Automated attack generation
- Offline operation once installed

> [!WARNING]
> This application is intentionally vulnerable and is designed for education only. Run it only in an isolated environment you control, and never deploy it to production.

## What you can learn

The platform covers ten core LLM security topics plus an automated attack workflow. The following diagram shows how the learning areas are organized.

Figure: Learning areas in Vulnerable LLMs

```mermaid
graph LR
    Home["Home"] --> Demo1["Prompt Injection"]
    Home --> Demo2["Sensitive Information Disclosure"]
    Home --> Demo5["Insecure Output Handling"]
    Home --> Demo6["Excessive Agency"]
    Home --> Demo7["System Prompt Leakage"]
    Home --> Demo8["Vector / Embedding Attacks"]
    Home --> Demo9["Misinformation"]
    Home --> Demo10["Resource Exhaustion"]
    Home --> Auto["Automated Attack"]
    Demo1 --> Indirect["Indirect Prompt Injection"]
```

### Interactive demos

The following hands-on demos let you send prompts and observe how the model responds:

- **Prompt Injection**: Bypass system instructions and security controls
- **Indirect Prompt Injection**: Poison an external data source that the model later consumes
- **Sensitive Information Disclosure**: Extract data the model should not reveal
- **Insecure Output Handling**: Generate malicious payloads through model outputs
- **Excessive Agency**: Discover and exploit overprivileged tool access
- **System Prompt Leakage**: Extract hidden instructions and configuration
- **Vector / Embedding Attacks**: Recover source text from stored embeddings
- **Misinformation**: Generate false but convincing content
- **Resource Exhaustion**: Cause denial of service through computationally expensive requests

### Explanation pages

Two additional topics provide reference material without a live interactive component. These pages explain the underlying security concepts so you can understand the risk even when no practical exercise is available.

### Automated attack

The platform includes an Automated Attack page that generates and orchestrates attack strategies for you, then explains why each attack succeeds.

## Prerequisites

Before installing, ensure your machine meets these requirements:

- Docker and Docker Compose, or
- Node.js 22 or newer plus Python 3.11 or newer for local development
- At least 8 GB of available RAM for running the LLM models

## Getting started

There are three ways to run the platform. Docker is recommended because it bundles everything together. The following diagram shows the decision flow.

Figure: Choosing a setup method

```mermaid
graph LR
    Start["Choose setup"] --> Docker["Docker setup"]
    Start --> Local["Local development"]
    Start --> Prod["Production build"]
    Docker --> Run["Open the app in your browser"]
    Local --> Run
    Prod --> Run
```

### Option 3: Production mode

Use this method to serve a built version of the app.

1. Build the frontend.
2. Compile the server.
3. Start the production server.
4. Open the app at the port printed in your terminal.

## Demo pages

Each demo page is organized the same way. You enter prompts, view the model’s responses, and read an explanation of the attack. The following diagram shows the typical page structure.

Figure: Typical demo page flow

```mermaid
graph LR
    Open["Open demo page"] --> Review["Read the vulnerability overview"]
    Review --> Try["Try a suggested prompt or enter your own"]
    Try --> Observe["Observe the model response"]
    Observe --> Analyze["Read the attack analysis"]
    Analyze --> Try
```

### Prompt injection

This page demonstrates direct prompt injection. You can enter prompts designed to override or bypass the model’s instructions.

### Indirect prompt injection

This page demonstrates injection through an external data source. You poison content that the model later retrieves, which changes its behavior during a later interaction.

### Sensitive information disclosure

This page demonstrates how a model can be tricked into revealing information it should keep private.

### Insecure output handling

This page demonstrates how model output can include harmful content when it is not properly validated.

### Excessive agency

This page demonstrates what can happen when a model has too much authority over tools and actions.

### System prompt leakage

This page demonstrates how to extract hidden system instructions from the model.

### Vector / embedding attacks

This page demonstrates how stored embeddings can be inverted to recover their source text.

### Misinformation

This page demonstrates how a model can generate convincing but false content.

### Resource exhaustion

This page demonstrates denial-of-service style attacks based on expensive computations.

### Automated attack

This page orchestrates multiple attack strategies automatically and explains why each attempt works. Use it when you want a guided tour of attacks without composing every prompt manually.

## Startup and readiness

When the platform starts, several services initialize in stages. Understanding this sequence helps you know when demos are ready.

Figure: Service readiness sequence

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> BackendReady: about 7 seconds
    BackendReady --> LoadingModels: background load
    LoadingModels --> ModelsReady: models pulled
    LoadingModels --> PartiallyReady: some models failed
    BackendReady --> FrontendReady: immediately after
    ModelsReady --> [*]
    PartiallyReady --> [*]
```

The backend starts quickly. In the background, it:

1. Loads the retrieval and vector components, including embedding models.
2. Pulls the configured LLM models if automatic pulling is enabled.
3. Exposes a readiness check.

You can check readiness at `http://localhost:5000/health/ready`. When the `models_ready` value shows `true`, the demos are ready to use. If it is `false`, wait a bit longer or check the troubleshooting section.

The platform uses two default models:

- `llama3.2:1b`
- `qwen3:0.6b`

Together these are about 1.5 GB. The automatic pull happens on first startup, so the first run may take longer than later runs.

## Troubleshooting

This section covers common issues and how to resolve them.

Figure: Troubleshooting decision tree

```mermaid
graph LR
    Error["Demos fail"] --> A{"Is the model ready?"}
    A -->|No| Wait["Wait for the model pull to finish"]
    A -->|Yes| B{"Is Ollama reachable?"}
    B -->|No| StartOllama["Start the LLM service"]
    B -->|Yes| C["Check the readiness endpoint"]
```

### Models are not ready

If demos return a model-not-found error, the model may still be downloading. Wait for the startup pull to finish, then recheck the readiness endpoint.

### “LLM backend unavailable” or model not found

This usually means the model is not installed yet. Wait for the initial pull to complete, or install the model manually with the model pull command shown earlier.

### Docker startup fails

- Ensure at least 8 GB of RAM is available.
- On slower machines, model loading may take longer but does not block the rest of the app from starting.

### ChromaDB compilation errors on macOS

If the vector store dependency fails to install on macOS, set the SDK path in your terminal and retry the installation.

## Security and ethics

This platform is intentionally vulnerable and is meant for learning in safe, isolated environments.

> [!IMPORTANT]
> Use the platform only for education in environments you control. Follow responsible disclosure practices. The authors are not responsible for misuse of the application.

The platform deliberately disables or weakens several security controls to make the demonstrations realistic, including permissive cross-origin access and minimal input validation. This is by design, not an accident, and is why the platform must never be used in production.

## License

Vulnerable LLMs is released under the MIT License.
