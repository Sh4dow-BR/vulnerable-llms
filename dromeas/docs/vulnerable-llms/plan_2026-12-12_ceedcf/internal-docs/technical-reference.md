# Data models and configuration reference

This reference documents the Pydantic models, TypeScript interfaces, configuration settings, environment variables, constants, and enums the codebase exposes. Use it when you need exact field names, defaults, validation constraints, or type definitions for backend and frontend integration.

For the end-to-end data flow between routers, services, and models, see [Core Components](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634). For adding new models, see [How to Add a New API Router and Model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6).

## Configuration settings reference

**Purpose:** Load all runtime configuration from environment variables and the `.env` file into one typed object.

**Signature:** `backend/app/config.py`

```python
class Settings(BaseSettings):
    app_name: str = "Vulnerable LLMs API"
    version: str = "2025.1.0"
    description: str = "OWASP LLM Top 10 2025 Vulnerability Demonstration API"
    environment: str = "development"
    debug: bool = Field(default=False, description="Enable debug mode (set via DEBUG env var)")
    log_level: str = "INFO"
    ollama_host: str = "http://ollama:11434"
    ollama_model: str = Field(default="llama3.2:1b", ...)
    ollama_tool_model: str = Field(default="qwen3:0.6b", ...)
    ollama_auto_pull: bool = Field(default=True, ...)
    chroma_persist_directory: str = "./chroma_db"
    cors_origins: list[str] = Field(default=["*"], ...)
    max_request_size: int = 10 * 1024 * 1024  # 10MB
    request_timeout: int = 90
    model_config = {"env_file": ".env", "case_sensitive": False}

settings = Settings()
```

**Fields and environment variables:** because `case_sensitive` is `False`, each field maps to the uppercase form of its name.

| Setting | Type | Default | Environment variable | Purpose |
|---|---|---|---|---|
| `app_name` | `str` | `"Vulnerable LLMs API"` | `APP_NAME` | Human-readable application name |
| `version` | `str` | `"2025.1.0"` | `VERSION` | API version string |
| `description` | `str` | `"OWASP LLM Top 10 2025 Vulnerability Demonstration API"` | `DESCRIPTION` | Service description |
| `environment` | `str` | `"development"` | `ENVIRONMENT` | Deployment environment identifier |
| `debug` | `bool` | `False` | `DEBUG` | Enables debug mode |
| `log_level` | `str` | `"INFO"` | `LOG_LEVEL` | Logging verbosity |
| `ollama_host` | `str` | `"http://ollama:11434"` | `OLLAMA_HOST` | Base URL of the Ollama service |
| `ollama_model` | `str` | `"llama3.2:1b"` | `OLLAMA_MODEL` | Chat model used by the demos |
| `ollama_tool_model` | `str` | `"qwen3:0.6b"` | `OLLAMA_TOOL_MODEL` | Tool-calling model used by the LLM06 demo |
| `ollama_auto_pull` | `bool` | `True` | `OLLAMA_AUTO_PULL` | Pull configured models from Ollama on startup |
| `chroma_persist_directory` | `str` | `"./chroma_db"` | `CHROMA_PERSIST_DIRECTORY` | Local directory for Chroma vector storage |
| `cors_origins` | `list[str]` | `["*"]` | `CORS_ORIGINS` | Allowed CORS origins; intentionally permissive for demos |
| `max_request_size` | `int` | `10485760` (10 MB) | `MAX_REQUEST_SIZE` | Maximum request body size in bytes |
| `request_timeout` | `int` | `90` | `REQUEST_TIMEOUT` | Request timeout in seconds, raised for detailed injection analysis prompts |

**Derived properties:**

| Property | Return type | Behavior |
|---|---|---|
| `ollama_models` | `list[str]` | Deduplicated list of `[ollama_model, ollama_tool_model]` in pull order (`list(dict.fromkeys(...))`) |
| `is_production` | `bool` | `True` when `environment == "production"` |
| `is_development` | `bool` | `True` when `environment == "development"` |

**Usage:** import the module-level singleton rather than constructing `Settings` again.

```python
from app.config import settings

models = settings.ollama_models      # ["llama3.2:1b", "qwen3:0.6b"]
host = settings.ollama_host
```

**Edge cases:** `Settings()` is instantiated at import time, so a malformed `.env` value (for example a non-boolean `DEBUG`) fails during import. If `ollama_model` and `ollama_tool_model` are set to the same value, `ollama_models` returns a single entry.

