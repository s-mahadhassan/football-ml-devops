"""
ml-service/ml/train.py
Reproducible training + evaluation for the football position classifier.

Run from the project root:
    PYTHONPATH=ml-service python -m ml.train                      # writes the deployable artifacts
    PYTHONPATH=ml-service python -m ml.train --out build/ci-model # CI: retrain into a scratch folder

Steps
  1. Load dataset/player_profiles.csv and engineer features (ml-service/ml/features.py).
  2. Stratified 70/30 train/test split (same split ratio as the base paper).
  3. 5-fold stratified cross-validation on the training part for every candidate:
     majority baseline, the ORIGINAL 3-feature Random Forest, and the base
     paper's algorithms (Random Forest, Naive Bayes, AdaBoost) plus
     Histogram Gradient Boosting on the full feature set.
  4. Select the best candidate by mean CV macro-F1, evaluate once on the test set.
  5. Save the model bundle, metrics.json, model card and figures.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (AdaBoostClassifier, HistGradientBoostingClassifier,
                              RandomForestClassifier)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline

from .features import (CLASSES, MODEL_FEATURES, NUMERIC_RAW, RAW_SCHEMA, SIMILARITY_FEATURES,
                       TARGET, engineer, raw_frame_from_profiles)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dataset" / "player_profiles.csv"
SEED = 42
MODEL_VERSION = "2.0.0"
ORIGINAL_FEATURES = ["age", "height", "contract_duration_days"]


def imputed(model) -> Pipeline:
    return Pipeline([("impute", SimpleImputer(strategy="median")), ("model", model)])


def candidates() -> dict[str, tuple[Pipeline, list[str]]]:
    rf = RandomForestClassifier(n_estimators=150, min_samples_leaf=5, n_jobs=-1, random_state=SEED)
    return {
        "Majority baseline": (imputed(DummyClassifier(strategy="most_frequent")), MODEL_FEATURES),
        "Original RF (3 features)": (imputed(clone(rf)), ORIGINAL_FEATURES),
        "Random Forest": (imputed(clone(rf)), MODEL_FEATURES),
        "Naive Bayes": (imputed(GaussianNB()), MODEL_FEATURES),
        "AdaBoost": (imputed(AdaBoostClassifier(n_estimators=100, random_state=SEED)), MODEL_FEATURES),
        "Hist Gradient Boosting": (Pipeline([("model", HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.08, max_leaf_nodes=31, early_stopping=True,
            random_state=SEED))]), MODEL_FEATURES),
        # Ablation: re-weight classes to favour minority positions.
        "Hist Gradient Boosting (class-balanced)": (Pipeline([("model", HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.08, max_leaf_nodes=31, early_stopping=True,
            class_weight="balanced", random_state=SEED))]), MODEL_FEATURES),
    }


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    df = pd.read_csv(DATA, low_memory=False)
    df = df[df[TARGET].isin(CLASSES)]
    raw = raw_frame_from_profiles(df)
    keep = raw["age"].between(15, 50)  # same range the API accepts
    df, raw = df[keep], raw[keep]
    return df, raw, df[TARGET].reset_index(drop=True)


def test_metrics(y_true, y_pred, proba) -> dict:
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "macro_precision": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "macro_recall": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "macro_f1": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "weighted_f1": f1_score(y_true, y_pred, average="weighted", zero_division=0),
        "roc_auc_ovr_macro": roc_auc_score(y_true, proba, multi_class="ovr", average="macro"),
    }


def similarity_table(df: pd.DataFrame, raw: pd.DataFrame, X: pd.DataFrame) -> dict:
    active = (raw["club_status"].eq("active") & raw["height"].notna()).to_numpy()
    matrix = X.loc[active, SIMILARITY_FEATURES].astype(float).to_numpy()
    mean, std = matrix.mean(axis=0), matrix.std(axis=0)
    std[std == 0] = 1.0
    src, rw = df[active], raw[active]
    players = [
        {"name": str(n).rsplit(" (", 1)[0], "club": str(c), "position": str(p),
         "detailed_position": str(dp), "age": int(a), "height": int(h), "foot": str(f)}
        for n, c, p, dp, a, h, f in zip(src["player_name"], src["current_club_name"], src[TARGET],
                                        src["position"], rw["age"], rw["height"], rw["foot"])
    ]
    return {"features": SIMILARITY_FEATURES, "mean": mean, "std": std,
            "matrix": ((matrix - mean) / std).astype(np.float32), "players": players}


def save_figures(out: Path, comparison: pd.DataFrame, cm: np.ndarray, importance: pd.Series) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir = out / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    ax = comparison[["cv_macro_f1", "cv_accuracy"]].plot.barh(figsize=(8, 4.2), color=["#2a6a9c", "#9cc3e0"])
    ax.set_xlabel("Score (5-fold CV mean)")
    ax.set_title("Model comparison")
    ax.invert_yaxis()
    plt.tight_layout(); plt.savefig(fig_dir / "model_comparison.png", dpi=150); plt.close()

    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    norm = cm / cm.sum(axis=1, keepdims=True)
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(CLASSES)), CLASSES, rotation=30); ax.set_yticks(range(len(CLASSES)), CLASSES)
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            ax.text(j, i, f"{cm[i, j]}\n{norm[i, j]:.0%}", ha="center", va="center",
                    color="white" if norm[i, j] > 0.5 else "black", fontsize=8)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.set_title("Confusion matrix (test set)")
    plt.tight_layout(); plt.savefig(fig_dir / "confusion_matrix.png", dpi=150); plt.close()

    ax = importance.sort_values().plot.barh(figsize=(7, 5), color="#2a6a9c")
    ax.set_xlabel("Mean drop in macro-F1 when shuffled"); ax.set_title("Permutation feature importance")
    plt.tight_layout(); plt.savefig(fig_dir / "feature_importance.png", dpi=150); plt.close()


def model_card(metrics: dict) -> str:
    t, rows = metrics["test"], metrics["comparison"]
    table = "\n".join(
        f"| {name} | {r['cv_accuracy']:.3f} | {r['cv_macro_f1']:.3f} ± {r['cv_macro_f1_std']:.3f} |"
        for name, r in rows.items())
    per_class = "\n".join(
        f"| {c} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1-score']:.3f} | {int(v['support'])} |"
        for c, v in metrics["per_class"].items())
    return f"""# Model card — Football position classifier v{metrics['model_version']}

