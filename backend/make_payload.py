"""
backend/make_payload.py
Takes the first row of data/sample_inputs.csv (raw API input schema) and writes
backend/test_payload.json. Run from the project root: python backend/make_payload.py
"""

from pathlib import Path
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.ml.features import RAW_FIELDS, validate_record  # noqa: E402

df = pd.read_csv(ROOT / "data/sample_inputs.csv", nrows=1)
missing = [f for f in RAW_FIELDS if f not in df.columns]
if missing:
    raise ValueError(f"Sample CSV missing columns: {missing}")

row = df.loc[0, RAW_FIELDS]
payload = {k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in row.items()}
validate_record(payload)  # fail early if the sample does not match the schema

out = ROOT / "backend/test_payload.json"
out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
print(f"Generated {out.name} with {len(payload)} fields: {list(payload)}")
