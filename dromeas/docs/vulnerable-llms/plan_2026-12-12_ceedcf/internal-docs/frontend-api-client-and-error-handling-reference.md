# Frontend client and error handling reference

This page covers the shared layer the React pages use to talk to the FastAPI backend: how the base URL is resolved in development vs production, the Axios call pattern every page follows, the guard used when an endpoint returns a non-array payload, and `getApiErrorMessage` from `frontend/src/utils/apiErrors.ts`, which turns any thrown value into a user-readable message.

The examples come from `frontend/src/components/Sidebar.tsx` and `frontend/src/pages/LLM01IndirectPage.tsx`. For how the built bundle is served and proxied, see [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159).

## Request flow at a glance

The sequence below shows the request, the response-shape guard, and the `getApiErrorMessage` path used by `Sidebar.tsx` and `LLM01IndirectPage.tsx`.

Figure: Request, guard and error-message flow for a frontend page
```mermaid
sequenceDiagram
    participant Page as React page
    participant Ax as axios
    participant API as FastAPI "/api/v1/2025"
    participant Err as getApiErrorMessage
    Page->>Page: setLoading(true), setError(null)
    Page->>Ax: get/post with apiBase path
    Ax->>API: HTTP request
    alt 2xx response
        API-->>Ax: response.data
        Ax-->>Page: setState("response.data")
        Page->>Page: Array.isArray guard if a list is expected
    else Request rejected
        API-->>Ax: detail / validation list / error
        Ax-->>Page: throw AxiosError
        Page->>Err: getApiErrorMessage(error)
        Err-->>Page: formatted string
        Page->>Page: setError(msg) and apply fallback
    end
```

## Resolving the backend base URL

`Sidebar.tsx` builds the base URL from Vite's `import.meta.env.DEV` flag so the same component works against the local backend and behind the Express server.

| `import.meta.env.DEV` | `apiBase` value |
| --- | --- |
| `true` (dev server on port 3000) | `http://localhost:5000/api/v1/2025` |
| `false` (built bundle served by Express) | `/api/v1/2025` |

```ts
// frontend/src/components/Sidebar.tsx
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.get(`${apiBase}/vulnerabilities`);
```

Pages without the DEV switch call the relative path directly, which works because both the Vite dev server and Express serve the frontend on the same origin as `/api/v1/2025`:

```ts
// frontend/src/pages/LLM01IndirectPage.tsx
const response = await axios.get('/api/v1/2025/rag/status');
const response = await axios.post('/api/v1/2025/rag/scrape', {
  github_url: githubUrl,
  include_malicious_examples: includeMaliciousExamples,
});
```

> [!NOTE]
> `Sidebar.tsx` is the only provided file that computes `apiBase` from `import.meta.env.DEV`. The demo pages call relative `/api/v1/2025/...` paths.

## Shared axios call pattern

Every handler follows the same shape. Reuse it instead of inventing a new one:

1. Set the loading flag and clear the previous error before the request.
2. `await axios.get(...)` or `axios.post(...)` against the `/api/v1/2025/...` path.
3. On success, store the payload in state, guard the shape first if you expect a list.
4. In `catch`, run the error through `getApiErrorMessage(error)` and write the result to state, or log it if the failure is decorative.
5. Reset the loading flag, in `finally` or after the `try`/`catch`.

```ts
// frontend/src/pages/LLM01IndirectPage.tsx — scrapeGithubContent
setLoading(true);
setCurrentStep(2);
try {
  const response = await axios.post('/api/v1/2025/rag/scrape', {
    github_url: githubUrl,
    include_malicious_examples: includeMaliciousExamples,
  });
  setScrapeResult(response.data);
  setScrapingDone(true);
  setCurrentStep(3);
  await loadDatabaseStats();
  await loadDatabaseDocuments();
} catch (error) {
  console.error('Error scraping content:', error);
  setScrapeResult({ error: getApiErrorMessage(error) });
}
setLoading(false);
```

