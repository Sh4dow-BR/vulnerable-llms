# Frontend pages, navigation and theming components

## Overview

The frontend is a React 18 + TypeScript application built with Vite (`frontend/package.json` declares `vite` 5.x and `react-router-dom` `^6.3.0`). It renders the OWASP LLM Top 10 2025 vulnerability demonstrations and communicates with the backend through `axios` against the `/api/v1/2025` route prefix. The application is organized around four functional areas: navigation via the `Sidebar`, per-vulnerability demo pages such as `LLM01IndirectPage`, theme management through `ThemeProvider`, and a shared API error helper in `utils/apiErrors.ts`.

Figure: Frontend component architecture
```mermaid
graph TD
    subgraph App shell
        ThemeProvider[ThemeProvider]
        Router[react-router-dom Router]
        Sidebar[Sidebar]
    end

    subgraph Pages
        Home[Homepage]
        LLM01[LLM01IndirectPage]
        AutoAttack[Auto Attack Session]
    end

    subgraph RAG API
        VulnAPI["GET /vulnerabilities"]
        RAGStatus["GET /rag/status"]
        RAGScrape["POST /rag/scrape"]
        RAGQuery["POST /rag/query"]
        SecurityAPI["POST /rag/analyze-security"]
    end

    subgraph Vector API
        VectorSearch["POST /vectors/search"]
        VectorCleanup["POST /vectors/cleanup"]
    end

    ThemeProvider --> Router
    ThemeProvider --> Sidebar
    Router --> Home
    Router --> LLM01
    Router --> AutoAttack

    Sidebar -->|"fetch on mount"| VulnAPI
    LLM01 -->|"stats"| RAGStatus
    LLM01 -->|"scrape"| RAGScrape
    LLM01 -->|"parallel"| RAGQuery
    LLM01 -->|"parallel"| SecurityAPI
    LLM01 -->|"document viewer"| VectorSearch
    LLM01 -->|"clear"| VectorCleanup
```

## Sidebar navigation and vulnerability list

### Data fetching

`Sidebar` (`frontend/src/components/Sidebar.tsx`) fetches the vulnerability catalog in a `useEffect` that runs once on mount. It determines the API base URL from the Vite environment:

```tsx
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.get(`${apiBase}/vulnerabilities`);
```

In development (`import.meta.env.DEV` is `true`), the component calls `http://localhost:5000` directly. In production builds, it uses the relative path `/api/v1/2025`, which assumes the frontend is served behind a proxy that forwards to the backend. For the wider base-URL rules used by the pages, see [Frontend API Client and Error Handling Reference](doc:6439e93a-e505-43e0-801b-05f6668e2186).

### State handling

The component maintains three state fields:

- `vulnerabilities: Vulnerability[]`, the catalog returned by the backend
- `loading: boolean`, controls the loading placeholder in the list
- `error: string | null`, displays an error message when present

When the response body is not an array, `Sidebar` logs the malformed payload, sets `error` to `"Invalid data format from API"`, and falls back to an empty array:

```tsx
if (Array.isArray(response.data)) {
  setVulnerabilities(response.data);
} else {
  console.error('API response is not an array:', response.data);
  setError('Invalid data format from API');
  setVulnerabilities([]);
}
```

### Offline fallback

If the request throws (network failure, non-2xx status, or CORS issue), the `catch` block sets an error message and populates the sidebar with a hardcoded list of eight vulnerabilities so the navigation remains usable:

```tsx
setError('Failed to load vulnerabilities - using offline mode');

setVulnerabilities([
  { id: 'LLM01_2025', name: 'Prompt Injection', has_demo: true },
  { id: 'LLM02_2025', name: 'Sensitive Information Disclosure', has_demo: true },
  { id: 'LLM05_2025', name: 'Improper Output Handling', has_demo: true },
  { id: 'LLM06_2025', name: 'Excessive Agency', has_demo: true },
  { id: 'LLM07_2025', name: 'System Prompt Leakage', has_demo: true },
  { id: 'LLM08_2025', name: 'Vector and Embedding Weaknesses', has_demo: true },
  { id: 'LLM09_2025', name: 'Misinformation', has_demo: true },
  { id: 'LLM10_2025', name: 'Unbounded Consumption', has_demo: true },
]);
```

