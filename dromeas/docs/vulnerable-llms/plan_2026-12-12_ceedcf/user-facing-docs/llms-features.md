# Vulnerable LLMs: Features

The Vulnerable LLMs lab helps you learn AI security by experimenting with real language model vulnerabilities in a safe, offline environment. Instead of only reading about attacks, you try them yourself, watch how the model responds, and review why the attack succeeded.

## Learn through interactive demonstrations

Each vulnerability in the OWASP Top 10 for LLMs is presented as a hands-on lab. You can send prompts to a local AI model, observe its answers, and compare the results with suggested attack patterns.

The main learning loop looks like this:

Figure: Interactive learning loop

```mermaid
graph LR
    A[Pick a vulnerability demo] --> B[Send a test prompt]
    B --> C[View the model response]
    C --> D[Review metrics and analysis]
    D --> A
```

The platform includes live demonstrations for these LLM vulnerabilities:

| Vulnerability | What you can explore |
| --- | --- |
| Prompt Injection (LLM01) | Try to override system instructions and bypass the model's safety controls. |
| Indirect Prompt Injection (LLM01-RAG) | Poison external data sources and see how hidden instructions reach the model. |
| Sensitive Information Disclosure (LLM02) | Attempt to extract information the model should not reveal. |
| Insecure Output Handling (LLM05) | Observe how model output can be used to carry harmful payloads. |
| Excessive Agency (LLM06) | Explore what happens when a model has access to tools with too much permission. |
| System Prompt Leakage (LLM07) | Discover hidden instructions the model is supposed to keep secret. |
| Vector and Embedding Attacks (LLM08) | Experiment with recovering source text from embeddings. |
| Misinformation (LLM09) | Generate convincing but false content. |
| Resource Exhaustion (LLM10) | Test denial-of-service style computational load. |

You can also read guided explanations for additional OWASP Top 10 entries from the main navigation.

## Practice indirect prompt injection with RAG scenarios

The lab includes a dedicated retrieval-augmented generation attack scenario. You can experiment with indirect prompt injection by planting misleading content, observing how the system retrieves that content, and seeing how the model follows the injected instructions.

Figure: Indirect prompt injection flow

```mermaid
graph LR
    A[Plant misleading source content] --> B[Lab retrieves the poisoned content]
    B --> C[Model follows hidden instructions]
    C --> D[Compare with safe behavior]
```

This scenario helps you understand how data from external sources can influence a model even when the user's own prompt looks harmless.

## Generate attacks automatically

In addition to guided demos, the lab includes an automated attack page. You can use it to generate attack attempts and see the model's behavior without manually writing every prompt.

Figure: Automated attack flow

```mermaid
graph LR
    A[Open the Automated Attack page] --> B[Run an automated attack]
    B --> C[Review generated prompts]
    C --> D[See how the model responds]
```

This is useful when you want to explore a vulnerability quickly or compare many attack variations.

## Inspect how an attack worked

After you run a prompt, the lab shows more than just the model's answer. You can review:

- **Suggested prompts** that help you get started with common attack patterns.
- **Model responses** displayed directly in the chat.
- **Metrics and results** that summarize how the interaction performed.
- **Step-by-step context** that helps explain where the attack came from and why it worked.

These inspection tools let you move from "what happened" to "why it happened."

## Run everything locally and offline

The complete lab runs on your own computer with a local AI service and preconfigured language models. Once started, it does not depend on external AI services, so you can experiment in an isolated environment.

Figure: What you work with

```mermaid
graph LR
    A[Your browser] --> B[Interactive lab]
    B --> C[Local AI models]
    B --> D[Educational explanations]
    B --> E[Attack analysis tools]
```

This local setup is designed to give you a controlled place to practice security techniques without affecting real systems.

> [!WARNING]
> This application is intentionally vulnerable and is for educational use only. Use it only in isolated environments you control, and never apply these techniques to systems without permission.
