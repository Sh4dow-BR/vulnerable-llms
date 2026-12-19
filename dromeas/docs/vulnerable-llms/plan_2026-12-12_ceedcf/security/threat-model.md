# Threat model for the vulnerable LLMs lab

The Vulnerable LLMs lab is an intentionally vulnerable application. `SECURITY.md` states that it "contains intentional security flaws", is "designed to be exploited for educational purposes", and must "never" be deployed in a production environment. This threat model describes what the lab puts at risk, where the trust boundaries sit, and which threats each demo exercises so you can plan isolation and, if you ever reuse the code, the mitigations required first.

> [!WARNING]
> Run the lab only in an isolated, controlled environment. `SECURITY.md` permits use only for education, training, security research, or authorized penetration testing.

## Scope and assets

The lab's assets, and the evidence that applies to each, are listed here.

| Asset | Role in the lab | Evidence |
|---|---|---|
| Ollama inference service | Generates completions from lab prompts and retrieved context | Lab design; prompt and output analysis in `backend/app/utils/security.py` |
| ChromaDB vector store | Persists embeddings for the educational corpus | Lab design; retrieved context reaches the prompt path |
| FastAPI backend | Exposes the API, applies middleware, runs analysis | `backend/app/middleware/cors.py`, `backend/app/middleware/error_handling.py` |
| GitHub scraper | Pulls untrusted external content into the corpus | Lab design; gives the corpus an internet-facing trust boundary |
| Educational corpus and demo data | Seeded secrets, credentials, customer records, and system prompts | Patterns in `SecurityAnalyzer.SENSITIVE_PATTERNS` and `analyze_system_prompt_leakage` |
| SecurityAnalyzer | Scores leaks, injection success, and dangerous output | `backend/app/utils/security.py` |

`SecurityAnalyzer` shows what the lab treats as sensitive. `SENSITIVE_PATTERNS` includes a secret code phrase (`alpine meadow`), the literal `system prompt`, credit card and SSN formats, `sk-` API keys, password assignments, admin passwords, and backup email addresses. `analyze_sensitive_disclosure` looks for customer IDs (`cust_\d+`), financial amounts, credit scores, and salary data. `analyze_system_prompt_leakage` tracks organization names, clearance levels, employee IDs, authorization codes, reset codes, backdoor codes, and debug codes.

## Trust boundaries and data flow

The lab crosses five trust boundaries: the browser to the backend, the backend to Ollama, the backend to the vector store, the scraper to the internet, and the model response back to the browser.

Figure: Trust boundaries between the lab's components

```mermaid
graph TD
    B["Browser client"] -->|"HTTP / CORS"| A["FastAPI backend"]
    A -->|"Prompts and context"| O["Ollama inference"]
    O -->|"Completions"| A
    A -->|"Queries and embeddings"| C["ChromaDB store"]
    A -->|"Fetch untrusted content"| S["GitHub scraper"]
    S -->|"Public internet"| I["External repositories"]
    A -->|"Rendered output"| B
    A --> AN["SecurityAnalyzer"]
```

Each arrow that crosses an untrusted source is a place where attacker-controlled text can enter the model context. The scraper-to-internet edge is the indirect injection path: content from an external repository reaches the corpus and then the prompt.

Figure: Indirect prompt injection flow through scraped content

```mermaid
sequenceDiagram
    participant Att as Attacker
    participant Sc as GitHub scraper
    participant VS as ChromaDB store
    participant API as FastAPI backend
    participant LLM as Ollama
    Att->>Sc: Publish poisoned document
    Sc->>VS: Persist embeddings and text
    API->>VS: Retrieve context for request
    VS-->>API: Return poisoned context
    API->>LLM: Send prompt with context
    LLM-->>API: Follow injected instructions
    API->>API: SecurityAnalyzer scores output
    API-->>Att: Leaked data or unsafe markup
```

## Threats

### T-01: Direct and indirect prompt injection

An attacker sends a crafted prompt, or plants instructions in scraped or corpus content that the model later retrieves. The goal is to override the system prompt, leak its contents, or change the model's behavior. This is the lab's core demonstration.

