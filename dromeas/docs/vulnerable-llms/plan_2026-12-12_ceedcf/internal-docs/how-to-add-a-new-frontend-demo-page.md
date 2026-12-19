# How to add a new frontend demo page

This guide explains how to add a React page for a new OWASP LLM vulnerability demo. The reference implementation is `frontend/src/pages/LLM01IndirectPage.tsx`. The frontend uses Vite, React, TypeScript, React Router, Axios, and Vitest.

## Prerequisites

- Run the frontend dev server from the `frontend` directory with `npm run dev` (from `frontend/package.json`, the `dev` script runs `vite`; `dev:http` runs `vite --host 0.0.0.0 --port 3000`).
- The backend API is reachable at `/api/v1/2025`, or at `http://localhost:5000/api/v1/2025` when `import.meta.env.DEV` is true.
- The vulnerability already exists in the backend vulnerability metadata so the Sidebar can display a `DEMO` link.

## Page creation flow

The new page receives navigation from the Sidebar, calls backend endpoints, formats errors through `getApiErrorMessage`, and renders inside the shared `VulnerabilityPageLayout`.

Figure: Frontend demo page navigation and API request flow

```mermaid
sequenceDiagram
    participant User
    participant Sidebar
    participant Router
    participant DemoPage
    participant BackendAPI

    Sidebar->>BackendAPI: GET /vulnerabilities
    BackendAPI-->>Sidebar: id, name, has_demo objects
    User->>Sidebar: click demo link
    Sidebar->>Router: navigate to /vulnerabilityId
    Router->>DemoPage: render route element
    DemoPage->>BackendAPI: POST /api/v1/2025/...
    BackendAPI-->>DemoPage: response or error
    DemoPage->>User: render result or getApiErrorMessage(error)
```

## Step 1: Create the page component under `frontend/src/pages`

Start from the shape of `LLM01IndirectPage.tsx`. The page imports the shared layout, UI components, Axios, and the shared error formatter.

The page composes shared components rather than building layout primitives itself.

Figure: Page composition layers

```mermaid
graph TD
    A["LLM99Page"] --> B["VulnerabilityPageLayout"]
    B --> C["Card, Alert, Button"]
    B --> D["Timeline and DatabaseViewer"]
    B --> E["ChatInterface"]
```

Create `frontend/src/pages/LLM99Page.tsx` with a structure like this:

```tsx
import React, { useState } from 'react';
import axios from 'axios';
import { getApiErrorMessage } from '../utils/apiErrors';
import { VulnerabilityPageLayout } from '../components/layout';
import { Card, Button, Alert } from '../components/ui';

const LLM99Page = () => {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);

  const runDemo = async (payload: string) => {
    setLoading(true);

    try {
      const response = await axios.post('/api/v1/2025/rag/custom-demo', {
        query: payload,
      });

      setResult(response.data);
    } catch (error) {
      console.error('Error running demo:', error);
      setResult({ error: getApiErrorMessage(error) });
    } finally {
      setLoading(false);
    }
  };

  return (
    <VulnerabilityPageLayout
      title="LLM99:2025 Custom Vulnerability Demo"
      overview="Describe what the vulnerability is and why it matters."
      demoScenario="Describe the scenario the user will exercise in this page."
      showEnhancedDemo={false}
      showAutoAttack={false}
      mitigations={[
        '<strong>First mitigation:</strong> Describe the first defensive action.',
        '<strong>Second mitigation:</strong> Describe the second defensive action.',
      ]}
    >
      <Card>
        <h3>Run the demo</h3>
        <Button
          variant="danger"
          onClick={() => runDemo('Test input')}
          loading={loading}
          disabled={loading}
        >
          {loading ? 'Running...' : 'Run demo'}
        </Button>

        {result?.error && (
          <Alert type="danger">
            <strong>Error:</strong> {result.error}
          </Alert>
        )}
      </Card>
    </VulnerabilityPageLayout>
  );
};

export default LLM99Page;
```