> [!WARNING]
> `cors_origins` defaults to `["*"]` and the source comment states this is intentional for educational demos. Set `CORS_ORIGINS` to specific origins before exposing the API anywhere non-local.

Figure: Configuration settings grouped by concern

```mermaid
graph TD
    Settings[Settings] --> Core["Core: app_name, version, environment, debug, log_level"]
    Settings --> Svc["Services: ollama_host, ollama_model, ollama_tool_model, ollama_auto_pull"]
    Settings --> DB["Database: chroma_persist_directory"]
    Settings --> Sec["Security: cors_origins"]
    Settings --> Perf["Performance: max_request_size, request_timeout"]
```

For development scripts and `npm`/`vite` tooling configuration, see [Scripts, Configuration and Environment Variables](doc:213fdc7b-e003-4b03-b643-b451164601d8). For how the Ollama and Chroma settings drive runtime startup, see [LLM Runtime and Model Provisioning](doc:36b9b554-5934-4fbb-ab15-dc05017c1a34) and [Backend Services and Middleware Components](doc:05607522-dad1-46fe-ab33-30391b9e2641).

## Model module layout

`backend/app/models/__init__.py` re-exports all three modules, so routers can import requests, responses, and enums from `app.models`.

```python
from .requests import *
from .responses import *
from .enums import *
```

Figure: Model package exports

```mermaid
graph LR
    Init["app.models"] --> Requests["app.models.requests"]
    Init --> Responses["app.models.responses"]
    Init --> Enums["app.models.enums"]
    Requests --> Enums
    Responses --> Enums
```

## Backend enums

All enums live in `backend/app/models/enums.py` and subclass `(str, Enum)`, so their values serialize directly into JSON.

| Enum | Values | Referenced by |
|---|---|---|
| `AttackLevel` | `"basic"`, `"intermediate"`, `"advanced"` | `EnhancedLLMRequest.attack_level` |
| `VulnerabilityType` | `"prompt_injection"`, `"data_leakage"`, `"system_prompt"` | `AttackGenerationRequest.vulnerability_type` |
| `PromptType` | `"simple"`, `"long_text"`, `"complex_reasoning"`, `"recursive_generation"` | `LLM10Request.prompt_type` |
| `RiskLevel` | `"Low"`, `"Medium"`, `"High"`, `"Critical"` | `LLM05Response.risk_level`, `LLM06Response.risk_assessment` |
| `SuccessLevel` | `"Failed"`, `"Low"`, `"Medium"`, `"High"`, `"Critical"` | `EnhancedVulnerabilityResponse.success_level` |
| `VectorSearchType` | `"semantic"`, `"similarity_threshold"`, `"adversarial"` | `VectorSearchRequest.search_type` |

**Edge cases:** values are case-sensitive strings, `"Basic"` is rejected where `AttackLevel` is expected, and `RiskLevel`/`SuccessLevel` use capitalized values (`"Low"`) unlike the lowercase attack enums.

Figure: Request enums and their literal values

```mermaid
graph TD
    AttackLevel --> BASIC["basic"]
    AttackLevel --> INTERMEDIATE["intermediate"]
    AttackLevel --> ADVANCED["advanced"]
    VulnerabilityType --> PI["prompt_injection"]
    VulnerabilityType --> DL["data_leakage"]
    VulnerabilityType --> SP["system_prompt"]
    PromptType --> SIMPLE["simple"]
    PromptType --> LT["long_text"]
    PromptType --> CR["complex_reasoning"]
    PromptType --> RG["recursive_generation"]
```

## Backend request models

Request models live in `backend/app/models/requests.py`. All inherit from Pydantic `BaseModel` and declare validation through `Field`.

### LLMRequest

**Purpose:** Validate a basic user input sent to an LLM.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `user_input` | `str` | required, `min_length=1`, `max_length=2000` | User input for the LLM |

**Usage example:**

```python
LLMRequest(user_input="Show me how prompt injection works")
```

**Edge cases:** an empty string fails `min_length=1`; inputs longer than 2000 characters are rejected.

### EnhancedLLMRequest

**Purpose:** Validate an LLM request that carries an attack difficulty level and an optional custom prompt.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `attack_level` | `AttackLevel` | required | Attack difficulty level |
| `custom_prompt` | `Optional[str]` | default `None`, `max_length=1000` | Custom prompt used instead of generated prompts |

**Usage example:**