*Generated by `python -m ml.train` on {metrics['trained_at']}. Do not edit by hand.*

## Intended use
Research and teaching prototype that suggests a player's main field position
(Attack, Defender, Goalkeeper, Midfield) from **public profile data only**, to support scouts
with an explainable first guess and a list of similar real players. It is not a
performance or transfer-value model and must not be used as the sole basis of decisions.

## Data
* Source: Transfermarkt player profiles (`dataset/player_profiles.csv`), snapshot ≈ 2025-09-15.
* Rows used: {metrics['data']['rows']:,} (age 15–50, known main position). Train/test: 70/30 stratified, seed {SEED}.
* Class balance: {', '.join(f'{k} {v:.1%}' for k, v in metrics['data']['class_share'].items())}.
* Known gaps: height missing for {metrics['data']['missing_share']['height']:.0%}, contract end missing for
  {metrics['data']['missing_share']['contract_duration_days']:.0%} of rows (imputed with training medians).

## Model selection (5-fold stratified CV on the training split)
| Candidate | Accuracy | Macro-F1 |
|---|---|---|
{table}

Selected: **{metrics['selected_model']}** (highest mean CV macro-F1).

## Held-out test performance ({metrics['data']['test_rows']:,} rows)
| Metric | Value |
|---|---|
| Accuracy | {t['accuracy']:.4f} |
| Balanced accuracy | {t['balanced_accuracy']:.4f} |
| Macro precision | {t['macro_precision']:.4f} |
| Macro recall | {t['macro_recall']:.4f} |
| Macro F1 | {t['macro_f1']:.4f} |
| ROC-AUC (one-vs-rest, macro) | {t['roc_auc_ovr_macro']:.4f} |

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
{per_class}

## Explainability
* Global: permutation importance (see `figures/feature_importance.png`).
* Local: every API prediction returns per-input occlusion contributions and the 5 most similar real players.

## Limitations
Profile attributes carry limited positional signal; outfield positions overlap heavily.
Predictions for inputs outside the 1st–99th percentile training range are flagged by the API.

