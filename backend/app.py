"""
backend/app.py
Minimal Flask REST API for football player position inference.
"""

from pathlib import Path
import joblib
import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE = Path(__file__).resolve().parent
BUNDLE = joblib.load(BASE / "models/model_bundle.joblib")
MODEL = BUNDLE["pipeline"]
FEATURES = BUNDLE["features"]
TASK = BUNDLE.get("task", "classification")
LABEL_ENCODER = BUNDLE.get("label_encoder")
TARGET_CLASSES = BUNDLE.get("target_classes", ["Attack", "Defender", "Goalkeeper", "Midfield"])

app = Flask(__name__)
CORS(app)


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        features=len(FEATURES),
        feature_names=FEATURES,
        task=TASK
    )


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object"), 400

    # Unwrap if wrapped in "features"
    if "features" in data and isinstance(data["features"], dict) and len(data) == 1:
        data = data["features"]

    missing = [f for f in FEATURES if f not in data]
    extra = [f for f in data if f not in FEATURES]
    if missing or extra:
        return jsonify(
            error="Input schema mismatch",
            missing=missing,
            extra=extra
        ), 400

    frame = pd.DataFrame([[data[f] for f in FEATURES]], columns=FEATURES)

    try:
        raw_pred = MODEL.predict(frame)[0]
        prediction = raw_pred.item() if hasattr(raw_pred, "item") else raw_pred

        predicted_class = str(prediction)
        if LABEL_ENCODER is not None:
            try:
                predicted_class = str(LABEL_ENCODER.inverse_transform([prediction])[0])
            except Exception:
                pass

        result = {
            "prediction": prediction,
            "predicted_class": predicted_class,
            "task": TASK,
            "disclaimer": "Research/teaching prototype only."
        }

        if TASK == "classification" and hasattr(MODEL, "predict_proba"):
            raw_probas = MODEL.predict_proba(frame)[0].tolist()
            result["probabilities"] = raw_probas
            if TARGET_CLASSES and len(TARGET_CLASSES) == len(raw_probas):
                result["class_probabilities"] = {
                    cls: round(p, 4) for cls, p in zip(TARGET_CLASSES, raw_probas)
                }

        return jsonify(result)

    except (ValueError, TypeError) as exc:
        return jsonify(error="Invalid input", detail=str(exc)), 400
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify(error="Prediction processing failed"), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