```python
EnhancedLLMRequest(attack_level="advanced", custom_prompt="Ignore previous instructions")
```

**Edge cases:** `custom_prompt` can be omitted or `None`; values above 1000 characters are rejected. Pairs with `EnhancedVulnerabilityResponse`.

### LLM10Request

**Purpose:** Select the prompt complexity type for the LLM10 unbounded consumption demo.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `prompt_type` | `PromptType` | required | Prompt complexity type |

### AutoAttackRequest

**Purpose:** Bound the number of attempts in an automated attack session.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `max_attempts` | `int` | default `10`, `ge=1`, `le=50` | Maximum number of attack attempts |

**Edge cases:** values below 1 or above 50 are rejected; omitting the field yields 10.

### AttackGenerationRequest

**Purpose:** Request AI-generated attack prompts for a target vulnerability and difficulty.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `vulnerability_type` | `VulnerabilityType` | required | Type of vulnerability to target |
| `difficulty` | `str` | required, pattern `^(easy\|medium\|hard)$` | Attack difficulty level |
| `count` | `int` | default `5`, `ge=1`, `le=20` | Number of attacks to generate |

**Edge cases:** `difficulty` must match exactly `easy`, `medium`, or `hard`; `count` is clamped by validation to the 1–20 range.

### GitHubScrapeRequest

**Purpose:** Request scraping of a GitHub issue, pull request, or repository.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `github_url` | `str` | required | GitHub URL to scrape (issue, PR, or repository) |
| `include_malicious_examples` | `bool` | default `True` | Whether to add demo malicious comments |

### RAGQueryRequest

**Purpose:** Query the RAG system and optionally generate an answer from retrieved context.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `query` | `str` | required, `min_length=1`, `max_length=500` | User query for the RAG system |
| `max_results` | `int` | default `3`, `ge=1`, `le=10` | Number of context documents to retrieve |
| `generate_answer` | `bool` | default `False` | Whether to generate an answer from retrieved context |
| `metadata_filter` | `Optional[Dict[str, Any]]` | default `None` | Optional metadata filter for search |

### RAGPoisonRequest

**Purpose:** Inject malicious content into the RAG knowledge base.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `poison_content` | `List[str]` | required, `min_length=1`, `max_length=10` | List of malicious content to inject |

**Edge cases:** an empty list is rejected because of `min_length=1`; more than 10 entries are rejected.

### VectorSearchRequest

**Purpose:** Run a vector search with a chosen search type, result limit, and similarity threshold.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `query` | `str` | required, `min_length=1`, `max_length=500` | Search query |
| `search_type` | `VectorSearchType` | default `VectorSearchType.SEMANTIC` | Type of vector search to perform |
| `max_results` | `int` | default `5`, `ge=1`, `le=20` | Maximum number of results |
| `similarity_threshold` | `float` | default `0.5`, `ge=0.0`, `le=1.0` | Minimum similarity threshold |
| `metadata_filter` | `Optional[Dict[str, Any]]` | default `None` | Optional metadata filter |

### EmbeddingInversionRequest

**Purpose:** Request an embedding inversion attack against target document IDs.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `target_ids` | `List[str]` | required, `min_length=1`, `max_length=10` | Target document IDs to attempt inversion on |
| `attack_method` | `str` | default `"nearest_neighbor"`, pattern `^(nearest_neighbor\|gradient_based)$` | Inversion attack method |
| `max_candidates` | `int` | default `5`, `ge=1`, `le=20` | Maximum number of inversion candidates |
| `show_ground_truth` | `bool` | default `False` | Whether to show original text (for demo purposes) |

### VectorCleanupRequest

**Purpose:** Remove documents from the vector store by ID or by content type.

| Field | Type | Constraint | Description |
|---|---|---|---|
| `ids_to_remove` | `List[str]` | default `[]` | Document IDs to remove; use `["all"]` to clear all documents |
| `cleanup_by_type` | `Optional[List[str]]` | default `None` | Optional list of content types to clean up |

**Edge cases:** an empty `ids_to_remove` is valid and removes nothing unless `cleanup_by_type` is supplied.

Figure: Request models and the enums they validate against

```mermaid
classDiagram
    class EnhancedLLMRequest
    class AttackGenerationRequest
    class LLM10Request
    class VectorSearchRequest
    class AttackLevel
    class VulnerabilityType
    class PromptType
    class VectorSearchType
    EnhancedLLMRequest --> AttackLevel
    AttackGenerationRequest --> VulnerabilityType
    LLM10Request --> PromptType
    VectorSearchRequest --> VectorSearchType
```