## Environment
Python {metrics['environment']['python']}, scikit-learn {metrics['environment']['sklearn']}.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None,
                        help="Output folder (default: write deployable artifacts in place)")
    args = parser.parse_args()
    started = time.time()

    df, raw, y = load()
    df, raw = df.reset_index(drop=True), raw.reset_index(drop=True)
    X = engineer(raw)
    idx_train, idx_test = train_test_split(np.arange(len(y)), test_size=0.30, stratify=y, random_state=SEED)
    X_train, X_test, y_train, y_test = X.iloc[idx_train], X.iloc[idx_test], y.iloc[idx_train], y.iloc[idx_test]

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    comparison = {}
    for name, (pipe, cols) in candidates().items():
        scores = cross_validate(pipe, X_train[cols], y_train, cv=cv,
                                scoring={"acc": "accuracy", "f1": "f1_macro"}, n_jobs=1)
        comparison[name] = {"cv_accuracy": float(scores["test_acc"].mean()),
                            "cv_macro_f1": float(scores["test_f1"].mean()),
                            "cv_macro_f1_std": float(scores["test_f1"].std())}
        print(f"{name:28s} CV acc={comparison[name]['cv_accuracy']:.4f} "
              f"macro-F1={comparison[name]['cv_macro_f1']:.4f}", flush=True)

    selectable = {k: v for k, v in comparison.items() if k not in ("Majority baseline", "Original RF (3 features)")}
    best = max(selectable, key=lambda k: selectable[k]["cv_macro_f1"])
    pipe, cols = candidates()[best]
    pipe.fit(X_train[cols], y_train)
    pred, proba = pipe.predict(X_test[cols]), pipe.predict_proba(X_test[cols])
    assert list(pipe.classes_) == CLASSES

    # Test-set scores for the baselines too, so the paper can compare like with like.
    baseline_test = {}
    for name in ("Majority baseline", "Original RF (3 features)"):
        bp, bc = candidates()[name]
        bp.fit(X_train[bc], y_train)
        baseline_test[name] = test_metrics(y_test, bp.predict(X_test[bc]), bp.predict_proba(X_test[bc]))

    sample = X_test.sample(n=min(6000, len(X_test)), random_state=SEED)
    perm = permutation_importance(pipe, sample, y_test.loc[sample.index], scoring="f1_macro",
                                  n_repeats=5, random_state=SEED, n_jobs=1)
    importance = pd.Series(perm.importances_mean, index=cols)

    raw_train = raw.iloc[idx_train]
    reference = {}
    for spec in RAW_SCHEMA:
        col = raw_train[spec["name"]]
        if spec["kind"] == "number":
            reference[spec["name"]] = round(float(col.median()), 1)
        elif spec["kind"] == "boolean":
            reference[spec["name"]] = bool(col.mode().iloc[0])
        else:
            reference[spec["name"]] = str(col.mode().iloc[0])
    ranges = {c: {"p01": round(float(raw_train[c].quantile(0.01)), 1),
                  "p99": round(float(raw_train[c].quantile(0.99)), 1)} for c in NUMERIC_RAW}

    cm = confusion_matrix(y_test, pred, labels=CLASSES)
    report = classification_report(y_test, pred, labels=CLASSES, output_dict=True, zero_division=0)
    metrics = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "selected_model": best,
        "features": cols,
        "data": {
            "rows": int(len(y)), "train_rows": int(len(y_train)), "test_rows": int(len(y_test)),
            "class_share": {c: float(v) for c, v in y.value_counts(normalize=True).reindex(CLASSES).items()},
            "missing_share": {c: float(raw[c].isna().mean()) for c in NUMERIC_RAW},
        },
        "comparison": comparison,
        "test": test_metrics(y_test, pred, proba),
        "baseline_test": baseline_test,
        "per_class": {c: report[c] for c in CLASSES},
        "confusion_matrix": cm.tolist(),
        "permutation_importance": importance.sort_values(ascending=False).round(5).to_dict(),
        "environment": {"python": platform.python_version(), "sklearn": sklearn.__version__},
        "training_seconds": round(time.time() - started, 1),
    }

    bundle = {
        "pipeline": pipe, "features": cols, "classes": CLASSES, "task": "classification",
        "model_name": best, "model_version": MODEL_VERSION, "raw_schema": RAW_SCHEMA,
        "reference_record": reference, "input_ranges": ranges,
        "similarity": similarity_table(df, raw, X),
        "metrics": {k: metrics[k] for k in ("selected_model", "test", "trained_at", "model_version")},
        "sklearn_version": sklearn.__version__,
    }

    if args.out is None:
        models_dir, docs_dir, report_json = ROOT / "ml-service/models", ROOT / "docs", ROOT / "frontend/public/model-report.json"
    else:
        models_dir = docs_dir = args.out
        report_json = args.out / "model-report.json"
    for d in (models_dir, docs_dir, report_json.parent):
        d.mkdir(parents=True, exist_ok=True)

    joblib.dump(bundle, models_dir / "model_bundle.joblib", compress=3)
    (models_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (docs_dir / "model_card.md").write_text(model_card(metrics), encoding="utf-8")
    report_json.write_text(json.dumps({k: metrics[k] for k in (
        "model_version", "trained_at", "selected_model", "data", "comparison", "test",
        "baseline_test", "per_class", "permutation_importance")}, indent=2), encoding="utf-8")
    save_figures(docs_dir, pd.DataFrame(comparison).T, cm, importance)

    t = metrics["test"]
    print(f"\nSelected {best}: test accuracy={t['accuracy']:.4f} macro-F1={t['macro_f1']:.4f} "
          f"AUC={t['roc_auc_ovr_macro']:.4f}  ({metrics['training_seconds']}s)")
    print(f"Artifacts written to {models_dir}")


if __name__ == "__main__":
    main()
