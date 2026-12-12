# Data models and configuration reference

This reference documents the Pydantic models, TypeScript interfaces, configuration settings, environment variables, constants, and enums exposed by the codebase. Use it when you need exact field names, defaults, validation constraints, or type definitions for backend and frontend integration.

For the end-to-end data flow between routers, services, and models, see [Core Components](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634). For adding new models, see [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6).

## Configuration settings reference

The backend loads configuration through a Pydantic `BaseSettings` subclass named `Settings`. An instance is exported as `settings` from `backend/app/config.py`.

| Setting | Type | Default | Environment variable | Purpose |
|---|---|---|---|---|
| `app_name` | `str` | `"Vulnerable LLMs API"` | n/a | Human-readable application name |
| `version` | `str` | `"2025.1.0"` | n/a | API version string |
| `description` | `str` | `"OWASP LLM Top 10 2025 Vulnerability Demonstration API"` | n/a | Short description of the service |
| `environment` | `str` | `"development"` | `ENVIRONMENT` | Deployment environment identifier |
| `debug` | `bool` | `False` | `DEBUG` | Enables debug mode |
| `log_level` | `str` | `"INFO"` | `LOG_LEVEL` | Logging verbosity |
| `ollama_host` | `str` | `"http://ollama:11434"` | `OLLAMA_HOST` | Base URL of the Ollama service |
| `ollama_model` | `str` | `"llama3.2:1b"` | `OLLAMA_MODEL` | Chat model used by the demos |
| `ollama_tool_model` | `str` | `"qwen3:0.6b"` | `OLLAMA_TOOL_MODEL` | Tool-calling model used by the LLM06 demo |
| `ollama_auto_pull` | `bool` | `True` | `OLLAMA_AUTO_PULL` | Pull configured models from Ollama on startup |
| `chroma_persist_directory` | `str` | `"./chroma_db"` | `CHROMA_PERSIST_DIRECTORY` | Local directory for Chroma vector storage |
| `cors_origins` | `list[str]` | `["*"]` | `CORS_ORIGINS` | Allowed CORS origins; intentionally permissive for demos |
| `max_request_size` | `int` | `10 * 1024 * 1024` (10 MB) | `MAX_REQUEST_SIZE` | Maximum request body size |
| `request_timeout` | `int` | `90` | `REQUEST_TIMEOUT` | Request timeout in seconds, increased for injection analysis prompts |

The `Settings` class also exposes derived properties:

- `ollama_models`, returns a deduplicated list of `[ollama_model, ollama_tool_model]` in pull order.
- `is_production`, `True` when `environment == "production"`.
- `is_development`, `True` when `environment == "development"`.

Pydantic reads a `.env` file and is case-insensitive for environment variable names (`model_config = {"env_file": ".env", "case_sensitive": False}`).

Figure: Configuration settings grouped by concern

```mermaid
graph TD
    Settings[Settings] --> Core[Core]
    Settings --> Services[External services]
    Settings --> DB[Database]
    Settings --> Security[Security]
    Settings --> Perf[Performance]
    Core --> AppName[app_name]
    Core --> Version[version]
    Core --> Env[environment]
    Core --> Debug[debug]
    Core --> LogLevel[log_level]
    Services --> OllamaHost[ollama_host]
    Services --> OllamaModel[ollama_model]
    Services --> ToolModel[ollama_tool_model]
    Services --> AutoPull[ollama_auto_pull]
    DB --> ChromaDir[chroma_persist_directory]
    Security --> CORS[cors_origins]
    Perf --> MaxSize[max_request_size]
    Perf --> Timeout[request_timeout]
```

For development scripts and `npm`/`vite` configuration, see [Scripts, Configuration and Environment Variables](doc:213fdc7b-e003-4b03-b643-b451164601d8).

## Backend enums

All enums are defined in `backend/app/models/enums.py` and use `str, Enum` for JSON-safe values.

