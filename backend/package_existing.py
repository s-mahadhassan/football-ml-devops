"""
backend/package_existing.py
Loads the fitted model artifacts and packages them into backend/models/model_bundle.joblib.
"""

from pathlib import Path
import joblib

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
SOURCE_DIR = ROOT_DIR / "model_export"
MODELS_DIR = BASE_DIR / "models"

MODELS_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = SOURCE_DIR / "player_position_rf_model.pkl"
ENCODER_PATH = SOURCE_DIR / "position_label_encoder.pkl"
SCALER_PATH = SOURCE_DIR / "similarity_scaler.pkl"
BUNDLE_OUTPUT = MODELS_DIR / "model_bundle.joblib"

FEATURES = ["age", "height", "contract_duration_days"]

def package():
    print(f"Loading artifacts from {SOURCE_DIR}...")
    rf_model = joblib.load(MODEL_PATH)
    label_encoder = joblib.load(ENCODER_PATH)
    similarity_scaler = joblib.load(SCALER_PATH)

    bundle = {
        "pipeline": rf_model,
        "features": FEATURES,
        "target_classes": list(label_encoder.classes_),
        "label_encoder": label_encoder,
        "scaler": similarity_scaler,
        "task": "classification"
    }

    print(f"Saving bundled artifact to {BUNDLE_OUTPUT} (compressed)...")
    joblib.dump(bundle, BUNDLE_OUTPUT, compress=3)

    size_mb = BUNDLE_OUTPUT.stat().st_size / (1024 * 1024)
    print(f"Successfully created bundle: {BUNDLE_OUTPUT.name} ({size_mb:.2f} MB)")
    print(f"Features ({len(FEATURES)}): {FEATURES}")
    print(f"Target classes: {bundle['target_classes']}")

if __name__ == "__main__":
    package()
