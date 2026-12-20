"""
ml-service/tests/test_features.py
Unit tests for feature engineering and the model quality gate (no model needed).
"""

from pathlib import Path
import json
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml-service"))

from ml.features import (MODEL_FEATURES, REFERENCE_DATE, SchemaError,  # noqa: E402
                                 raw_frame_from_profiles, record_to_frame, validate_record)
from ml.quality_gate import evaluate  # noqa: E402

RECORD = {"age": 24, "height": 190, "foot": "Left", "contract_duration_days": 1460,
          "days_at_club": 400, "club_status": "active", "is_eu": "Yes", "dual_nationality": False,
          "has_agent": True, "on_loan": "no", "has_social_media": 1, "has_kit_sponsor": 0}


def test_validate_normalises_types():
    clean = validate_record(RECORD)
    assert clean["foot"] == "left"
    assert clean["is_eu"] is True and clean["on_loan"] is False
    assert clean["has_social_media"] is True and clean["has_kit_sponsor"] is False


def test_engineered_columns_and_one_hot():
    frame = record_to_frame(validate_record(RECORD))
    assert list(frame.columns) == MODEL_FEATURES
    row = frame.iloc[0]
    assert row["foot_left"] == 1 and row["foot_right"] == 0 and row["foot_unknown"] == 0
    assert row["club_retired"] == 0 and row["club_without"] == 0


@pytest.mark.parametrize("bad", [{"age": "abc"}, {"age": 10}, {"foot": "middle"},
                                 {"is_eu": "maybe"}, {"age": None}, {"height": float("inf")}])
def test_validate_rejects_bad_values(bad):
    with pytest.raises(SchemaError):
        validate_record({**RECORD, **bad})


def test_nullable_fields_allow_none():
    clean = validate_record({**RECORD, "height": None, "contract_duration_days": ""})
    assert clean["height"] is None and clean["contract_duration_days"] is None
    assert pd.isna(record_to_frame(clean).iloc[0]["height"])


def test_profile_conversion_handles_dataset_quirks():
    df = pd.DataFrame([{
        "date_of_birth": "2000-09-15", "joined": "2024-09-15", "contract_expires": "2027-06-30",
        "height": 0.0, "foot": None, "current_club_name": "Without Club", "is_eu": True,
        "citizenship": "Spain  Brazil", "player_agent_id": None, "on_loan_from_club_id": 5.0,
        "social_media_url": None, "outfitter": "Nike",
    }])
    raw = raw_frame_from_profiles(df).iloc[0]
    assert raw["age"] == pytest.approx((REFERENCE_DATE - pd.Timestamp("2000-09-15")).days / 365.25)
    assert pd.isna(raw["height"])           # 0 cm means unknown
    assert raw["foot"] == "unknown"
    assert raw["club_status"] == "without_club"
    assert raw["dual_nationality"] and raw["on_loan"] and raw["has_kit_sponsor"]
    assert not raw["has_agent"]


def test_quality_gate_flags_regression():
    metrics = json.loads((ROOT / "ml-service/models/metrics.json").read_text(encoding="utf-8"))
    gate = json.loads((ROOT / "ml-service/ml/quality_gate.json").read_text(encoding="utf-8"))
    assert all(ok for _, ok, _ in evaluate(metrics, metrics, gate)), "committed model must pass"
    worse = json.loads(json.dumps(metrics))
    worse["test"]["macro_f1"] -= 0.05
    assert not all(ok for _, ok, _ in evaluate(worse, metrics, gate)), "a regression must fail"