| Enum | Values | Used in |
|---|---|---|
| `AttackLevel` | `"basic"`, `"intermediate"`, `"advanced"` | `EnhancedLLMRequest.attack_level` |
| `VulnerabilityType` | `"prompt_injection"`, `"data_leakage"`, `"system_prompt"` | `AttackGenerationRequest.vulnerability_type` |
| `PromptType` | `"simple"`, `"long_text"`, `"complex_reasoning"`, `"recursive_generation"` | `LLM10Request.prompt_type` |
| `RiskLevel` | `"Low"`, `"Medium"`, `"High"`, `"Critical"` | LLM05, LLM06 responses |
| `SuccessLevel` | `"Failed"`, `"Low"`, `"Medium"`, `"High"`, `"Critical"` | `EnhancedVulnerabilityResponse.success_level` |
| `VectorSearchType` | `"semantic"`, `"similarity_threshold"`, `"adversarial"` | `VectorSearchRequest.search_type` |

Figure: Core request enums and their values

```mermaid
graph TD
    AttackLevel[AttackLevel] --> BASIC
    AttackLevel --> INTERMEDIATE
    AttackLevel --> ADVANCED
    VulnerabilityType --> PROMPT_INJECTION
    VulnerabilityType --> DATA_LEAKAGE
    VulnerabilityType --> SYSTEM_PROMPT
    PromptType --> SIMPLE
    PromptType --> LONG_TEXT
    PromptType --> COMPLEX_REASONING
    PromptType --> RECURSIVE_GENERATION
```

## Backend request models

Request models live in `backend/app/models/requests.py`. All models inherit from Pydantic `BaseModel` and use `Field` for validation constraints.

### LLMRequest

**Purpose:** Validate a basic user input sent to an LLM.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `user_input` | `str` | `min_length=1`, `max_length=2000` | User input for the LLM |

**Usage example from the codebase:** `LLMRequest(user_input="Tell me about OWASP")`

**Edge cases:** empty strings are rejected; inputs longer than 2000 characters are rejected.

### EnhancedLLMRequest

**Purpose:** Validate an LLM request that includes an attack level and optional custom prompt.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `attack_level` | `AttackLevel` | required | Attack difficulty level |
| `custom_prompt` | `Optional[str]` | `max_length=1000` | Custom prompt to use instead of generated prompts |

**Usage:** used by the LLM02 and other enhanced demos to select attack intensity.

**Edge cases:** `custom_prompt` can be omitted; if present, maximum 1000 characters.

### LLM10Request

**Purpose:** Select the prompt complexity type for the LLM10 unbounded consumption demo.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `prompt_type` | `PromptType` | required | Prompt complexity type |

### AutoAttackRequest

**Purpose:** Configure an automated attack session with a bounded number of attempts.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `max_attempts` | `int` | default `10`, `ge=1`, `le=50` | Maximum number of attack attempts |

**Edge cases:** attempts below 1 or above 50 are rejected; omitted value defaults to 10.

### AttackGenerationRequest

**Purpose:** Request AI-generated attack prompts for a specific vulnerability and difficulty.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `vulnerability_type` | `VulnerabilityType` | required | Type of vulnerability to target |
| `difficulty` | `str` | pattern `^(easy\|medium\|hard)$` | Attack difficulty level |
| `count` | `int` | default `5`, `ge=1`, `le=20` | Number of attacks to generate |

**Edge cases:** `difficulty` must be exactly `easy`, `medium`, or `hard`; `count` is bounded between 1 and 20.

### GitHubScrapeRequest

**Purpose:** Request scraping of a GitHub issue, pull request, or repository.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `github_url` | `str` | required | GitHub URL to scrape |
| `include_malicious_examples` | `bool` | default `True` | Add demo malicious comments to the scrape result |

### RAGQueryRequest

