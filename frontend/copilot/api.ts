export type Provider = "shopify" | "woocommerce";
export type Risk = "low" | "medium" | "high";
export type Customer = {
  customer_id: string;
  churn_probability: number;
  status: string;
  top_features: string[];
  suggested_action: string;
};
export type Run = {
  run_token: string;
  scored: number;
  high_risk: number;
  pr_auc: number;
  as_of: string;
  order_count: number;
  first_order_date: string;
  model_snapshots: Record<"train" | "calibration" | "test", string>;
  risk_distribution: Record<Risk, number>;
  customers: Customer[];
  flagged_count: number;
  skipped: number;
};
export type Coverage = {
  orders: number;
  customers: number;
  first_order_date: string | null;
  last_order_date: string | null;
  history_days: number | null;
};
export type Individual = {
  churn_probability: number;
  days_since_purchase: number;
  status: string;
  explanation: { engine: string; text: string; action: string; source: string | null; note?: string };
};
export type Feedback = { kind: "loading" | "success" | "error"; text: string };

export const count = (value: number) => value.toLocaleString();
export const percent = (value: number) => (value * 100).toFixed(1) + "%";
export const riskTier = (value: number): Risk => value >= 0.7 ? "high" : value >= 0.4 ? "medium" : "low";
export const importHeaders = { "X-Churn-Import": "store-import" };

export async function post(path: string, options: RequestInit = {}) {
  const response = await fetch(path, { ...options, method: "POST" });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "The request failed. Check the input and try again.");
  }
  return response;
}

export async function jsonPost<T>(path: string, options?: RequestInit): Promise<T> {
  return (await post(path, options)).json();
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "The request failed.";
}
