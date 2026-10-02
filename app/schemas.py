from pydantic import BaseModel, Field, validator
from typing import List, Optional

class CustomerFeaturePayload(BaseModel):
    customer_id: int = Field(..., description="Unique customer identifier")
    recency: float = Field(..., description="Days since last order as of snapshot date")
    freq_90d: int = Field(..., description="Number of orders in trailing 90-day window")
    freq_180d: int = Field(..., description="Number of orders in trailing 180-day window")
    freq_365d: int = Field(..., description="Number of orders in trailing 365-day window")
    total_spend: float = Field(..., description="Total spend across all historical orders")
    aov: float = Field(..., description="Average order value")
    spend_trend: float = Field(..., description="Difference between spend in last 90d vs prior 90d")
    interval_var: float = Field(..., description="Variance of days between consecutive orders")
    discount_dependency_ratio: float = Field(..., description="Proportion of orders where a discount was used")
    category_diversity: int = Field(..., description="Number of distinct product categories purchased")
    tenure: float = Field(..., description="Days since signup date as of snapshot date")
    recency_vs_avg_interval: float = Field(..., description="Difference between current recency and historical average order interval")
    channel: str = Field(..., description="Acquisition channel")

    @validator('channel')
    def channel_must_be_known(cls, v):
        known_channels = {'organic', 'paid_search', 'social', 'email', 'referral'}
        if v not in known_channels:
            raise ValueError(f"Unknown channel. Must be one of {known_channels}")
        return v

class BatchCustomerFeaturePayload(BaseModel):
    customers: List[CustomerFeaturePayload]

class PredictionResult(BaseModel):
    customer_id: int
    churn_probability: float
    risk_tier: str
    top_3_shap_features: List[str]

class BatchPredictionResult(BaseModel):
    predictions: List[PredictionResult]
