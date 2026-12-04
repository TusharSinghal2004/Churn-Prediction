const BASE = "/api";
import { getAccessToken } from './token';

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getAccessToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`/api/v1${path}`, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    const detail = payload?.detail ?? payload?.error?.message;
    throw new Error(typeof detail === 'string' ? detail : response.status === 401 ? 'Your session expired. Sign out and sign in again.' : `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export type RiskTier = "high" | "medium" | "low";

export interface Customer {
  customer_id: number;
  recency: number;
  freq_90d: number;
  freq_180d: number;
  freq_365d: number;
  total_spend: number;
  aov: number;
  spend_trend: number;
  interval_var: number;
  discount_dependency_ratio: number;
  category_diversity: number;
  tenure: number;
  recency_vs_avg_interval: number;
  channel: string;
}

export interface ExplainResponse {
  churn_prob: number;
  risk_tier: RiskTier;
  summary: string;
  top_reasons: string[];
  recommended_playbook: string;
  recommended_action: string;
  expected_lift: string;
  confidence: "high" | "medium" | "low";
  top_drivers: Array<{
    feature: string;
    shap_value: number;
    feature_value: number | string;
  }>;
}

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json() as Promise<T>;
}

export async function health() {
  return j<{ status: string }>(await fetch(`${BASE}/health`));
}

export async function explain(
  profile: Customer,
  churn_prob?: number
): Promise<ExplainResponse> {
  return j<ExplainResponse>(
    await fetch(`${BASE}/explain`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${getAccessToken()}` },
      body: JSON.stringify({ profile, churn_prob }),
    })
  );
}

export async function reindexRag() {
  return j<{ status: string }>(
    await fetch(`${BASE}/rag/reindex`, { method: "POST", headers: { Authorization: `Bearer ${getAccessToken()}` } })
  );
}
