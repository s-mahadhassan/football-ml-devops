"""
ml-service/test_pipeline.py
Direct inference check (no Flask): loads the model bundle and scores test_payload.json.
Run from the project root: python ml-service/test_pipeline.py
"""

from pathlib import Path
import json
import sys

import joblib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml-service"))
sys.stdout.reconfigure(encoding="utf-8")  # player names contain accents (Windows console)
from ml.features import validate_record  # noqa: E402
from ml.inference import predict_with_explanation, similar_players  # noqa: E402

bundle = joblib.load(ROOT / "ml-service/models/model_bundle.joblib")
payload = json.loads((ROOT / "ml-service/test_payload.json").read_text(encoding="utf-8"))
record = validate_record(payload)

result = predict_with_explanation(bundle, record)
print(f"Model: {bundle['model_name']} v{bundle['model_version']}")
print("Predicted position:", result["predicted_class"], f"({result['confidence']:.1%})")
print("Probabilities:", result["class_probabilities"])
print("Top reasons:")
for c in result["explanation"][:4]:
    print(f"  {c['label']:<24} {c['value']!s:<10} contribution {c['contribution']:+.3f}")
print("Similar players:", ", ".join(f"{p['name']} ({p['position']})" for p in similar_players(bundle, record)))
print("PASS: local inference")
