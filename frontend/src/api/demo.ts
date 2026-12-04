import type { Customer } from "./client";

export const demoCustomers: Customer[] = [
  { customer_id: 1, recency: 75, freq_90d: 0, freq_180d: 2, freq_365d: 5,
    total_spend: 620.5, aov: 124.1, spend_trend: -35, interval_var: 12.2,
    discount_dependency_ratio: 0.55, category_diversity: 1, tenure: 400,
    recency_vs_avg_interval: 4.5, channel: "paid_social" },
  { customer_id: 2, recency: 12, freq_90d: 3, freq_180d: 6, freq_365d: 11,
    total_spend: 1450.0, aov: 131.8, spend_trend: 8.5, interval_var: 4.1,
    discount_dependency_ratio: 0.1, category_diversity: 4, tenure: 800,
    recency_vs_avg_interval: 1.1, channel: "organic" },
  { customer_id: 3, recency: 45, freq_90d: 1, freq_180d: 2, freq_365d: 3,
    total_spend: 210.0, aov: 70.0, spend_trend: -12, interval_var: 9.0,
    discount_dependency_ratio: 0.7, category_diversity: 2, tenure: 150,
    recency_vs_avg_interval: 2.8, channel: "email" },
  { customer_id: 4, recency: 5, freq_90d: 4, freq_180d: 7, freq_365d: 14,
    total_spend: 2200.0, aov: 157.0, spend_trend: 15.0, interval_var: 3.5,
    discount_dependency_ratio: 0.05, category_diversity: 5, tenure: 1200,
    recency_vs_avg_interval: 0.6, channel: "organic" },
  { customer_id: 5, recency: 120, freq_90d: 0, freq_180d: 0, freq_365d: 1,
    total_spend: 95.0, aov: 95.0, spend_trend: -60, interval_var: 20.0,
    discount_dependency_ratio: 0.9, category_diversity: 1, tenure: 60,
    recency_vs_avg_interval: 6.0, channel: "paid_social" },
];