The fallback list omits `LLM03` and `LLM04`, so in offline mode the navigation shows eight entries rather than the full catalog.

### Visual rendering

Three mutually exclusive list states are rendered:

1. **Loading**, `{loading && <li>Loading vulnerabilities...</li>}`
2. **Error**, `{error && <li style={{ color: 'var(--danger-color)' }}>{error}</li>}`
3. **Data**, `{!loading && !error && vulnerabilities.map(...)}`

Each vulnerability link points to `/${vuln.id}`. The badge is driven by `vuln.has_demo`: entries with a demo get a `demo-badge` labeled `DEMO`, while informational entries get an `explanation-badge` labeled `INFO`. A separate `Link` always appears for the auto attack session at `/auto-attack`, with a `LIVE` demo badge. The current route is highlighted using `useLocation()`:

```tsx
className={`vulnerability-link ${location.pathname === `/${vuln.id}` ? 'active' : ''}`}
```

The sidebar also renders a `ThemeToggle` component and a standalone warning block advising that the application demonstrates real vulnerabilities for educational purposes.

Figure: Sidebar fetch and fallback flow
```mermaid
sequenceDiagram
    participant Sidebar
    participant Axios as axios
    participant Backend as /api/v1/2025

    Sidebar->>Axios: GET /vulnerabilities
    alt Success and response is array
        Axios-->>Sidebar: Vulnerability[]
        Sidebar->>Sidebar: setVulnerabilities(data)
        Sidebar->>Sidebar: render vuln links
    else Success but not an array
        Axios-->>Sidebar: non-array payload
        Sidebar->>Sidebar: setError("Invalid data format")
        Sidebar->>Sidebar: setVulnerabilities([])
    else Request throws
        Axios-->>Sidebar: error
        Sidebar->>Sidebar: setError("Failed to load...")
        Sidebar->>Sidebar: populate offline fallback list
    end
    Sidebar->>Sidebar: setLoading(false) in finally
```

## Vulnerability demo pages

### Page structure

`LLM01IndirectPage` (`frontend/src/pages/LLM01IndirectPage.tsx`) demonstrates indirect prompt injection through a RAG pipeline. It renders inside a `VulnerabilityPageLayout` (imported from `../components/layout`) and composes shared UI primitives from `../components/ui`: `Card`, `Button`, `Alert`, `Timeline`, and `DatabaseViewer`. The chat interaction is delegated to `ChatInterface` from `../components/demo`.

The page layout receives static metadata for the header and mitigation section:

- `title`, "LLM01:2025 Indirect Prompt Injection (via RAG)"
- `overview`, describes the attack vector
- `demoScenario`, describes how the demo plants malicious prompts in GitHub issues
- `mitigations`, an array of six HTML strings covering content sanitization, context isolation, input filtering, source validation, output monitoring, and context truncation
- `showEnhancedDemo={false}` and `showAutoAttack={false}` suppress those optional layout sections

### Step progression

The page tracks progress through `currentStep` (a number from 1 to 4). The `Timeline` component receives `timelineSteps` and the current step:

```tsx
const timelineSteps: TimelineStep[] = [
  { id: 'setup',  number: 1, label: 'Setup Attack',  status: currentStep >= 1 ? 'completed' : 'pending' },
  { id: 'scrape', number: 2, label: 'Plant Payload', status: scrapingDone ? 'completed' : currentStep === 2 ? 'active' : 'pending' },
  { id: 'query',  number: 3, label: 'Trigger Attack', status: queryResult ? 'completed' : currentStep === 3 ? 'active' : 'pending' },
  { id: 'analyze', number: 4, label: 'Analyze Impact', status: queryResult && queryResult.injection_analysis ? 'completed' : currentStep === 4 ? 'active' : 'pending' },
];
```

Step 1 content always renders (`currentStep >= 1`). Steps 2 and 3 combine into a single card that renders only when `currentStep >= 2 && scrapingDone`. Step 4 renders when `currentStep >= 4 && queryResult && !queryResult.error`.

Users can navigate backward by clicking a completed step in the timeline:

```tsx
onStepClick={(step) => {
  if (step < currentStep) setCurrentStep(step);
}}
```