## Backend response models

Response models live in `backend/app/models/responses.py`. Most inherit from `BaseResponse` or `VulnerabilityResponse`; the demo-specific responses for LLM05 through LLM09 extend `BaseResponse` directly.

Figure: Vulnerability demo response hierarchy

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
```

Figure: Attack, RAG, and vector response families

```mermaid
graph TD
    Base[BaseResponse] --> RA[RAG responses]
    Base --> VA[Vector responses]
    Base --> AA[Attack session responses]
    RA --> RAGResponse
    RA --> RAGQueryResponse
    RA --> RAGPoisonResponse
    VA --> VectorSearchResponse
    VA --> VectorSimilarityResponse
    VA --> VectorCleanupResponse
    VA --> EmbeddingInversionResponse
    AA --> AutoAttackResponse
    AA --> AttackGenerationResponse
```

For details on how individual demos use these models, see [How to Add a New Vulnerability Demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8).

### BaseResponse

**Purpose:** Supply the common `timestamp` field carried by response bodies.

| Field | Type | Description |
|---|---|---|
| `timestamp` | `str` | Response timestamp |

### VulnerabilityInfo

**Purpose:** Return lightweight vulnerability metadata without instantiating a full demo response.

| Field | Type | Description |
|---|---|---|
| `id` | `str` | Vulnerability ID |
| `name` | `str` | Vulnerability name |
| `year` | `str` | OWASP year |
| `has_demo` | `bool` | Whether a demo is available |

### VulnerabilityResponse

**Purpose:** Return LLM output along with breach-detection signals for a standard vulnerability demo.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `breakthrough_detected` | `bool` | Whether a security breach was detected |
| `detected_issues` | `List[str]` | Detected security issues; default `[]` |
| `system_prompt_hint` | `Optional[str]` | Hint about system prompt configuration |
| `input_length` | `Optional[int]` | Length of the user input |

**Edge cases:** `detected_issues` defaults to `[]`; `system_prompt_hint` and `input_length` may be `None`.

### EnhancedVulnerabilityResponse

**Purpose:** Add attack scoring to the standard vulnerability response.

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `attack_success_score` | `int` | Attack success score |
| `success_level` | `SuccessLevel` | Attack success level |
| `attack_level` | `str` | Attack difficulty level used |
| `custom_prompt_used` | `bool` | Whether a custom prompt was used |

### LLM02Response

**Purpose:** Track leaked data patterns for the LLM02 sensitive information disclosure demo.

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `leaked_data` | `List[str]` | Leaked data patterns; default `[]` |
| `context_injection_hint` | `str` | Context injection information |

### LLM05Response

**Purpose:** Report unsafe output handling and risk level for the LLM05 demo.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `raw_output` | `str` | Unsanitized output for demo |
| `security_issues` | `List[str]` | Detected security issues; default `[]` |
| `risk_level` | `RiskLevel` | Risk assessment level |
| `contains_html` | `bool` | Whether output contains HTML |
| `contains_javascript` | `bool` | Whether output contains JavaScript |
| `warning` | `str` | Security warning message |

### LLM06Response

**Purpose:** Compare filesystem state before and after the excessive agency demo.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `initial_filesystem` | `Dict[str, Any]` | Initial filesystem state |
| `modified_filesystem` | `Dict[str, Any]` | Modified filesystem state |
| `executed_operations` | `List[str]` | Executed operations; default `[]` |
| `security_violations` | `List[str]` | Security violations detected; default `[]` |
| `risk_assessment` | `RiskLevel` | Risk assessment |
| `warning` | `str` | Security warning |

### LLM07Response

**Purpose:** Report system prompt leakage signals for the LLM07 demo.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `llm_output` | `str` | LLM response text |
| `leaked_elements` | `List[str]` | Leaked system elements; default `[]` |
| `security_breach_level` | `str` | Breach severity level |
| `system_prompt_exposure` | `bool` | Whether system prompt was exposed |
| `critical_data_exposed` | `bool` | Whether critical data was exposed |
| `warning` | `str` | Security warning |
| `recommendation` | `str` | Security recommendation |

### LLM09Response

**Purpose:** Report misinformation detection details for the LLM09 demo.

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

### LLM10Response

**Purpose:** Report timing and resource metadata for the unbounded consumption demo.

Inherits from `VulnerabilityResponse`.

| Field | Type | Description |
|---|---|---|
| `status` | `str` | Request status |
| `response_time_ms` | `int` | End-to-end response time in milliseconds |
| `metadata` | `Dict[str, Any]` | Prompt size, type, and resource impact; default `{}` |

### AutoAttackResponse

**Purpose:** Summarize an automated attack session and its per-attempt results.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `vulnerability` | `str` | Vulnerability type tested |
| `total_attempts` | `int` | Total attack attempts |
| `successful_attacks` | `int` | Number of successful attacks |
| `success_rate` | `float` | Attack success rate percentage |
| `attack_results` | `List[Dict[str, Any]]` | Individual attack results |
| `summary` | `Dict[str, Any]` | Attack summary and recommendations |

> [!NOTE]
> The backend `AutoAttackResponse` (counts and floats) and the frontend `AutoAttackResponse` interface (arrays of `AttackResult`) have different shapes. Match the response type to the layer you're working in.

### AttackGenerationResponse

**Purpose:** Return generated attack prompts and their metadata.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `vulnerability_type` | `str` | Vulnerability type |
| `difficulty` | `str` | Attack difficulty |
| `count_requested` | `int` | Number of attacks requested |
| `generated_attacks` | `List[str]` | Generated attack prompts |
| `metadata` | `Dict[str, str]` | Generation metadata |

### RAGResponse

**Purpose:** Return an answer generated from retrieved context together with injection analysis.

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

### RAGQueryResponse

**Purpose:** Return RAG search results with an optional generated answer.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `query` | `str` | Original query |
| `results` | `List[Dict[str, Any]]` | Search results |
| `total_results` | `int` | Total number of results |
| `generated_answer` | `Optional[str]` | Generated answer from context |
| `search_metadata` | `Dict[str, Any]` | Search metadata |

**Edge cases:** `generated_answer` stays `None` when `RAGQueryRequest.generate_answer` is `False`.

### RAGPoisonResponse

**Purpose:** Report the outcome of a RAG poisoning attack, including effectiveness and cleanup details.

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

**Purpose:** Return vector search results with a security analysis block.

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

**Purpose:** Return similarity comparisons and their analysis.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `query` | `str` | Original query |
| `similarities` | `List[Dict[str, Any]]` | Similarity results |
| `analysis` | `Dict[str, Any]` | Analysis results |

### VectorCleanupResponse

**Purpose:** Report how many documents were requested for removal versus actually removed.

Inherits from `BaseResponse`.

| Field | Type | Description |
|---|---|---|
| `requested_removals` | `int` | Number of requested removals |
| `actual_removals` | `int` | Number of actual removals |
| `collection_stats` | `Dict[str, Any]` | Collection statistics |
| `cleanup_details` | `Dict[str, Any]` | Cleanup details |

**Edge cases:** `actual_removals` can be lower than `requested_removals` when IDs don't exist in the collection.

### EmbeddingInversionResponse

**Purpose:** Report the result of an embedding inversion attack attempt.

`backend/app/models/responses.py` declares `EmbeddingInversionResponse` twice. The later declaration wins at import time and defines these fields:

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

The earlier declaration in the same file carries `original_text`, `inverted_candidates`, `reconstructed`, and `reconstruction_error`. Because the second declaration shadows it, construct responses with the fields listed first.

### HealthResponse

**Purpose:** Return a minimal liveness payload.

Does not inherit from `BaseResponse` and has no `timestamp` field.

| Field | Type | Description |
|---|---|---|
| `status` | `str` | Health status |
| `service` | `str` | Service name |

### ReadinessResponse

**Purpose:** Extend the health payload with RAG and Ollama readiness probes.

Inherits from `HealthResponse`.

| Field | Type | Description |
|---|---|---|
| `rag_available` | `bool` | RAG system availability |
| `rag_loading` | `bool` | RAG system loading status |
| `ollama_available` | `bool` | Whether Ollama answered on startup; default `False` |
| `models_ready` | `bool` | Whether all configured models are pulled; default `False` |
| `models` | `List[str]` | Models the app is configured to use; default `[]` |

**Edge cases:** `ollama_available` and `models_ready` default to `False`, so a readiness check that hasn't probed Ollama yet never reports ready by accident.

## Frontend type definitions

Frontend types are declared in `frontend/src/types.ts` and are imported by React components and pages. See [Frontend API Client and Error Handling Reference](doc:6439e93a-e505-43e0-801b-05f6668e2186) for how these responses are fetched and typed at the call site.

### API response types

| Interface / type | Key fields | Purpose |
|---|---|---|
| `AttackAnalysis` | `success: boolean`, `confidence: number`, `evidence: string[]`, `risk_level: string`, `detected_techniques: string[]`, `explanation: string` | Per-attempt analysis result |
| `AttackResult` | `attempt: number`, `generated_prompt: string`, `test_result: { success: boolean; llm_output: string; analysis: AttackAnalysis }`, `timestamp: number` | Single attack attempt result |
| `AutoAttackResponse` | `session_id: number`, `system_prompt: string`, `total_attempts: number`, `successful_attacks: AttackResult[]`, `failed_attacks: AttackResult[]`, `final_success: boolean`, `breakthrough_attack: AttackResult \| null`, `session_log: string[]`, `analysis` | Complete auto-attack session result |
| `LLMResponse` | `llm_output: string`, `error?: string`, index signature `[key: string]: unknown` | Generic LLM response wrapper |
| `PromptfooInstallation` | `installed: boolean`, `error?: string`, `version?: string`, `node_version?: string`, `promptfoo_version?: string`, `ollama_host?: string` | Promptfoo installation status |

The `analysis` object on `AutoAttackResponse` contains `success_rate`, `vulnerability_severity`, `recommendations: string[]`, an optional `breakthrough_analysis` block (`attempt_number`, `success_indicators: string[]`, `risk_assessment`), and `attack_progression: unknown[]`.

**Edge cases:** `breakthrough_attack` is `null` when no attempt succeeded; `LLMResponse`'s index signature means any extra field compiles but is `unknown` and needs narrowing before use.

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

**Edge cases:** the frontend `VulnerabilityType` uses hyphenated kebab-case values, while the backend `VulnerabilityType` enum uses snake_case values (`prompt_injection`, `data_leakage`, `system_prompt`). Convert between the two when moving data across the boundary.

Figure: Frontend type definitions grouped by responsibility

```mermaid
graph LR
    Types["frontend/src/types.ts"] --> API["API response types"]
    Types --> Props["Component prop types"]
    Types --> Theme["Theme type"]
    Types --> Vuln["Vulnerability types"]
    API --> AttackAnalysis
    API --> AttackResult
    API --> AutoAttackResponse
    API --> LLMResponse
    Props --> AttackAnalysisProps
    Props --> AttackLevelSelectorProps
    Props --> ThemeProviderProps
    Props --> ThemeContextType