The same handler pattern covers parallel calls. `handleChatMessage` fans out with `Promise.all` and routes a rejection through the same helper:

```ts
const [mainResponse, securityResponse] = await Promise.all([
  axios.post('/api/v1/2025/rag/query', requestParams),
  axios.post('/api/v1/2025/rag/analyze-security', requestParams)
]);
```

Outside the shared helper, where a page still handles an error inline, it only logs, for example `loadDatabaseStats` and `clearDatabase` in `LLM01IndirectPage.tsx` call `console.error(...)` and leave the existing state untouched so the page keeps rendering.

## Response-shape guards

`Sidebar.tsx` doesn't trust the payload to be an array. If `axios.get` resolves with something else, it logs the value, sets an error message and falls back to an empty list so the `vulnerabilities.map(...)` in the render body can't throw:

```ts
if (Array.isArray(response.data)) {
  setVulnerabilities(response.data);
} else {
  console.error('API response is not an array:', response.data);
  setError('Invalid data format from API');
  // Fallback to empty array
  setVulnerabilities([]);
}
```

`LLM01IndirectPage.tsx` uses the equivalent property guard for nested collections: `response.data.results` is checked before iterating, and `result.content || result.text || ''` supplies a default when the field is missing. Apply the same check whenever the render path calls `.map`, `.filter` or `.length` on the payload.

## `getApiErrorMessage` reference

### Purpose

Use `getApiErrorMessage` inside a `catch` block to turn any thrown value from an API call into a single string you can render in an `Alert` or inline error label, without re-implementing response parsing on each page.

### Signature

```ts
// frontend/src/utils/apiErrors.ts
import { isAxiosError } from 'axios';

interface ValidationIssue {
  loc?: Array<string | number>;
  msg?: string;
}

const isValidationIssueList = (value: unknown): value is ValidationIssue[] =>
  Array.isArray(value) && value.every((item) => typeof item === 'object' && item !== null);

const formatValidationIssues = (issues: ValidationIssue[]): string =>
  issues
    .map((issue) => {
      const field = (issue.loc ?? []).filter((part) => part !== 'body').join('.');
      return field ? `${field}: ${issue.msg ?? 'invalid'}` : issue.msg ?? 'invalid';
    })
    .join('; ');

export const getApiErrorMessage = (error: unknown): string => { /* ... */ };
```

`ValidationIssue`, `isValidationIssueList` and `formatValidationIssues` are module-private. `getApiErrorMessage` is the only export.

### Parameters and return

| Name | Type | Description |
| --- | --- | --- |
| `error` | `unknown` | Any value thrown by `axios` (typically an `AxiosError`) or by your own code (an `Error`). |

Returns a `string` that is safe to display. Resolution order:

1. `response.data.detail` is a string → that string.
2. `response.data.detail` is an array of objects → issues flattened by `formatValidationIssues`.
3. `response.data.error` is a string → that string.
4. No `error.response` → `Could not reach the backend API (<error.message>)`.
5. Any other response → `Request failed with status <status>`.
6. Not an Axios error but an `Error` with a non-empty `message` → that `message`.
7. Anything else → `Unexpected error`.

Figure: Precedence inside getApiErrorMessage
```mermaid
graph TD
    A["getApiErrorMessage(error)"] --> B{"isAxiosError?"}
    B -->|yes| C["read response.data"]
    C --> D{"detail is string?"}
    D -->|yes| E["return detail"]
    D -->|no| F{"detail is issue list?"}
    F -->|yes| G["formatValidationIssues"]
    F -->|no| H{"error is string?"}
    H -->|yes| I["return data.error"]
    H -->|no| J{"response missing?"}
    J -->|yes| K["Could not reach the backend API"]
    J -->|no| L["Request failed with status N"]
    B -->|no| M{"Error with message?"}
    M -->|yes| N["return error.message"]
    M -->|no| O["return Unexpected error"]
```

### Usage

