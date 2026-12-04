# Churn Copilot frontend

React and TypeScript interface for the FastAPI CSV workflow. Run npm ci and npm run dev, then open http://localhost:3000. The API must run on http://localhost:8000. Vite preserves /api/v1 paths when proxying authenticated requests.

Create an account, upload and map a CSV, then review training state, evaluation, scored customers, order history, retention playbooks, and a campaign CSV export. Tokens live in memory and require sign-in again after a page reload. The current UI supports one CSV store per workspace; Shopify connection and the larger cohort/settings screen plan remain future work.

Use npm run build for TypeScript and production compilation, and npm run lint for static checks. Configure a same-origin /api reverse proxy when hosting a production build; Vite's development proxy does not ship with static assets.