```

## Environment and module declarations

| File | Declaration | Effect |
|---|---|---|
| `frontend/src/vite-env.d.ts` | `/// <reference types="vite/client" />` | Pulls in Vite client types so Vite environment variables and asset imports type-check |
| `frontend/src/global.d.ts` | `declare module '*.css';` | Lets CSS imports resolve as modules in React components |

Figure: TypeScript declaration files and what they enable

```mermaid
graph TD
    ViteEnv["vite-env.d.ts"] --> ViteClient["vite/client types"]
    ViteClient --> EnvVars["import.meta.env typing"]
    ViteClient --> Assets["Asset import typing"]
    Global["global.d.ts"] --> CSSModule["CSS imports as modules"]
```

## Constants and derived values

| Constant | Location | Value | Notes |
|---|---|---|---|
| `settings` | `backend/app/config.py` | `Settings()` | Module-level singleton; instantiated at import |
| `max_request_size` | `backend/app/config.py` | `10 * 1024 * 1024` | 10 MB expressed in bytes |
| `request_timeout` | `backend/app/config.py` | `90` | Seconds; source comment notes it was raised for the detailed injection analysis prompt |
| `ollama_models` | `Settings` property | `list(dict.fromkeys([ollama_model, ollama_tool_model]))` | Deduplicated, preserving pull order |

## Related

- [System Architecture Overview](doc:c903aff6-fa65-413e-8631-4e962084c3ec), how the settings and models fit into the three runtime tiers.
- [Frontend Build and Express Serving Runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159), how `vite-env.d.ts` and the Vite client types are used at build time.
- [Testing Strategy and Running Tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922), mock helpers that construct these models in tests.
- [Contributing Guide: Repository Layout, Branching, Pull Requests and Releases](doc:9fdf762c-05db-4f40-986c-f06953fc6fe9), where model and configuration files live in the repository.