"""
backend/ml/quality_gate.py
CI model-quality gate. Fails (exit code 1) when a freshly retrained model:
  * scores below the absolute thresholds in quality_gate.json,
  * does not beat the majority-class and original 3-feature baselines by the required margin, or
  * differs from the committed metrics by more than the reproducibility tolerance.

Usage (from project root):
    python -m backend.ml.quality_gate build/ci-model/metrics.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE = Path(__file__).with_name("quality_gate.json")
COMMITTED = ROOT / "backend" / "models" / "metrics.json"


def evaluate(metrics: dict, committed: dict | None, gate: dict) -> list[tuple[str, bool, str]]:
    test, base = metrics["test"], metrics["baseline_test"]
    checks = [
        ("macro-F1 >= minimum", test["macro_f1"] >= gate["min_macro_f1"],
         f"{test['macro_f1']:.4f} vs {gate['min_macro_f1']}"),
        ("accuracy >= minimum", test["accuracy"] >= gate["min_accuracy"],
         f"{test['accuracy']:.4f} vs {gate['min_accuracy']}"),
        ("ROC-AUC >= minimum", test["roc_auc_ovr_macro"] >= gate["min_roc_auc"],
         f"{test['roc_auc_ovr_macro']:.4f} vs {gate['min_roc_auc']}"),
    ]
    majority = base["Majority baseline"]["accuracy"]
    checks.append(("beats majority baseline", test["accuracy"] - majority >= gate["min_gain_over_majority"],
                   f"+{test['accuracy'] - majority:.4f} accuracy (need +{gate['min_gain_over_majority']})"))
    original = base["Original RF (3 features)"]["macro_f1"]
    checks.append(("beats original 3-feature model", test["macro_f1"] - original >= gate["min_gain_over_original"],
                   f"+{test['macro_f1'] - original:.4f} macro-F1 (need +{gate['min_gain_over_original']})"))
    for cls, minimum in gate["min_class_f1"].items():
        f1 = metrics["per_class"][cls]["f1-score"]
        checks.append((f"{cls} F1 >= minimum", f1 >= minimum, f"{f1:.4f} vs {minimum}"))
    if committed is not None:
        drift = abs(test["macro_f1"] - committed["test"]["macro_f1"])
        checks.append(("reproducible vs committed model", drift <= gate["reproducibility_tolerance"],
                       f"|Δ macro-F1| = {drift:.4f} (tolerance {gate['reproducibility_tolerance']})"))
    return checks


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else COMMITTED
    metrics = json.loads(path.read_text(encoding="utf-8"))
    gate = json.loads(GATE.read_text(encoding="utf-8"))
    committed = None
    if path.resolve() != COMMITTED.resolve() and COMMITTED.exists():
        committed = json.loads(COMMITTED.read_text(encoding="utf-8"))

    checks = evaluate(metrics, committed, gate)
    print(f"Model quality gate — {metrics['selected_model']} v{metrics['model_version']}")
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    failed = [n for n, ok, _ in checks if not ok]
    print("RESULT:", "PASSED" if not failed else f"FAILED ({len(failed)} check(s))")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
