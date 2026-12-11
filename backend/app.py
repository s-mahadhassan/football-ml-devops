"""
backend/app.py
Flask REST API for the explainable football position classifier.

Endpoints
  GET  /health      liveness + model identity (used by Docker health checks)
  GET  /schema      input fields the model expects (drives the Angular form)
  GET  /model-info  model version, selected algorithm and held-out metrics
  POST /predict     prediction + per-input explanation + similar players + drift warnings

Squad Gap & Free-Agent Finder (practical scouting for small clubs)
  GET  /scouting/meta                          snapshot date, counts, positions, gap rules
  GET  /scouting/clubs?q=NAME                  club search (clubs are keyed by id)
  GET  /scouting/clubs/<id>                    squad overview + gap analysis
  GET  /scouting/market?availability=&group=…  free agents / contracts ending soon
  GET  /scouting/players/<id>/replacements     available players most like this one
"""

import os
import sys
from pathlib import Path

import joblib
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))  # allow "backend.ml" imports when run as a script

from backend.ml.features import RAW_FIELDS, RAW_SCHEMA, SchemaError, validate_record  # noqa: E402
from backend.ml.inference import drift_warnings, predict_with_explanation, similar_players  # noqa: E402
from backend.scouting.service import QueryError, ScoutingIndex  # noqa: E402

BUNDLE = joblib.load(BASE / "models" / "model_bundle.joblib")
FEATURES = RAW_FIELDS  # raw inputs the API accepts
TASK = BUNDLE.get("task", "classification")
SCOUTING = ScoutingIndex(BASE / "models" / "scouting_index.csv.gz")

app = Flask(__name__)
# Browser origins allowed to call the API directly (the Angular dev proxy and the
# Docker nginx proxy call it server-side, so they do not need CORS).
CORS(app, origins=os.environ.get("CORS_ORIGINS", "http://localhost:4200").split(","))


@app.get("/health")
def health():
    return jsonify(status="ok", features=len(FEATURES), feature_names=FEATURES, task=TASK,
                   model=BUNDLE["model_name"], model_version=BUNDLE["model_version"],
                   scouting_players=len(SCOUTING.df))


@app.get("/schema")
def schema():
    return jsonify(fields=RAW_SCHEMA, typical_values=BUNDLE["reference_record"])


@app.get("/model-info")
def model_info():
    return jsonify(BUNDLE["metrics"])


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if isinstance(data, dict) and set(data) == {"features"} and isinstance(data["features"], dict):
        data = data["features"]  # accept {"features": {...}} as well
    try:
        record = validate_record(data)
    except SchemaError as exc:
        body = {"error": str(exc)}
        if hasattr(exc, "missing"):
            body.update(missing=exc.missing, extra=exc.extra)
        return jsonify(body), 400

    try:
        result = predict_with_explanation(BUNDLE, record)
        result.update(
            prediction=result["predicted_class"],
            task=TASK,
            model=BUNDLE["model_name"],
            model_version=BUNDLE["model_version"],
            similar_players=similar_players(BUNDLE, record),
            warnings=drift_warnings(BUNDLE, record),
            disclaimer="Research/teaching prototype only; profile data gives limited positional signal.",
        )
        return jsonify(result)
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify(error="Prediction processing failed"), 500


# --------------------------------------------------------------------------- #
# Squad Gap & Free-Agent Finder
# --------------------------------------------------------------------------- #
@app.errorhandler(QueryError)
def bad_query(exc):
    return jsonify(error=str(exc)), 400


@app.get("/scouting/meta")
def scouting_meta():
    return jsonify(SCOUTING.meta())


@app.get("/scouting/clubs")
def scouting_clubs():
    return jsonify(clubs=SCOUTING.search_clubs(request.args.get("q", "")))


@app.get("/scouting/clubs/<int:club_id>")
def scouting_squad(club_id: int):
    try:
        return jsonify(SCOUTING.squad(club_id))
    except KeyError:
        return jsonify(error=f"No current players listed for club {club_id}"), 404


@app.get("/scouting/market")
def scouting_market():
    return jsonify(SCOUTING.market(request.args.to_dict()))


@app.get("/scouting/players/<int:player_id>/replacements")
def scouting_replacements(player_id: int):
    try:
        return jsonify(SCOUTING.replacements(player_id, request.args.get("availability", "any")))
    except KeyError:
        return jsonify(error=f"Player {player_id} is not in the current-player index"), 404


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")), debug=False)
