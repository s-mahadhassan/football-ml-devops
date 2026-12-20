"""
ml-service/tests/test_structure.py
Portable repository smoke test checking critical file presence.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_source_files_exist():
    for path in [
        "ml-service/app.py", "ml-service/ml/features.py", "ml-service/ml/train.py",
        "ml-service/ml/quality_gate.py", "ml-service/ml/quality_gate.json",
        "ml-service/models/model_bundle.joblib", "ml-service/models/metrics.json",
        "ml-service/test_payload.json", "ml-service/requirements.txt",
        "dataset/sample_inputs.csv", "dataset/player_profiles.csv",
        "frontend/package.json", "docs/model_card.md", "README.md",
    ]:
        assert (ROOT / path).exists(), f"{path} missing"
