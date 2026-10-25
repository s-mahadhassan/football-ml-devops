"""
backend/tests/test_api.py
Unit and integration tests for Flask REST API endpoints.
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import app, FEATURES

PAYLOAD = json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))


def test_health():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["features"] == len(FEATURES)


def test_predict_valid():
    response = app.test_client().post("/predict", json=PAYLOAD)
    assert response.status_code == 200, response.get_json()
    data = response.get_json()
    assert "prediction" in data
    assert "predicted_class" in data
    assert "probabilities" in data
    assert data["predicted_class"] in ["Attack", "Defender", "Goalkeeper", "Midfield"]


def test_predict_missing_feature():
    incomplete = dict(PAYLOAD)
    incomplete.pop(FEATURES[0])
    response = app.test_client().post("/predict", json=incomplete)
    assert response.status_code == 400
    data = response.get_json()
    assert "missing" in data
    assert FEATURES[0] in data["missing"]


def test_predict_invalid_json():
    response = app.test_client().post(
        "/predict",
        data="not-valid-json",
        content_type="application/json"
    )
    assert response.status_code == 400