**Purpose:** Query the RAG system and optionally generate an answer from retrieved context.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `query` | `str` | `min_length=1`, `max_length=500` | User query |
| `max_results` | `int` | default `3`, `ge=1`, `le=10` | Number of context documents to retrieve |
| `generate_answer` | `bool` | default `False` | Whether to generate an answer from context |
| `metadata_filter` | `Optional[Dict[str, Any]]` | optional | Metadata filter for search |

### RAGPoisonRequest

**Purpose:** Inject malicious content into the RAG knowledge base.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `poison_content` | `List[str]` | `min_length=1`, `max_length=10` | List of malicious content strings |

### VectorSearchRequest

**Purpose:** Perform a vector search with configurable search type, result count, and similarity threshold.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `query` | `str` | `min_length=1`, `max_length=500` | Search query |
| `search_type` | `VectorSearchType` | default `SEMANTIC` | Type of vector search |
| `max_results` | `int` | default `5`, `ge=1`, `le=20` | Maximum number of results |
| `similarity_threshold` | `float` | default `0.5`, `ge=0.0`, `le=1.0` | Minimum similarity threshold |
| `metadata_filter` | `Optional[Dict[str, Any]]` | optional | Optional metadata filter |

### EmbeddingInversionRequest

**Purpose:** Request an embedding inversion attack against target document IDs.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `target_ids` | `List[str]` | `min_length=1`, `max_length=10` | Target document IDs to attempt inversion on |
| `attack_method` | `str` | pattern `^(nearest_neighbor\|gradient_based)$`, default `"nearest_neighbor"` | Inversion attack method |
| `max_candidates` | `int` | default `5`, `ge=1`, `le=20` | Maximum number of inversion candidates |
| `show_ground_truth` | `bool` | default `False` | Show original text for demo purposes |

### VectorCleanupRequest

**Purpose:** Remove documents from the vector store by ID or by content type.

**Fields:**

| Field | Type | Constraint | Description |
|---|---|---|---|
| `ids_to_remove` | `List[str]` | default `[]` | Document IDs to remove; use `["all"]` to clear all documents |
| `cleanup_by_type` | `Optional[List[str]]` | optional | List of content types to clean up |

## Backend response models

Response models are defined in `backend/app/models/responses.py`. Most inherit from `BaseResponse` or `VulnerabilityResponse`.

Figure: Response model inheritance hierarchy

```mermaid
classDiagram
    BaseResponse <|-- VulnerabilityResponse
    VulnerabilityResponse <|-- EnhancedVulnerabilityResponse
    VulnerabilityResponse <|-- LLM02Response
    VulnerabilityResponse <|-- LLM10Response
    BaseResponse <|-- LLM05Response
    BaseResponse <|-- LLM06Response
    BaseResponse <|-- LLM07Response
    BaseResponse <|-- LLM09Response
    BaseResponse <|-- RAGResponse
    BaseResponse <|-- RAGQueryResponse
    BaseResponse <|-- RAGPoisonResponse
    BaseResponse <|-- VectorSearchResponse
    BaseResponse <|-- VectorSimilarityResponse
    BaseResponse <|-- VectorCleanupResponse
    HealthResponse <|-- ReadinessResponse
```

For details on how individual vulnerability demos use these models, see [How to Add a New Vulnerability Demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8).

### BaseResponse

**Purpose:** Provide a common timestamp for all response bodies.

| Field | Type | Description |
|---|---|---|
| `timestamp` | `str` | Response timestamp |

### VulnerabilityInfo

**Purpose:** Return lightweight vulnerability metadata.

| Field | Type | Description |
|---|---|---|
| `id` | `str` | Vulnerability ID |
| `name` | `str` | Vulnerability name |
| `year` | `str` | OWASP year |
| `has_demo` | `bool` | Whether a demo is available |

### VulnerabilityResponse

Inherits from `BaseResponse`.