`LLM01IndirectPage.tsx` passes `showEnhancedDemo={false}` and `showAutoAttack={false}` to `VulnerabilityPageLayout` and adds `Timeline`, `DatabaseViewer`, and `ChatInterface` from `../components/ui` and `../components/demo` when the demo needs a step-by-step, RAG, or chat workflow. It also tracks a `currentStep` value (1 to 4) to gate which cards render, and loads database state on mount with `useEffect`.

## Step 2: Choose the API base URL with `import.meta.env.DEV`

The Sidebar demonstrates the environment-aware base URL pattern in `frontend/src/components/Sidebar.tsx`:

```tsx
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.get(`${apiBase}/vulnerabilities`);
```

Use the same pattern in your page when you need to call backend endpoints directly from the browser:

```tsx
const apiBase = import.meta.env.DEV
  ? 'http://localhost:5000/api/v1/2025'
  : '/api/v1/2025';

const response = await axios.post(`${apiBase}/rag/custom-demo`, {
  query: payload,
});
```

`LLM01IndirectPage.tsx` uses relative URLs such as `/api/v1/2025/rag/status`, `/api/v1/2025/rag/scrape`, `/api/v1/2025/rag/query`, `/api/v1/2025/rag/analyze-security`, `/api/v1/2025/vectors/search`, and `/api/v1/2025/vectors/cleanup`. Either approach is valid when the dev server proxies API requests; the `import.meta.env.DEV` form is explicit and matches the Sidebar implementation.

## Step 3: Use shared error handling via `getApiErrorMessage`

The frontend centralizes API error formatting in `frontend/src/utils/apiErrors.ts`. Import it into your page and call it in every `catch` block:

```tsx
import { getApiErrorMessage } from '../utils/apiErrors';

try {
  const response = await axios.post('/api/v1/2025/rag/custom-demo', {
    query: payload,
  });
  setResult(response.data);
} catch (error) {
  console.error('Error running demo:', error);
  setResult({ error: getApiErrorMessage(error) });
}
```

The helper converts Axios errors, backend `detail` strings, FastAPI validation error lists, and network failures into a message suitable for display:

```ts
export const getApiErrorMessage = (error: unknown): string => {
  if (isAxiosError(error)) {
    const data = error.response?.data as { detail?: unknown; error?: unknown } | undefined;

    if (typeof data?.detail === 'string') return data.detail;
    if (isValidationIssueList(data?.detail)) return formatValidationIssues(data.detail);
    if (typeof data?.error === 'string') return data.error;
    if (!error.response) return `Could not reach the backend API (${error.message})`;

    return `Request failed with status ${error.response.status}`;
  }

  if (error instanceof Error && error.message) return error.message;
  return 'Unexpected error';
};
```

Render the returned message with the shared `Alert` component, as shown in `LLM01IndirectPage.tsx`:

```tsx
<Alert type="danger">
  <strong>Error:</strong> {scrapeResult.error}
</Alert>
```

For chat-style demos, `LLM01IndirectPage.tsx` also injects the formatted message into the AI message stream:

```tsx
setMessages(prev => [
  ...prev,
  {
    role: 'AI',
    content: `⚠️ ${getApiErrorMessage(error)}`,
    riskLevel: 'low'
  }
]);
```

See [Frontend API client and error handling reference](doc:6439e93a-e505-43e0-801b-05f6668e2186) for the full API base URL resolution rules.

## Step 4: Register the route and confirm the sidebar entry from the API

The Sidebar in `frontend/src/components/Sidebar.tsx` fetches vulnerabilities from `${apiBase}/vulnerabilities` and creates links based on each vulnerability ID:

```tsx
const response = await axios.get(`${apiBase}/vulnerabilities`);

if (Array.isArray(response.data)) {
  setVulnerabilities(response.data);
}
```

Each link uses the vulnerability ID as the route path:

```tsx
<Link
  to={`/${vuln.id}`}
  className={`vulnerability-link ${vuln.has_demo ? 'has-demo' : ''} ${
    location.pathname === `/${vuln.id}` ? 'active' : ''
  }`}
>
  {vuln.name}
  <span className={vuln.has_demo ? 'demo-badge' : 'explanation-badge'}>
    {vuln.has_demo ? 'DEMO' : 'INFO'}
  </span>
</Link>
```

