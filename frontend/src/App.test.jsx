import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { test, expect } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { DashboardShell, Overview } from './pages';
import { Onboarding } from './pages/Onboarding';
import { Route, Routes } from 'react-router-dom';

const createQueryClient = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

test('renders reauth banner if store has error status', async () => {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={['/stores/1/overview']}>
        <Routes>
          <Route path="/stores/:id" element={<DashboardShell />}>
            <Route path="overview" element={<Overview />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
  
  await waitFor(() => {
    expect(screen.getByText(/Authentication expired. Please reconnect to continue syncing data./i)).toBeInTheDocument();
  });
});

test('renders empty state if no active model', async () => {
  // MSW is mocked to return active, let's override for this test
  import('./setupTests').then(({ server, http, HttpResponse }) => {
    server.use(
      http.get('http://localhost:8000/api/v1/stores/1/overview', () => {
        return HttpResponse.json({ status: 'no_active_model' })
      })
    )
  });

  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={['/stores/1/overview']}>
        <Routes>
          <Route path="/stores/:id" element={<DashboardShell />}>
            <Route path="overview" element={<Overview />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );

  await waitFor(() => {
    expect(screen.getByText(/No active model/i)).toBeInTheDocument();
  });
});