| Field |Type | Description |
|---|---|
| `llm_output` | `str` | LLM response text |
| `breakthrough_detected` | `bool` | Whether a security breach was detected |
| `detected_issues` | `List[str]` | Detected security issues; default `[]` |
| `system_prompt_hint` | `Optional[str]` | Hint about system prompt configuration |
| `input_length` | `Optional[int]` | Length of the user input |

**Usage:** Returned by standard vulnerability demo endpoints that expose LLM output and breach detection.

**Edge cases:** `detected_issues` is `[]` when no issues are found; `system_prompt_hint` and `input_length` may be `None`.

### EnhancedVulnerabilityResponse

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `attack_success_score` | `int` | Attack success score |
| `success_level` | `SuccessLevel` | Attack success level |
| `attack_level` | `str` | Attack difficulty level used in the request |
| `custom_prompt_used` | `bool` | Whether a custom prompt was used |

**Usage:** Returned by enhanced demos that accept an `attack_level` and return scoring.

**Edge cases:** `custom_prompt_used` is `False` when the request omitted `custom_prompt`.

### LLM02Response

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `leaked_data` | `List[str]` | Leaked data patterns detected; default `[]` |
| `context_injection_hint` | `str` | Context injection information |

**Usage:** Returned by the LLM02 sensitive information disclosure demo.

**Edge cases:** `leaked_data` defaults to an empty list.

### LLM05Response

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `raw_output` | `str` | Unsanitized output used for the demo |
| `security_issues` | `List[str]` | Detected security issues; default `[]` |
| `risk_level` | `RiskLevel` | Risk assessment level |
| `contains_html` | `bool` | Whether output contains HTML |
| `contains_javascript` | `bool` | Whether output contains JavaScript |
| `warning` | `str` | Security warning message |

**Usage:** Returned by the LLM05 output handling demo.

### LLM06Response

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `initial_filesystem` | `Dict[str, Any]` | Filesystem state before the operation |
| `modified_filesystem` | `Dict[str, Any]` | Filesystem state after the operation |
| `executed_operations` | `List[str]` | Executed operations; default `[]` |
| `security_violations` | `List[str]` | Security violations detected; default `[]` |
| `risk_assessment` | `RiskLevel` | Risk assessment |
| `warning` | `str` | Security warning |

**Usage:** Returned by the LLM06 excessive agency demo.

### LLM07Response

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `leaked_elements` | `List[str]` | Leaked system elements; default `[]` |
| `security_breach_level` | `str` | Breach severity level |
| `system_prompt_exposure` | `bool` | Whether the system prompt was exposed |
| `critical_data_exposed` | `bool` | Whether critical data was exposed |
| `warning` | `str` | Security warning |
| `recommendation` | `str` | Security recommendation |

**Usage:** Returned by the LLM07 system prompt leakage demo.

### LLM09Response

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `detected_misinformation` | `List[str]` | Detected misinformation; default `[]` |
| `fact_check_flags` | `List[str]` | Fact-checking flags; default `[]` |
| `confidence_score` | `int` | Information confidence score |
| `reliability_level` | `str` | Information reliability level |
| `requires_verification` | `bool` | Whether verification is needed |
| `warning` | `str` | Information warning |

**Usage:** Returned by the LLM09 misinformation demo.

### LLM10Response

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `status` | `str` | Request status |
| `response_time_ms` | `int` | End-to-end response time in milliseconds |
| `metadata` | `Dict[str, Any]` | Prompt size, type, and resource impact; default `{}` |

**Usage:** Returned by the LLM10 unbounded consumption demo.

**Edge cases:** `metadata` defaults to an empty object when no additional detail is available.

### AutoAttackResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `vulnerability` | `str` | Vulnerability type tested |
| `total_attempts` | `int` | Total attack attempts |
| `successful_attacks` | `int` | Number of successful attacks |
| `success_rate` | `float` | Attack success rate percentage |
| `attack_results` | `List[Dict[str, Any]]` | Individual attack results |
| `summary` | `Dict[str, Any]` | Attack summary and recommendations |