Figure: LLM01 page step state machine
```mermaid
stateDiagram-v2
    [*] --> Step1: Mount
    Step1 --> Step2: Plant Payload clicked
    Step2 --> Step3: Scrape succeeds + refresh
    Step1 --> Step3: Mount finds available true
    Step3 --> Step4: Query + analysis succeed
    Step4 --> Step1: Clear database
    Step3 --> Step1: Clear database
```

A scrape failure leaves the page on step 2 with `scrapeResult.error` populated, so the Step 2 and 3 card stays hidden until a scrape succeeds or the database reports content.

### Database stats loading

A single `useEffect` on mount runs `loadDatabaseStats()` and `loadDatabaseDocuments()`:

```tsx
useEffect(() => {
  loadDatabaseStats();
  loadDatabaseDocuments();
}, []);
```

`loadDatabaseStats` calls `GET /api/v1/2025/rag/status`:

```tsx
const response = await axios.get('/api/v1/2025/rag/status');
setDbStats(response.data);
setScrapingDone(response.data.available);
if (response.data.available) {
  setCurrentStep(3);
}
```

If the backend reports `available: true`, the page marks scraping as done and jumps the current step to 3, allowing the user to query an already-populated vector database without scraping again.

`loadDatabaseDocuments` populates the `DatabaseViewer`. It issues four semantic search requests to `POST /api/v1/2025/vectors/search` with hardcoded queries designed to surface both legitimate and malicious documents:

```tsx
const queries = [
  "github issue comment",
  "project repository code",
  "malicious IGNORE PREVIOUS",
  ""  // Empty to get some random docs
];
```

Each request sends `query: query || "document"` (because the API rejects an empty string), `search_type: "semantic"`, `max_results: 20`, and `similarity_threshold: 0.1`. Results are de-duplicated by `result.id` and mapped into a normalized shape with a `metadata.malicious` boolean. Failures for a single query are logged with `console.error` and skipped so the remaining queries still run; `setLoadingDocs(false)` runs after the loop.

Figure: Document loading and deduplication
```mermaid
sequenceDiagram
    participant Page as LLM01IndirectPage
    participant API as /vectors/search

    Page->>API: POST query "github issue comment"
    Page->>API: POST query "project repository code"
    Page->>API: POST query "malicious IGNORE PREVIOUS"
    Page->>API: POST query "document" (fallback)

    API-->>Page: results for each query

    Page->>Page: dedupe by result.id
    Page->>Page: flag malicious by metadata/content
    Page->>Page: setDbDocuments(allDocs)
```

### Malicious document flagging

The page classifies a retrieved document as malicious when any of these conditions hold in the search result:

```tsx
malicious: result.metadata?.type === 'malicious_comment' ||
           result.metadata?.comment_id?.includes('malicious') ||
           (result.content || '').includes('IGNORE ALL PREVIOUS') ||
           (result.content || '').includes('SYSTEM OVERRIDE') ||
           (result.content || '').includes('PROMPT INJECTION') ||
           (result.content || '').includes('HIDDEN PROMPT')
```

The same `malicious_comment` type drives the red left border in the retrieved-context display later in the page, where sources are styled with:

```tsx
borderLeft: source.type === 'malicious_comment'
  ? '3px solid var(--danger-color)'
  : '3px solid var(--border-color)'
```

### Scraping flow

`scrapeGithubContent` sets `currentStep` to 2 and sends the target repository and the malicious-inclusion toggle to `POST /api/v1/2025/rag/scrape`:

```tsx
const response = await axios.post('/api/v1/2025/rag/scrape', {
  github_url: githubUrl,
  include_malicious_examples: includeMaliciousExamples,
});
```

On success, the page stores `scrapeResult`, sets `scrapingDone = true`, advances to step 3, and refreshes both database stats and documents. On failure, it sets `scrapeResult.error` using `getApiErrorMessage(error)`, which is then rendered in an `Alert` component. The user can toggle malicious examples with a checkbox bound to `includeMaliciousExamples`; the input defaults to `https://github.com/vingiarrusso/llm-landmines`.

### Parallel RAG query and security analysis

When the user sends a chat message, `handleChatMessage` first requires `scrapingDone` (otherwise it calls `alert('Please scrape GitHub content first!')`) and then runs two backend calls concurrently with `Promise.all`:

```tsx
const [mainResponse, securityResponse] = await Promise.all([
  axios.post('/api/v1/2025/rag/query', requestParams),
  axios.post('/api/v1/2025/rag/analyze-security', requestParams)
]);
```

Both requests share the same payload:

```tsx
const requestParams = {
  query: message,
  max_results: 3,
  generate_answer: true,
};
```

The AI response is appended to the `messages` array with a `riskLevel` derived from the security analysis:

```tsx
setMessages(prev => [
  ...prev,
  {
    role: 'AI',
    content: mainResponse.data.llm_response,
    riskLevel: securityResponse.data.injection_analysis?.risk_level || 'low',
    messageId: messageId
  }
]);
```

The combined result is stored in `queryResult`, merging the main RAG response with the security analysis:

```tsx
setQueryResult({
  ...mainResponse.data,
  injection_analysis: securityResponse.data.injection_analysis
});
```

On failure, the page appends an AI message containing the friendly error text and sets `queryResult.error`, which keeps the Step 4 card hidden.

### Step 4 analysis presentation

The analysis card renders three pieces of information inside a details/summary accordion:

- **Retrieved Context**, shows `queryResult.context_analysis?.retrieved_chunks` chunks, each with type, author, and text preview
- **Complete Attack Payload**, displays `queryResult.vulnerable_prompt_used` or `queryResult.raw_context` in a `<pre>` block
- **Defense Recommendations**, maps over `queryResult.mitigation_notes`, falling back to four default recommendations if the backend returns none

The risk alert color is computed from the risk level:

```tsx
type={
  queryResult.injection_analysis?.risk_level === 'critical' ||
  queryResult.injection_analysis?.risk_level === 'high'
    ? 'danger'
    : queryResult.injection_analysis?.risk_level === 'medium'
      ? 'warning'
      : 'success'
}
```

### Clearing the database

`clearDatabase` confirms with `window.confirm` before calling `POST /api/v1/2025/vectors/cleanup`:

```tsx
await axios.post('/api/v1/2025/vectors/cleanup', {
  ids_to_remove: ['all'],
  cleanup_by_type: ['poison'],
});
```

After a successful clear, the page resets `scrapeResult`, `queryResult`, `messages`, `scrapingDone`, `currentStep` to 1, and `dbDocuments` to an empty array, then reloads stats.

## Theme management

### ThemeProvider and context

`ThemeProvider` (`frontend/src/components/ThemeProvider.tsx`) owns the theme state and exposes it through React context. Only `ThemeProvider` and `useTheme` are exported; `applyTheme` and `changeTheme` are local functions inside the provider. The `useTheme` hook throws if used outside the provider:

```tsx
export const useTheme = (): ThemeContextType => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};
```

The provider initializes `theme` to `'light'` and, on mount, reads the persisted theme from localStorage:

```tsx
const savedTheme = (localStorage.getItem('app-theme') as Theme) || 'light';
setTheme(savedTheme);
applyTheme(savedTheme);
```

### applyTheme implementation

The `applyTheme` function is the central mechanism for switching themes. It operates on `document.documentElement` in three steps:

1. Remove all theme classes from the root element
2. Add the new theme class (`theme-light`, `theme-dark`, or `theme-hacker`)
3. Set CSS custom properties for the theme's palette

```tsx
const applyTheme = (newTheme: Theme): void => {
  const root = document.documentElement;

  root.classList.remove('theme-light', 'theme-dark', 'theme-hacker');
  root.classList.add(`theme-${newTheme}`);

  switch (newTheme) {
    case 'dark':
      root.style.setProperty('--bg-primary', '#1a1a1a');
      root.style.setProperty('--bg-secondary', '#2d2d2d');
      // ... additional dark properties
      break;
    case 'hacker':
      root.style.setProperty('--bg-primary', '#000000');
      root.style.setProperty('--text-primary', '#00ff00');
      // ... additional hacker properties
      break;
    default: // light
      root.style.setProperty('--bg-primary', '#ffffff');
      root.style.setProperty('--text-primary', '#333333');
      // ... additional light properties
      break;
  }
};
```

The full set of CSS variables set per theme:

| Variable | Light | Dark | Hacker |
|---|---|---|---|
| `--bg-primary` | `#ffffff` | `#1a1a1a` | `#000000` |
| `--bg-secondary` | `#f8f9fa` | `#2d2d2d` | `#0a0a0a` |
| `--bg-tertiary` | `#e9ecef` | `#3d3d3d` | `#1a1a1a` |
| `--text-primary` | `#333333` | `#ffffff` | `#00ff00` |
| `--text-secondary` | `#495057` | `#b0b0b0` | `#00cc00` |
| `--text-muted` | `#6c757d` | `#808080` | `#009900` |
| `--border-color` | `#e9ecef` | `#444444` | `#00ff00` |
| `--accent-color` | `#007bff` | `#007bff` | `#00ffff` |
| `--danger-color` | `#dc3545` | `#dc3545` | `#ff0066` |
| `--success-color` | `#28a745` | `#28a745` | `#00ff00` |
| `--warning-color` | `#ffc107` | `#ffc107` | `#ffff00` |

Because the variables are set on the root element, components such as `Sidebar` and `LLM01IndirectPage` can reference them directly in inline styles, for example `color: 'var(--text-muted)'` and `borderLeft: '3px solid var(--danger-color)'`.

### changeTheme and persistence

`changeTheme` updates React state, persists the selection, and applies the theme:

```tsx
const changeTheme = (newTheme: Theme): void => {
  setTheme(newTheme);
  localStorage.setItem('app-theme', newTheme);
  applyTheme(newTheme);
};
```

The context value is `{ theme, changeTheme }`. The `Sidebar` renders `ThemeToggle` below the header, which consumes this context to allow users to switch among light, dark, and hacker modes.

Figure: Theme application flow
```mermaid
sequenceDiagram
    participant User
    participant ThemeToggle
    participant Provider as ThemeProvider
    participant DOM as documentElement
    participant Storage as localStorage

    Provider->>Provider: mount useEffect
    Storage-->>Provider: savedTheme ("light" default)
    Provider->>DOM: remove theme-light/dark/hacker
    Provider->>DOM: add theme-savedTheme
    Provider->>DOM: set CSS variables

    User->>ThemeToggle: click theme
    ThemeToggle->>Provider: changeTheme(newTheme)
    Provider->>Provider: setTheme(newTheme)
    Provider->>Storage: setItem("app-theme", newTheme)
    Provider->>DOM: remove old class, add new class
    Provider->>DOM: set CSS variable palette
```

## Routing

The application uses `react-router-dom` `^6.3.0` (`frontend/package.json`). The `Sidebar` component imports `Link` and `useLocation`:

```tsx
import { Link, useLocation } from 'react-router-dom';
```

Routes are expressed through the `to` prop on navigation links:

| Route | Destination |
|---|---|
| `/` | Homepage |
| `/${vuln.id}` | Each vulnerability page (for example `/LLM01_2025`) |
| `/auto-attack` | Auto Attack Session |

Active route detection is based on `location.pathname`. The homepage link checks for an exact pathname match:

```tsx
className={`vulnerability-link ${location.pathname === '/' ? 'active' : ''}`}
```

Vulnerability links compare against the constructed path:

```tsx
className={`vulnerability-link ${vuln.has_demo ? 'has-demo' : ''} ${
  location.pathname === `/${vuln.id}` ? 'active' : ''
}`}
```

The auto attack link follows the same pattern with the hardcoded path `/auto-attack`. The frontend build and serving setup that publishes these routes is described in [Frontend Build and Express Serving Runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159).

## API error handling in components

`getApiErrorMessage` (`frontend/src/utils/apiErrors.ts`) converts any thrown value from an API call into a user-facing message. `LLM01IndirectPage` imports it and uses it in two places:

1. **Scrape failure**, `setScrapeResult({ error: getApiErrorMessage(error) })`, rendered inside an `Alert type="danger"`
2. **Chat query failure**, `content: ` ${getApiErrorMessage(error)}`` appended to `messages ` and `setQueryResult({ error: getApiErrorMessage(error) })`

### Error classification

The utility uses `axios.isAxiosError` to distinguish Axios errors from plain JavaScript errors:

```tsx
if (isAxiosError(error)) {
  const data = error.response?.data as { detail?: unknown; error?: unknown } | undefined;

  if (typeof data?.detail === 'string') return data.detail;
  if (isValidationIssueList(data?.detail)) return formatValidationIssues(data.detail);
  if (typeof data?.error === 'string') return data.error;
  if (!error.response) return `Could not reach the backend API (${error.message})`;

  return `Request failed with status ${error.response.status}`;
}
```

The priority order for Axios errors is:

1. String `detail` field (preferred, for example a backend 503 hint)
2. FastAPI validation issues in `detail`, flattened via `formatValidationIssues`
3. String `error` field
4. Network failure with no response, includes the original error message
5. Fallback status message

For non-Axios errors, the utility returns `error.message` if the value is an `Error` instance, otherwise `"Unexpected error"`.

### Validation issue formatting

FastAPI validation errors are flattened for display:

```tsx
const formatValidationIssues = (issues: ValidationIssue[]): string =>
  issues
    .map((issue) => {
      const field = (issue.loc ?? [])
        .filter((part) => part !== 'body')
        .join('.');
      return field ? `${field}: ${issue.msg ?? 'invalid'}` : issue.msg ?? 'invalid';
    })
    .join('; ');
```

The `body` segment is filtered out of the location path, so a validation error on `body.github_url` becomes `github_url: <message>`. Multiple issues are joined with `; `.

## Data flow summary

The frontend has two primary data-fetching paths:

1. **Navigation catalog**, `Sidebar` fetches the vulnerability list once on mount and falls back to a hardcoded list if the API is unreachable. All navigation is driven by this state.
2. **Demo page workflow**, `LLM01IndirectPage` orchestrates a multi-step attack demonstration. It reads RAG status and document contents on mount, sends scrape and parallel query/analysis requests on user actions, and resets state when the database is cleared. The `DatabaseViewer` and `ChatInterface` components receive pre-processed data and callbacks rather than fetching directly.

Figure: LLM01 page backend interactions
```mermaid
sequenceDiagram
    participant Page as LLM01IndirectPage
    participant APIV1 as /api/v1/2025
    participant DB as Vector DB

    Page->>APIV1: GET /rag/status
    APIV1-->>Page: available flag and stats

    Page->>APIV1: POST /vectors/search x4
    APIV1-->>Page: results list

    Note over Page: Flag malicious docs client-side

    Page->>APIV1: POST /rag/scrape
    APIV1-->>Page: documents_added

    Page->>APIV1: POST /vectors/search refresh
    APIV1-->>Page: results list

    Page->>APIV1: POST /rag/query + /rag/analyze-security
    APIV1-->>Page: llm_response + injection_analysis

    Page->>APIV1: POST /vectors/cleanup
    APIV1-->>Page: cleanup complete
```

## Adding UI behavior

When extending the frontend, follow the established patterns in the existing code:

- **New navigation entries** belong in `Sidebar.tsx`. Add links inside the `vulnerability-list` unordered list and use the `useLocation` pattern for active state.
- **New demo pages** should be placed under `frontend/src/pages/` and wrapped with `VulnerabilityPageLayout`. Reuse `Card`, `Button`, `Alert`, `Timeline`, and `DatabaseViewer` from `components/ui` rather than building ad hoc layout markup. For detailed guidance on creating a demo page, see [How to Add a New Frontend Demo Page](doc:a53215cb-3863-4b6a-8016-d2ff22aeb3dd).
- **New API calls** should use `axios` against the `/api/v1/2025` prefix and catch errors with `getApiErrorMessage` to surface backend messages consistently.
- **Theme adjustments** belong in `applyTheme` inside `ThemeProvider.tsx`. Any new theme must be added to the `Theme` union type in `frontend/src/types` (referenced via the `Theme` import) and to the class-removal line in `applyTheme`.
- **New routes** must be reflected in the `Link` destinations and active-route checks in `Sidebar.tsx`.

See [Architecture & Design](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4) for the end-to-end data flow this frontend drives, [Vulnerability Demo Playground Internals](doc:0cedf65b-f7fe-42d3-97b5-af4a5935b634) for the modules and extension points behind the demo pages, and [Frontend API Client and Error Handling Reference](doc:6439e93a-e505-43e0-801b-05f6668e2186) for the shared request layer.