`LLM01IndirectPage.tsx` renders the returned string both as an inline alert and as an AI chat message:

```ts
// frontend/src/pages/LLM01IndirectPage.tsx — scrapeGithubContent catch
setScrapeResult({ error: getApiErrorMessage(error) });
```

```ts
// frontend/src/pages/LLM01IndirectPage.tsx — handleChatMessage catch
setMessages(prev => [
  ...prev,
  {
    role: 'AI',
    content: `⚠️ ${getApiErrorMessage(error)}`,
    riskLevel: 'low'
  }
]);
setQueryResult({ error: getApiErrorMessage(error) });
```

The render body then checks the sentinel field: `{scrapeResult?.error && (<Alert type="danger">...)}` and `{currentStep >= 4 && queryResult && !queryResult.error && (...)}`.

### Edge cases

- **Backend unhandled exceptions.** `ErrorHandlingMiddleware` and `global_exception_handler` in `backend/app/middleware/error_handling.py` return status `500` with `{"error": "Internal server error", "type": ..., "detail": ..., "timestamp": ...}`. Because `detail` is a string (`str(exc)`), step 1 matches and the user sees the exception text; the `error` branch is reached only when `detail` is absent or non-string. See [Backend services and middleware components](doc:05607522-dad1-46fe-ab33-30391b9e2641).
- **FastAPI validation errors.** When `detail` is an array, `formatValidationIssues` drops the `body` segment from `loc`, joins the remaining parts with `.` (`"query.max_results"`), and appends `issue.msg`, defaulting to `invalid`. Issues with no remaining field print just the message; multiple issues are joined with `; `.
- **`detail` is an array of primitives.** `isValidationIssueList` requires every item to be a non-null object, so a list of strings fails the type guard and falls through to steps 3–5.
- **Network and CORS failures.** There is no `error.response`, so the message includes the Axios `message`, which helps distinguish an unreachable backend from an HTTP status.
- **Non-Axios throws.** A plain `Error` with a message is passed through verbatim; `new Error('')` and non-`Error` values collapse to `Unexpected error`.
- **Fallback for an unreachable sidebar list.** `Sidebar.tsx` doesn't call `getApiErrorMessage`; in its `catch` it sets `Failed to load vulnerabilities - using offline mode` and replaces state with eight hardcoded `Vulnerability` entries (`LLM01_2025` through `LLM10_2025`) so navigation still works offline.

## Error and fallback conventions

| Convention | Where it's implemented | What to reuse on a new page |
| --- | --- | --- |
| Environment-aware base URL | `Sidebar.tsx` `apiBase` switch | Copy the `import.meta.env.DEV` ternary, or use the relative `/api/v1/2025/...` path |
| Guard list payloads | `Sidebar.tsx` `Array.isArray(response.data)` | Check the shape before storing into an array state |
| User-facing message | `getApiErrorMessage` in `frontend/src/utils/apiErrors.ts` | Never interpolate the raw `error` object into JSX |
| Error sentinel in result state | `setScrapeResult({ error: getApiErrorMessage(error) })` | Store `{ error }` and skip the success branch when it's present |
| Non-blocking failures | `loadDatabaseStats`, `loadDatabaseDocuments`, `clearDatabase` | Log with `console.error` and leave state unchanged |
| Offline fallback list | `Sidebar.tsx` catch block | Provide a static fallback only where navigation must remain usable |

When you add a new demo page, follow [How to add a new frontend demo page](doc:a53215cb-3863-4b6a-8016-d2ff22aeb3dd) and import `getApiErrorMessage` rather than writing a new formatter.

## Related

- [Core components: frontend pages, navigation and theming](doc:00585098-1e93-4e12-90bf-9609330e08b1)
- [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159)
- [Attack and RAG data flow](doc:96e57e48-6d45-4ed4-bc17-ad128378afc4)
- [Technical reference](doc:7db8c3d0-2a99-4ed5-856e-131805976325)