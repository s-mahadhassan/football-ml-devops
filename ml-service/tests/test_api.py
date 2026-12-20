"""
ml-service/tests/test_api.py
Flask API tests (positive, negative and explainability contract).
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml-service"))

from app import app, FEATURES  # noqa: E402

PAYLOAD = json.loads((ROOT / "ml-service/test_payload.json").read_text(encoding="utf-8"))
CLASSES = {"Attack", "Defender", "Goalkeeper", "Midfield"}
client = app.test_client()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["features"] == len(FEATURES)
    assert data["model_version"]


def test_schema_and_model_info():
    fields = client.get("/schema").get_json()["fields"]
    assert [f["name"] for f in fields] == FEATURES
    info = client.get("/model-info").get_json()
    assert 0 < info["test"]["macro_f1"] <= 1


def test_predict_valid():
    response = client.post("/predict", json=PAYLOAD)
    assert response.status_code == 200, response.get_json()
    data = response.get_json()
    assert data["predicted_class"] in CLASSES
    assert set(data["class_probabilities"]) == CLASSES
    assert abs(sum(data["class_probabilities"].values()) - 1) < 1e-3
    assert len(data["similar_players"]) == 5
    assert isinstance(data["warnings"], list)


def test_explanation_contract():
    data = client.post("/predict", json=PAYLOAD).get_json()
    for item in data["explanation"]:
        assert item["feature"] in FEATURES
        assert -1 <= item["contribution"] <= 1
    magnitudes = [abs(i["contribution"]) for i in data["explanation"]]
    assert magnitudes == sorted(magnitudes, reverse=True)


def test_unknown_height_is_imputed_and_flagged():
    data = client.post("/predict", json={**PAYLOAD, "height": None}).get_json()
    assert data["predicted_class"] in CLASSES
    assert any("height" in w for w in data["warnings"])


def test_predict_missing_feature():
    incomplete = dict(PAYLOAD)
    incomplete.pop(FEATURES[0])
    response = client.post("/predict", json=incomplete)
    assert response.status_code == 400
    assert FEATURES[0] in response.get_json()["missing"]


def test_predict_out_of_range_value():
    response = client.post("/predict", json={**PAYLOAD, "age": 99})
    assert response.status_code == 400


def test_predict_bad_category():
    response = client.post("/predict", json={**PAYLOAD, "foot": "middle"})
    assert response.status_code == 400


def test_predict_invalid_json():
    response = client.post("/predict", data="not-valid-json", content_type="application/json")
    assert response.status_code == 400
