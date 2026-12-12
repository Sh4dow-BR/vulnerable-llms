# How to add a new frontend demo page

This guide explains how to add a React page for a new OWASP LLM vulnerability demo. The reference implementation is `frontend/src/pages/LLM01IndirectPage.tsx`. The frontend uses Vite, React, TypeScript, React Router, Axios, and Vitest.

## Prerequisites

- Run the frontend dev server from the `frontend` directory with `npm run dev`.
- The backend API is reachable at `/api/v1/2025` through the Vite proxy, or at `http://localhost:5000/api/v1/2025` when `import.meta.env.DEV` is true.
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

    Sidebar->>BackendAPI: GET /api/v1/2025/vulnerabilities
    BackendAPI-->>Sidebar: ["{id, name, has_demo"}]
    User->>Sidebar: click demo link
    Sidebar->>Router: navigate to /:vulnerabilityId
    Router->>DemoPage: render route element
    DemoPage->>BackendAPI: POST /api/v1/2025/...
    BackendAPI-->>DemoPage: response or error
    DemoPage->>User: render result or getApiErrorMessage(error)
```

## Step 1: Create the page component under `frontend/src/pages`

Start from the shape of `LLM01IndirectPage.tsx`. The page imports the shared layout, UI components, Axios, and the shared error formatter.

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

The actual page in `LLM01IndirectPage.tsx` also uses `Timeline`, `DatabaseViewer`, and `ChatInterface` from `../components/ui` and `../components/demo` when the demo needs a RAG or chat workflow.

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

`LLM01IndirectPage.tsx` uses relative URLs such as `/api/v1/2025/rag/query`. Either approach is valid when the Vite dev server proxies API requests; the `import.meta.env.DEV` form is explicit and matches the Sidebar implementation.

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

## Step 4: Register the route and confirm the sidebar entry from the API

The Sidebar in `frontend/src/components/Sidebar.tsx` fetches vulnerabilities from `/api/v1/2025/vulnerabilities` and creates links based on each vulnerability ID:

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

To make the new page reachable, register a route whose path matches the vulnerability ID. Locate the router entry file in `frontend/src` by finding the component that renders `<Routes>`. Add a route next to the existing demo routes:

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

When `has_demo` is true, the Sidebar displays a `DEMO` badge next to the vulnerability name and links to `/${vulnerability.id}`.

> [!NOTE]
> The Sidebar has a fallback list of vulnerabilities for offline mode when the API is unavailable. For a new demo page, prefer adding the vulnerability metadata to the backend response. If you also want offline development, add the new item to the fallback array in `Sidebar.tsx`.

## Step 5: Add vitest and testing library tests

The frontend includes Vitest, Testing Library, and jsdom in `frontend/package.json`. Place the test next to the page, for example `frontend/src/pages/LLM99Page.test.tsx`.

```tsx
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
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

If the page uses `Link` or `useNavigate`, wrap the component in `MemoryRouter` as shown above. If the page fetches data on mount, mock Axios requests before rendering.

## Verify the new page

Run the frontend checks from `frontend/package.json`:

```bash
npm run lint
npm run type-check
npm run test:run
```

Then start the dev server and confirm the page renders in both themes:

1. Run `npm run dev`.
2. Use the `ThemeToggle` in the Sidebar to switchbetween light and dark themes. Confirm every UI element on the new page reads well in both themes and uses the existing CSS variables such as `--bg-secondary`, `--border-color`, and `--text-muted` rather than hard-coded colors.
3. Click the new vulnerability entry in the Sidebar and confirm the route renders without console errors.

> [!NOTE]
> If the Sidebar entry does not appear, confirm the backend `/api/v1/2025/vulnerabilities` response includes the new vulnerability with `has_demo: true`. If the Sidebar link exists but the page does not render, confirm the route path matches the vulnerability ID exactly.

## Related

- [Frontend pages, navigation, and theming components](doc:00585098-1e93-4e12-90bf-9609330e08b1)
- [How to add a new vulnerability demo](doc:4dca9be5-1179-4c41-bec3-229df13397c8)
- [How to add a new API router and model](doc:8ce9dddd-bd26-4ff9-b30e-58f8f34873f6)