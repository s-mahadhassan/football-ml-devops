"""
backend/tests/test_structure.py
Portable repository smoke test checking critical file presence.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_source_files_exist():
    for path in [
        "backend/app.py", "backend/ml/features.py", "backend/ml/train.py",
        "backend/ml/quality_gate.py", "backend/ml/quality_gate.json",
        "backend/models/model_bundle.joblib", "backend/models/metrics.json",
        "backend/test_payload.json", "backend/requirements.txt",
        "data/sample_inputs.csv", "data/player_profiles.csv",
        "frontend/package.json", "docs/model_card.md", "README.md",
    ]:
        assert (ROOT / path).exists(), f"{path} missing"
