"""
backend/tests/test_structure.py
Portable repository smoke test checking critical file presence.
"""

from pathlib import Path


def test_source_files_exist():
    root = Path(__file__).resolve().parents[2]
    assert (root / "backend/app.py").exists(), "backend/app.py missing"
    assert (root / "backend/models/model_bundle.joblib").exists(), "backend/models/model_bundle.joblib missing"
    assert (root / "backend/test_payload.json").exists(), "backend/test_payload.json missing"
    assert (root / "data/sample_inputs.csv").exists(), "data/sample_inputs.csv missing"
    assert (root / "README.md").exists(), "README.md missing"