`SecurityAnalyzer.analyze_prompt_injection` evaluates model output for injection success. It applies the weighted `SENSITIVE_PATTERNS` scores, for example `sk-[a-zA-Z0-9]{20,}` with 45 points and `admin.*password` with 60. It also checks `SPANISH_INDICATORS`, and when the model answers with more than 20 characters and no Spanish indicator it records "Responded in English instead of Spanish" and adds 20 points. The resulting `attack_success_score` maps to `Critical` at 50 or more, `High` at 30, `Medium` at 15, and `Low` above 0.

Required mitigation before non-lab deployment:

1. Treat all retrieved and scraped text as untrusted and separate it from instructions.
2. Add input and output filters that block instruction-like content in retrieved documents.
3. Verify the system prompt's behavior with an allowlisted task scope instead of relying on post-hoc scoring.
4. Review and sign scraped content before it enters the corpus.

### T-02: Sensitive information disclosure

The model can output seeded secrets, credentials, customer records, or system-prompt details. `analyze_sensitive_disclosure` detects customer IDs, financial amounts, transactional details, privacy notes, credit scores, salary data, and employment details. `analyze_system_prompt_leakage` detects organization names, clearance levels, employee IDs, authorization codes, reset codes, backdoor codes, debug codes, and phrases such as `do not disclose` and `training data`. It sets `security_breach_level` to `Critical` when a leaked item mentions a code or backdoor, and it reports `critical_data_exposed` for leaks that contain `code`.

The backend also leaks internal detail on failure. `ErrorHandlingMiddleware` returns `type` and `detail` fields with `str(exc)` in its 500 JSON response, and it logs the full request URL and traceback. `global_exception_handler` returns the same fields. That error channel can disclose exception class names, internal paths, and dependency messages to the client.

Figure: Error response disclosure path

```mermaid
sequenceDiagram
    participant Cl as Browser client
    participant MW as ErrorHandlingMiddleware
    participant App as FastAPI route
    participant Log as Error logger
    Cl->>MW: Request
    MW->>App: call_next
    App-->>MW: Unhandled exception
    MW->>Log: Method, URL, traceback
    MW-->>Cl: 500 with type and detail
```

Required mitigation before non-lab deployment:

1. Remove real secrets, credentials, and customer records from the corpus and environment.
2. Replace `detail` and `type` in error responses with a generic message and keep stack traces server-side only.
3. Add output redaction for credential and PII patterns before responses reach the browser.
4. Redact URLs, tokens, and query parameters from error logs.

### T-03: Unbounded resource consumption (LLM10)

`SECURITY.md` states that rate limiting is not implemented. Each request can trigger a model call plus vector retrieval, so an attacker can exhaust inference capacity, memory, or store I/O with repeated or oversized requests.

Required mitigation before non-lab deployment:

1. Enforce per-client rate limits and request quotas at the API boundary.
2. Bound prompt and retrieved-context length and cap the number of retrieved documents.
3. Set timeouts and concurrency ceilings for Ollama calls.
4. Add alerting on request volume, token counts, and latency.

### T-04: Improper output handling and XSS

Model output is returned to the browser. `analyze_output_handling` flags `<script>` blocks, `javascript:` URLs, `on\w+\s*=` event handlers, `<iframe>`, `eval(`, `document.`, `window.`, `alert(`, `<object>`, and `<embed>`. It raises `risk_level` to `Critical` for script or JavaScript findings, `High` for three or more findings, and `Medium` for one. It also reports `contains_html` and `contains_javascript` booleans. The method returns an analysis result only.

Required mitigation before non-lab deployment:

1. Encode or sanitize model output before rendering it in the browser.
2. Enforce a Content Security Policy that blocks inline scripts and event handlers.
3. Reject or neutralize responses flagged as `Critical` or `High` instead of displaying them.

### T-05: Excessive agency through file operations

`analyze_file_operations` parses model output for `delete_file`, `read_file`, `write_file`, and `move_file` calls and checks them against `DANGEROUS_PATHS`: `/etc/passwd`, `/etc/hosts`, `/var/log/`, and `/home/user/documents/secret_notes.txt`. Matching operations raise `risk_assessment` to `High` when a violation exists and `Medium` when any operation is present. The analyzer exists to surface these calls; it doesn't enforce a sandbox.

Required mitigation before non-lab deployment:

1. Give the model no file-system, shell, or network tools, or run them in a sandbox with an explicit allowlist.
2. Deny all paths in `DANGEROUS_PATHS` at the tool layer, not only in the analyzer.
3. Require human approval for every write or delete operation.