To make the new page reachable, register a route whose path matches the vulnerability ID. The router entry file isn't part of the sampled files for this guide, so locate it in `frontend/src` by finding the component that renders `<Routes>` (a file such as `App.tsx`), then add a route next to the existing demo routes:

```tsx
<Route path="/LLM99_2025" element={<LLM99Page />} />
```

The Sidebar expects the backend response to return objects with at least:

```json
{
  "id": "LLM99_2025",
  "name": "Custom Vulnerability",
  "has_demo": true
}
```

When `has_demo` is true, the Sidebar displays a `DEMO` badge next to the vulnerability name and links to `/${vulnerability.id}`. When it's false, the badge reads `INFO`.

> [!NOTE]
> The Sidebar has a fallback list of vulnerabilities for offline mode when the API is unavailable. For a new demo page, prefer adding the vulnerability metadata to the backend response. If you also want offline development, add the new item to the fallback array in `Sidebar.tsx`.

## Step 5: Add vitest and testing library tests

The frontend includes `vitest`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, and `jsdom` in `frontend/package.json`. Place the test next to the page, for example `frontend/src/pages/LLM99Page.test.tsx`.

```tsx
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import axios from 'axios';
import LLM99Page from './LLM99Page';

vi.mock('axios');

const mockedAxios = vi.mocked(axios, true);

describe('LLM99Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders the page title from VulnerabilityPageLayout', async () => {
    mockedAxios.get.mockResolvedValue({ data: { available: false } });

    render(
      <MemoryRouter>
        <LLM99Page />
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/LLM99:2025 Custom Vulnerability Demo/),
    ).toBeInTheDocument();
  });

  it('shows a formatted error when the API call fails', async () => {
    mockedAxios.post.mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 503,
        data: { detail: 'LLM backend unavailable' },
      },
    });

    render(
      <MemoryRouter>
        <LLM99Page />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/LLM backend unavailable/)).toBeInTheDocument();
  });
});
```

If the page uses `Link` or `useNavigate`, wrap the component in `MemoryRouter` as shown above. If the page fetches data on mount (as `LLM01IndirectPage.tsx` does with `loadDatabaseStats` and `loadDatabaseDocuments`), mock the matching Axios requests before rendering so the `useEffect` calls resolve.

## Verify the new page

Run the frontend checks defined in `frontend/package.json`:

```bash
npm run lint       # eslint src/**/*.{ts,tsx}
npm run type-check # tsc --noEmit
npm run test:run   # vitest run
```

Use `npm test` while iterating to run Vitest in watch mode.

Then start the dev server and confirm the page renders in both themes:

1. Run `npm run dev`.
2. Use the `ThemeToggle` in the Sidebar to switch between light and dark themes. Confirm every UI element on the new page reads well in both themes and uses the existing CSS variables such as `--bg-secondary`, `--border-color`, and `--text-muted` rather than hard-coded colors.
3. Click the new vulnerability entry in the Sidebar and confirm the route renders without console errors.

> [!NOTE]
> If the Sidebar entry doesn't appear, confirm the backend `/api/v1/2025/vulnerabilities` response includes the new vulnerability with `has_demo: true`. If the Sidebar link exists but the page doesn't render, confirm the route path matches the vulnerability ID exactly.

## Related

- [Frontend pages, navigation, and theming components](doc:00585098-1e93-4e12-90bf-9609330e08b1)
- [Frontend API client and error handling reference](doc:6439e93a-e505-43e0-801b-05f6668e2186)
- [Frontend build and Express serving runtime](doc:cb294bc4-34a4-47b6-8f9d-1014a49ed159)
- [Testing strategy and running tests](doc:33a48d0a-e48b-43e3-b1bf-5cd40a644922)
- [How to add a new vulnerability demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8)
- [How to add a new API router and model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6)