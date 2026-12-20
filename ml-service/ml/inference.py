"""
ml-service/ml/inference.py
Prediction helpers used by the Flask API:
  * predict_with_explanation - class probabilities + per-input contributions
  * similar_players          - nearest real players in the reference table
  * drift_warnings           - inputs outside the training distribution
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .features import RAW_SCHEMA, engineer, record_to_frame


def predict_with_explanation(bundle: dict, record: dict[str, Any]) -> dict[str, Any]:
    """Predict one record and explain it by occlusion.

    For every raw input we replace its value with the training "typical"
    value (median / most frequent) and re-score. The drop in the predicted
    class probability is that input's contribution: positive values pushed the
    model TOWARDS the prediction, negative values pushed it away.
    All variants are scored in a single predict_proba call.
    """
    model = bundle["pipeline"]
    classes = list(bundle["classes"])
    reference = bundle["reference_record"]

    variants = [dict(record)]
    names = []
    for spec in RAW_SCHEMA:
        name = spec["name"]
        if record[name] == reference[name]:
            continue  # already typical: contribution is exactly zero
        changed = dict(record)
        changed[name] = reference[name]
        variants.append(changed)
        names.append(name)

    raw = pd.DataFrame([{k: (np.nan if v is None else v) for k, v in r.items()} for r in variants])
    probas = model.predict_proba(engineer(raw))
    base = probas[0]
    top = int(np.argmax(base))

    labels = {s["name"]: s["label"] for s in RAW_SCHEMA}
    contributions = [
        {"feature": n, "label": labels[n], "value": record[n],
         "typical_value": reference[n], "contribution": round(float(base[top] - p[top]), 4)}
        for n, p in zip(names, probas[1:])
    ]
    contributions.sort(key=lambda c: abs(c["contribution"]), reverse=True)

    return {
        "predicted_class": classes[top],
        "confidence": round(float(base[top]), 4),
        "class_probabilities": {c: round(float(p), 4) for c, p in zip(classes, base)},
        "explanation": contributions,
    }


def similar_players(bundle: dict, record: dict[str, Any], k: int = 5) -> list[dict[str, Any]]:
    """k nearest active players by scaled age/height/foot (Euclidean distance)."""
    sim = bundle["similarity"]
    feats = record_to_frame(record)[sim["features"]].astype(float).to_numpy()[0]
    feats = np.where(np.isnan(feats), sim["mean"], feats)  # unknown height -> average
    query = (feats - sim["mean"]) / sim["std"]
    dist = np.sqrt(((sim["matrix"] - query) ** 2).sum(axis=1))
    idx = np.argpartition(dist, k)[:k]
    idx = idx[np.argsort(dist[idx])]
    return [{**sim["players"][i], "distance": round(float(dist[i]), 3)} for i in idx]


def drift_warnings(bundle: dict, record: dict[str, Any]) -> list[str]:
    """Warn when a numeric input is outside the 1st-99th percentile seen in training."""
    warnings = []
    for name, rng in bundle["input_ranges"].items():
        value = record.get(name)
        if value is None:
            warnings.append(f"{name} is unknown; the model imputed a typical value.")
        elif value < rng["p01"] or value > rng["p99"]:
            warnings.append(
                f"{name}={value:g} is outside the typical training range "
                f"({rng['p01']:g}-{rng['p99']:g}); treat this prediction with caution.")
    return warnings
