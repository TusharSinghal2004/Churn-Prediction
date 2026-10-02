# Phase 2 Plan: Product UI

## 1. Stack and Tooling Setup
- **Dependencies**: React Router (`react-router-dom`), TanStack Query (`@tanstack/react-query`), Tailwind CSS v3 (`tailwindcss postcss autoprefixer`), Recharts (`recharts`), Icons (`lucide-react`), Class merging (`clsx`, `tailwind-merge`).
- **State Management**: TanStack Query for server state. React Context for global auth state (token).
- **Design System Tokens**: Light theme, WCAG AA contrast. Semantic colors (accent: blue/indigo; risk levels: green/yellow/red).
- **Base Components**: Button, Card, Badge, Table, Drawer, Skeleton, EmptyState, ErrorState, Toast.

## 2. New Backend Endpoints Needed
- `GET /api/v1/stores/{id}/cohorts`: Returns monthly acquisition cohorts (size, retention %, revenue).
- `GET /api/v1/stores/{id}/segments`: Returns RFM segments (Champions, Loyal, At Risk, Hibernating, New).
- `GET /api/v1/stores/{id}/customers/export.csv`: Streamed CSV (filtered, holdout excluded, injection safe).
- `GET /api/v1/stores/{id}/customers/{customer_id}`: Customer detail, order history, SHAP reasons.
- **Holdout Logic**: Hash `customer_id` + `model_run_id` to hold out ~10% of customers deterministically.

## 3. Screens and Routing
- **Landing & Auth**: `/` (Existing Landing Page), `/login`, `/register`.
- **Onboarding**: `/onboarding` (Shopify, CSV stepper, Demo).
- **Dashboard Shell**: `/stores/:id` (Sidebar, Top bar with sync status).
  - **Overview**: `/stores/:id/overview` (KPIs, revenue at risk chart, top drivers, top 10 list).
  - **Customers**: `/stores/:id/customers` (Server-paginated table, filtering, drawer).
  - **Segments**: `/stores/:id/segments` (RFM segments).
  - **Cohorts**: `/stores/:id/cohorts` (Heatmap).
  - **Model Health**: `/stores/:id/model` (Metrics, calibration, override churn window).
  - **Settings**: `/stores/:id/settings` (Status, reconnect, disconnect).

## 4. State Handlings (Empty, Error, Edge Cases)
- **Reauth Required**: Persistent banner with "Reconnect Shopify". Sync disabled.
- **Disconnected**: Read-only view. "Reconnect" CTA. No sync indicators.
- **CSV Stores**: "Upload new file" instead of "Sync now".
- **Insufficient Data**: 422 from backend, show required/actual counts and instructions.
- **Rate Limit**: 429 handler catching errors globally and showing toast.

## 5. Development Strategy
1. **Setup**: Install deps, configure Tailwind, setup React Router + TanStack Query provider.
2. **Backend**: Implement the 4 new endpoints, holdout logic, and isolation tests.
3. **Design System**: Build tokens and base UI components.
4. **Shell & Auth**: Port existing landing/auth to routes. Build authenticated layout shell.
5. **Views (Iterative)**: Implement Onboarding, Overview, Customers, Segments, Cohorts, Model Health, Settings.
6. **Testing**: Vitest + RTL for components. Playwright smoke test.