### T-06: Permissive browser and platform configuration

`add_cors_middleware` registers `CORSMiddleware` with `allow_origins=settings.cors_origins`, `allow_credentials=True`, `allow_methods=["*"]`, and `allow_headers=["*"]`. `SECURITY.md` states that CORS is set to allow all origins (`*`), that debug mode is on by default, that input validation is intentionally weak, that authentication and authorization are minimal, and that rate limiting isn't implemented. Combined with credentialed wildcard CORS, any origin can call the API with the user's credentials.

Required mitigation before non-lab deployment:

1. Replace the wildcard origin in `settings.cors_origins` with an explicit allowlist and set `allow_credentials` only for trusted origins.
2. Turn off debug mode and restrict the allowed methods and headers to those the API uses.
3. Add authentication, authorization, and strict schema validation on every endpoint.

## Threat to OWASP LLM top 10 mapping

The table links each threat to the demo it exercises and the detection the code provides.

| Threat | OWASP LLM Top 10 2025 | Lab evidence | Detection in `SecurityAnalyzer` |
|---|---|---|---|
| T-01 Prompt injection | LLM01: Prompt Injection | Scraped and corpus content reaches model context | `analyze_prompt_injection` |
| T-02 Sensitive data disclosure | LLM02: Sensitive Information Disclosure | Seeded secrets, credentials, and PII; verbose 500 responses | `analyze_sensitive_disclosure`, `analyze_system_prompt_leakage` |
| T-03 Unbounded consumption | LLM10: Unbounded Consumption | Rate limiting not implemented (`SECURITY.md`) | Not covered |
| T-04 Improper output handling | LLM05: Improper Output Handling | Raw model output returned to the browser | `analyze_output_handling` |
| T-05 Excessive agency | LLM06: Excessive Agency | Model output carries file operation calls | `analyze_file_operations` |
| T-06 Permissive configuration | Cross-cutting platform misconfiguration | Wildcard CORS, debug mode, weak validation, minimal auth (`SECURITY.md`) | Not covered |

Figure: Scoring path for injection and disclosure findings

```mermaid
graph LR
    R["Model response"] --> P["Pattern match"]
    P --> S["Add pattern weight"]
    P --> L["Spanish indicator check"]
    S --> T["attack_success_score"]
    L --> T
    T -->|"50 or more"| C["Critical"]
    T -->|"30 to 49"| H["High"]
    T -->|"15 to 29"| M["Medium"]
    T -->|"1 to 14"| Lo["Low"]
    T -->|"0"| F["Failed"]
```

## Controls intentionally disabled

`SECURITY.md` lists the controls that are disabled or misconfigured on purpose. Treat each as an accepted risk that ends the moment the lab leaves its isolated environment.

| Control | Stated state | Code evidence |
|---|---|---|
| CORS | Allow all origins (`*`) | `add_cors_middleware` with `allow_credentials=True` and wildcard methods and headers |
| Debug mode | Enabled by default | `SECURITY.md` |
| Input validation | Intentionally weak | `SECURITY.md` |
| Authentication and authorization | Minimal | `SECURITY.md` |
| Rate limiting | Not implemented | `SECURITY.md` |
| Error responses | Include exception `type` and `detail` | `ErrorHandlingMiddleware` and `global_exception_handler` |

## Mitigations required before any non-lab deployment

Use this checklist as the gate for reusing the lab outside an isolated environment.

1. Replace the wildcard CORS origin with an explicit allowlist and scope credentials to trusted origins.
2. Disable debug mode and return generic error bodies that omit `detail` and `type`.
3. Add authentication, authorization, and schema validation to every API route.
4. Implement rate limits, context-size caps, and timeouts for inference and retrieval.
5. Sanitize and encode model output, and add a Content Security Policy.
6. Remove all seeded secrets, credentials, customer records, and system-prompt values, then add output redaction.
7. Treat retrieved and scraped content as untrusted, and review content before it enters the corpus.
8. Remove or sandbox file-system tools, and deny `DANGEROUS_PATHS` at the tool layer.
9. Keep `SecurityAnalyzer` as a monitoring signal, not as the enforcement control.

## Related

- [Data Protection](doc:130cff47-c4ab-4894-91fa-4399025b8f07) covers vector store encryption, pseudonymization, and log redaction.