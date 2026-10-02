import '@testing-library/jest-dom';
import { beforeAll, afterEach, afterAll } from 'vitest';
import { setupServer } from 'msw/node';
import { http, HttpResponse } from 'msw';

export const handlers = [
  http.get('http://localhost:8000/api/v1/stores', () => HttpResponse.json([])),
  http.get('http://localhost:8000/api/v1/stores/1/overview', () => HttpResponse.json({ status: 'active', revenue_at_risk: 1000, churn_rate: 0.1, at_risk_count: 5, total_customers: 50 })),
  http.get('http://localhost:8000/api/v1/stores/1', () => HttpResponse.json({ id: 1, platform: 'demo', status: 'error', is_demo: true }))
];

export const server = setupServer(...handlers);

beforeAll(() => server.listen({ onUnhandledRequest: 'bypass' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
