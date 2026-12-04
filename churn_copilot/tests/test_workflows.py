"""End-to-end checks for the database-free Churn Copilot app."""
import csv
from datetime import date, timedelta
from io import StringIO
from time import perf_counter

import httpx
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.metrics import average_precision_score, brier_score_loss

from churn_copilot import main
from churn_copilot.explanation_graph import explain_score
from src.feature_engineering import compute_features_and_labels


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app, base_url="http://localhost") as session:
        yield session


@pytest.fixture(scope="module")
def trained(client):
    clean = (main.ROOT / "data" / "demo-orders.csv").read_text(encoding="utf-8")
    duplicate = clean.splitlines()[1]
    dirty = clean + "\n".join([
        duplicate,
        "bad-date,C-BAD,not-a-date,20",
        "bad-price,C-BAD,2023-12-01,-10",
        "no-customer,,2023-12-01,10",
    ]) + "\n"
    start = perf_counter()
    response = client.post("/score", files={"file": ("orders.csv", dirty, "text/csv")})
    elapsed = perf_counter() - start
    assert response.status_code == 200, response.text
    return response.json(), elapsed


def headers(run):
    return {"X-Churn-Run": run["run_token"]}


def test_messy_csv_trains_and_scores_customers(trained):
    run, elapsed = trained
    assert run["skipped"] == 4
    assert run["order_count"] == 3000
    assert run["scored"] == 310
    assert sum(run["risk_distribution"].values()) == run["scored"]
    assert run["model_snapshots"]["train"] < run["model_snapshots"]["calibration"] < run["model_snapshots"]["test"] < run["as_of"]
    print(f"Train and score request: {elapsed:.2f}s, {run['order_count']} orders, {run['scored']} customers, {run['flagged_count']} flagged")