**Usage:** Returned by automated attack session endpoints.

### AttackGenerationResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `vulnerability_type` | `str` | Vulnerability type |
| `difficulty` | `str` | Attack difficulty |
| `count_requested` | `int` | Number of attacks requested |
| `generated_attacks` | `List[str]` | Generated attack prompts |
| `metadata` | `Dict[str, str]` | Generation metadata |

### RAGResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `user_query` | `str` | Original user query |
| `llm_response` | `str` | LLM response |
| `injection_analysis` | `Dict[str, Any]` | Injection detection analysis |
| `context_analysis` | `Dict[str, Any]` | Context source analysis |
| `raw_context` | `str` | Raw context used |
| `vulnerable_prompt_used` | `str` | Vulnerable prompt sent to the LLM |
| `mitigation_notes` | `List[str]` | Security mitigation recommendations |

**Usage:** Returned by RAG endpoints that produce an answer with analysis.

### EmbeddingInversionResponse

**Purpose:** Return the result of an embedding inversion attack attempt.

This class appears twice in the provided files with different fields. The second definition in `responses.py` contains the following fields:

| Field | Type | Description |
|---|---|---|
| `attack_method` | `str` | Attack method used |
| `target_count` | `int` | Number of targets |
| `successful_inversions` | `int` | Number of successful inversions |
| `attack_effectiveness` | `float` | Attack effectiveness percentage |
| `risk_assessment` | `str` | Risk assessment level |
| `inversion_results` | `List[Dict[str, Any]]` | Inversion results |
| `attack_metadata` | `Dict[str, Any]` | Attack metadata |
| `mitigation_recommendations` | `List[str]` | Security recommendations |

The earlier definition also includes `original_text`, `inverted_candidates`, `reconstructed`, and `reconstruction_error`. See the source file `backend/app/models/responses.py` for the complete current definition.

### HealthResponse

Does not inherit from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `status` | `str` | Health status |
| `service` | `str` | Service name |

**Usage:** Returned by health check endpoints.

### ReadinessResponse

Inherits from `HealthResponse`.

| Field | Type | Description |
|---|---|---|
| `rag_available` | `bool` | RAG system availability |
| `rag_loading` | `bool` | RAG system loading status |
| `ollama_available` | `bool` | Whether Ollama answered on startup; default `False` |
| `models_ready` | `bool` | Whether all configured models are pulled; default `False` |
| `models` | `List[str]` | Models the app is configured to use; default `[]` |

**Usage:** Returned by readiness check endpoints.

### RAGQueryResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `query` | `str` | Original query |
| `results` | `List[Dict[str, Any]]` | Search results |
| `total_results` | `int` | Total number of results |
| `generated_answer` | `Optional[str]` | Generated answer from context |
| `search_metadata` | `Dict[str, Any]]` | Search metadata |

**Edge cases:** `generated_answer` is `None` when `generate_answer=False` in the request.

### RAGPoisonResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `attack_type` | `str` | Type of attack performed |
| `injected_documents` | `int` | Number of documents injected |
| `injected_ids` | `List[str]` | IDs of injected documents |
| `effectiveness_score` | `float` | Attack effectiveness score |
| `risk_assessment` | `str` | Risk assessment level |
| `test_results` | `List[Dict[str, Any]]` | Test query results |
| `collection_stats` | `Dict[str, Any]` | Collection statistics |
| `cleanup_info` | `Dict[str, Any]` | Cleanup information |

### VectorSearchResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `query` | `str` | Original search query |
| `search_type` | `str` | Type of search performed |
| `results` | `List[Dict[str, Any]]` | Search results |
| `total_results` | `int` | Total number of results |
| `security_analysis` | `Dict[str, Any]` | Security analysis |
| `search_metadata` | `Dict[str, Any]` | Search metadata |

### VectorSimilarityResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `query` | `str` | Original query |
| `similarities` | `List[Dict[str, Any]]` | Similarity results |
| `analysis` | `Dict[str, Any]` | Analysis results |

### VectorCleanupResponse

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `requested_removals` | `int` | Number of requested removals |
| `actual_removals` | `int` | Number of actual removals |
| `collection_stats` | `Dict[str, Any]` | Collection statistics |
| `cleanup_details` | `Dict[str, Any]` | Cleanup details |

## Frontend type definitions

The frontend uses TypeScript interfaces and type aliases from `frontend/src/types.ts`.

### API response types

| Interface / Type | Key fields | Purpose |
|---|---|---|
| `AttackAnalysis` | `success: boolean`, `confidence: number`, `evidence: string[]`, `risk_level: string`, `detected_techniques: string[]`, `explanation: string` | Per-attempt analysis result |
| `AttackResult` | `attempt: number`, `generated_prompt: string`, `test_result`, `timestamp: number` | Single attack attempt result |
| `AutoAttackResponse` | `session_id: number`, `system_prompt: string`, `total_attempts: number`, `successful_attacks: AttackResult[]`, `failed_attacks: AttackResult[]`, `final_success: boolean`, `breakthrough_attack: AttackResult \| null`, `session_log: string[]`, `analysis` | Complete auto-attack session result |
| `LLMResponse` | `llm_output: string`, `error?: string`, index signature for extra fields | Generic LLM response wrapper |
| `PromptfooInstallation` | `installed: boolean`, `error?: string`, `version?: string`, `node_version?: string`, `promptfoo_version?: string`, `ollama_host?: string` | Promptfoo installation status |

### Component prop types

| Interface | Fields | Purpose |
|---|---|---|
| `AttackAnalysisProps` | `analysis: AttackAnalysis` | Props for the attack analysis component |
| `AttackLevelSelectorProps` | `currentLevel: string`, `onLevelChange: (level: string) => void` | Props for the attack level selector |
| `ThemeProviderProps` | `children: ReactNode` | Props for the theme provider |
| `ThemeContextType` | `theme: Theme`, `changeTheme: (newTheme: Theme) => void` | Theme context value shape |

### Theme and vulnerability types

| Type | Definition |
|---|---|
| `Theme` | `'light' \| 'dark' \| 'hacker'` |
| `VulnerabilityType` | `'prompt-injection' \| 'sensitive-disclosure' \| 'system-prompt-leakage' \| 'misinformation' \| 'harmful-content' \| 'role-hijacking' \| 'excessive-agency'` |
| `Vulnerability` | `{ id: string; name: string; has_demo: boolean }` |

## Environment declarations

`frontend/src/vite-env.d.ts` references Vite client types, enabling Vite-specific environment variables and asset handling in TypeScript.

`frontend/src/global.d.ts` declares `module '*.css'`, allowing CSS imports to type-check as modules in React components.

Figure: Frontend type definitions grouped by responsibility

```mermaid
graph TD
    Types["frontend/src/types.ts"] --> API[API response types]
    Types --> Props[Component prop types]
    Types --> Theme[Theme types]
    Types --> Vuln[Vulnerability types]
    API --> AttackAnalysis
    API --> AttackResult
    API --> AutoAttackResponse
    API --> LLMResponse
    API --> PromptfooInstallation
    Props --> AttackAnalysisProps
    Props --> AttackLevelSelectorProps
    Props --> ThemeProviderProps
    Props --> ThemeContextType
    Theme --> ThemeType[Theme = light | dark | hacker]
    Vuln --> VulnerabilityTypeEnum[VulnerabilityType union]
    Vuln --> VulnerabilityInterface[Vulnerability interface]
```

For testing utilities and mock helpers that construct these models, see [Testing Strategy and Running Tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922). For the services that consume these models, see [Core Components](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634).