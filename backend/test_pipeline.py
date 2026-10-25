"""
backend/test_pipeline.py
Direct independent Python test to confirm model.predict() executes cleanly on test_payload.json.
"""

from pathlib import Path
import json
import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
bundle = joblib.load(ROOT / "backend/models/model_bundle.joblib")

with (ROOT / "backend/test_payload.json").open(encoding="utf-8") as f:
    payload = json.load(f)

features = bundle["features"]
assert set(features) == set(payload), f"Payload keys {list(payload.keys())} must match features {features}"

frame = pd.DataFrame([[payload[f] for f in features]], columns=features)
model = bundle["pipeline"]
label_encoder = bundle.get("label_encoder")

raw_pred = model.predict(frame).tolist()
print("Raw Prediction ID:", raw_pred)

if label_encoder is not None:
    class_name = label_encoder.inverse_transform(raw_pred)[0]
    print(f"Decoded Position: {class_name}")

if hasattr(model, "predict_proba"):
    probas = model.predict_proba(frame).tolist()[0]
    target_classes = bundle.get("target_classes", [str(i) for i in range(len(probas))])
    prob_dict = {cls: round(p, 4) for cls, p in zip(target_classes, probas)}
    print("Probabilities:", prob_dict)

print("PASS: local inference")
