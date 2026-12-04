# Findings

| Severity | Finding | Proposed fix |
| --- | --- | --- |
| High | Later phases call for SHAP and describe XGBoost as the live model. The current store model is logistic regression, following the earlier model decision. The legacy explanation endpoint loads the bundled XGBoost artifact. | Ground explanations in contributions from the actual store model. Treat any return to XGBoost as a separate model decision. |
| High | The container frontend npm ci reported three high-severity audit findings. | Review npm audit output and patch the affected dependencies in a separately verified change. |
