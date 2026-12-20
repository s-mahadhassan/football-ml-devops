"""
ml-service/test_api.py
Direct requests-based script to test live Flask server running at http://127.0.0.1:5000.
"""

from pathlib import Path
import json
import requests

BASE = Path(__file__).resolve().parent
payload = json.loads((BASE / "test_payload.json").read_text(encoding="utf-8"))

with requests.Session() as session:
    session.trust_env = False  # Avoids inherited proxy for localhost
    print("Testing GET http://127.0.0.1:5000/health ...")
    health_resp = session.get("http://127.0.0.1:5000/health", timeout=10)
    print("Health Status:", health_resp.status_code, health_resp.text)
    health_resp.raise_for_status()

    print("Testing POST http://127.0.0.1:5000/predict ...")
    response = session.post("http://127.0.0.1:5000/predict", json=payload, timeout=60)
    print("Predict Status:", response.status_code)
    print("Response:", response.text)
    response.raise_for_status()

print("PASS: API request")