def test_all_pages_risk_filters_and_csv_agree(client, trained):
    run, _ = trained
    for scope, expected in [("all", run["scored"]), ("flagged", run["flagged_count"])]:
        responses = [
            client.post("/check/flagged", params={"scope": scope, "page": page}, headers=headers(run))
            for page in range(1, (expected + 24) // 25 + 1)
        ]
        assert all(response.status_code == 200 for response in responses)
        rows = [row for response in responses for row in response.json()["customers"]]
        assert len({row["customer_id"] for row in rows}) == len(rows) == expected
        assert [row["churn_probability"] for row in rows] == sorted(
            (row["churn_probability"] for row in rows), reverse=True
        )
        if scope == "flagged":
            assert all(row["days_since_purchase"] >= 90 or row["churn_probability"] >= 0.7 for row in rows)
            download = client.post("/check/export", headers=headers(run))
            assert download.status_code == 200
            assert download.headers["cache-control"] == "no-store"
            assert {row["customer_id"] for row in csv.DictReader(StringIO(download.text))} == {
                row["customer_id"] for row in rows
            }
    for risk, count in run["risk_distribution"].items():
        response = client.post("/check/flagged", params={"scope": "all", "risk": risk}, headers=headers(run))
        assert response.status_code == 200
        assert response.json()["total"] == count


def test_individual_reuses_model_and_rejects_invalid_input(client, trained):
    run, _ = trained
    reference = date.fromisoformat(run["as_of"])
    scores = []
    start = perf_counter()
    for gap in [45, 75]:
        payload = {"as_of": str(reference), "purchases": [{"date": str(reference - timedelta(days=gap)), "amount": 49}]}
        response = client.post("/check/customer", json=payload, headers=headers(run))
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["explanation"]["engine"] == "local"
        assert data["days_since_purchase"] == gap
        scores.append(data["churn_probability"])
    assert scores[0] < scores[1]
    print(f"Two customer checks: {(perf_counter() - start):.3f}s. 45-day gap: {scores[0]:.1%}; 75-day gap: {scores[1]:.1%}")
    for invalid in [
        {"date": str(reference + timedelta(days=1)), "amount": 49},
        {"date": str(reference), "amount": -1},
    ]:
        response = client.post("/check/customer", json={"as_of": str(reference), "purchases": [invalid]}, headers=headers(run))
        assert response.status_code == 422
    assert client.post("/check/export", headers={"X-Churn-Run": "wrong-token"}).status_code == 409
    assert client.post("/check/flagged").status_code == 409
    assert client.get("/", headers={"Host": "external.example"}).status_code == 400
    assert client.post("/score", files={"file": ("bad.csv", "customer_id,order_value\n7,19", "text/csv")}).status_code == 400
    assert client.post("/check/export", headers=headers(run)).status_code == 200


def test_model_against_recency_on_same_held_out_period(trained):
    run, _ = trained
    _, model, features, *_ = main.get_run(run["run_token"])
    transactions = pd.read_csv(main.ROOT / "data" / "demo-orders.csv", dtype={"customer_id": str})
    transactions["order_date"] = pd.to_datetime(transactions["order_date"])
    main.add_feature_inputs(transactions)
    test = compute_features_and_labels(transactions, run["model_snapshots"]["test"], churn_window_days=90)
    encoded = pd.get_dummies(test, columns=["channel"]).reindex(columns=features, fill_value=0)
    predicted = model.predict_proba(encoded)[:, 1]
    observed = test["is_churned"]
    model_ap = average_precision_score(observed, predicted)
    recency_ap = average_precision_score(observed, test["recency"])
    assert model_ap == pytest.approx(run["pr_auc"])
    model_top = observed.iloc[pd.Series(predicted).nlargest(50).index].sum()
    rule_top = observed.loc[test["recency"].nlargest(50).index].sum()
    print(
        f"Synthetic holdout: {len(test)} customers, {int(observed.sum())} non-returners. "
        f"PR-AUC model {model_ap:.3f}, recency {recency_ap:.3f}; "
        f"top 50 found {model_top} versus {rule_top}; model Brier {brier_score_loss(observed, predicted):.3f}."
    )


@pytest.mark.parametrize("provider", ["shopify", "woocommerce"])
def test_store_verification_counts_and_masks_customer_ids(client, monkeypatch, provider):
    rows = [
        ("raw-customer-1", "order-1", "2023-01-01", "20", "USD"),
        ("raw-customer-1", "order-2", "2024-01-01", "30", "USD"),
        ("raw-customer-2", "order-3", "2024-01-01", "25", "USD"),
    ]
    monkeypatch.setattr(main, "fetch_orders", lambda _: rows)
    monkeypatch.setattr(main, "score_orders", lambda orders: {"ids": orders["customer_id"].tolist()})
    path = f"/connect/{provider}"
    request_headers = {"X-Churn-Import": "store-import"}
    assert client.post(path + "/verify").status_code == 403
    verify = client.post(path + "/verify", headers=request_headers).json()
    assert (verify["orders"], verify["customers"], verify["history_days"]) == (3, 2, 365)
    first = client.post(path, headers=request_headers).json()["ids"]
    second = client.post(path, headers=request_headers).json()["ids"]
    assert first[0] == first[1] and first[0] != first[2] and first[0] != second[0]
    assert all(value.startswith("customer-") for value in first + second)


def test_gemini_opt_in_and_timeout_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        assert kwargs["headers"]["x-goog-api-key"] == "test-key"
        assert "New Customer at Risk" in kwargs["json"]["contents"][0]["parts"][0]["text"]
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "candidates": [{"content": {"parts": [{"text": "The estimated risk is 80.0%."}]}}]
        })

    monkeypatch.setattr("churn_copilot.gemini.httpx.post", fake_post)
    assert explain_score(.8, 42, 1, 42, 0, [], allow_gemini=False)["engine"] == "local"
    assert not calls
    assert explain_score(.8, 42, 1, 42, 0, [])["engine"] == "gemini"
    assert len(calls) == 1

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("mocked timeout")

    monkeypatch.setattr("churn_copilot.gemini.httpx.post", timeout)
    fallback = explain_score(.8, 42, 1, 42, 0, [])
    assert fallback["engine"] == "local"
    assert fallback["source"] == "new_customer_at_risk.md"
