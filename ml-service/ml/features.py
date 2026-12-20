"""
ml-service/ml/features.py
Single source of truth for the input schema and feature engineering.

The SAME functions are used by the training script (on the Transfermarkt CSV)
and by the Flask API (on one JSON record), so training/serving skew is avoided.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

# Snapshot date of dataset/player_profiles.csv (latest "joined" dates are 2025-09).
REFERENCE_DATE = pd.Timestamp("2025-09-15")

TARGET = "main_position"
CLASSES = ["Attack", "Defender", "Goalkeeper", "Midfield"]

FOOT_OPTIONS = ["right", "left", "both", "unknown"]
CLUB_STATUS_OPTIONS = ["active", "without_club", "retired"]
NO_CLUB_NAMES = {"Without Club", "Unknown", "---", "Career break"}

# Raw inputs accepted by the API / Angular form.
# nullable=True means the value may be unknown (sent as null); the model imputes it.
RAW_SCHEMA: list[dict[str, Any]] = [
    {"name": "age", "label": "Age (years)", "kind": "number", "min": 15, "max": 50, "nullable": False},
    {"name": "height", "label": "Height (cm)", "kind": "number", "min": 150, "max": 210, "nullable": True},
    {"name": "foot", "label": "Preferred foot", "kind": "category", "options": FOOT_OPTIONS, "nullable": False},
    {"name": "contract_duration_days", "label": "Contract length (days)", "kind": "number", "min": 0, "max": 4000, "nullable": True},
    {"name": "days_at_club", "label": "Days at current club", "kind": "number", "min": 0, "max": 9000, "nullable": True},
    {"name": "club_status", "label": "Club status", "kind": "category", "options": CLUB_STATUS_OPTIONS, "nullable": False},
    {"name": "is_eu", "label": "EU citizen", "kind": "boolean", "nullable": False},
    {"name": "dual_nationality", "label": "Dual nationality", "kind": "boolean", "nullable": False},
    {"name": "has_agent", "label": "Has an agent", "kind": "boolean", "nullable": False},
    {"name": "on_loan", "label": "Currently on loan", "kind": "boolean", "nullable": False},
    {"name": "has_social_media", "label": "Public social media", "kind": "boolean", "nullable": False},
    {"name": "has_kit_sponsor", "label": "Personal kit sponsor", "kind": "boolean", "nullable": False},
]
RAW_FIELDS = [f["name"] for f in RAW_SCHEMA]
NUMERIC_RAW = [f["name"] for f in RAW_SCHEMA if f["kind"] == "number"]

# Engineered model features, in the exact column order the model was trained on.
MODEL_FEATURES = [
    "age", "height", "contract_duration_days", "days_at_club",
    "foot_right", "foot_left", "foot_both", "foot_unknown",
    "club_retired", "club_without",
    "is_eu", "dual_nationality", "has_agent", "on_loan",
    "has_social_media", "has_kit_sponsor",
]

# Features used by the similar-player finder (scaled Euclidean distance).
SIMILARITY_FEATURES = ["age", "height", "foot_right", "foot_left", "foot_both"]


class SchemaError(ValueError):
    """Raised when an API record does not match RAW_SCHEMA."""


# --------------------------------------------------------------------------- #
# Dataset -> raw records
# --------------------------------------------------------------------------- #
def raw_frame_from_profiles(df: pd.DataFrame) -> pd.DataFrame:
    """Convert Transfermarkt player_profiles.csv columns to RAW_SCHEMA columns."""
    dob = pd.to_datetime(df["date_of_birth"], errors="coerce")
    joined = pd.to_datetime(df["joined"], errors="coerce")
    expires = pd.to_datetime(df["contract_expires"], errors="coerce")

    height = pd.to_numeric(df["height"], errors="coerce")
    height = height.where(height > 0)  # 0.0 means "unknown" in this dataset

    contract = (expires - joined).dt.days
    contract = contract.where(contract >= 0)
    at_club = (REFERENCE_DATE - joined).dt.days
    at_club = at_club.where(at_club >= 0)

    club = df["current_club_name"].fillna("Unknown")
    status = np.where(club.eq("Retired"), "retired",
                      np.where(club.isin(NO_CLUB_NAMES), "without_club", "active"))

    foot = df["foot"].where(df["foot"].isin(["right", "left", "both"]), "unknown")

    return pd.DataFrame({
        "age": (REFERENCE_DATE - dob).dt.days / 365.25,
        "height": height,
        "foot": foot,
        "contract_duration_days": contract,
        "days_at_club": at_club,
        "club_status": status,
        "is_eu": df["is_eu"].astype(str).eq("True"),
        "dual_nationality": df["citizenship"].astype(str).str.contains("  ", regex=False),
        "has_agent": df["player_agent_id"].notna(),
        "on_loan": df["on_loan_from_club_id"].notna(),
        "has_social_media": df["social_media_url"].notna(),
        "has_kit_sponsor": df["outfitter"].notna(),
    }, index=df.index)


# --------------------------------------------------------------------------- #
# Raw records -> model features
# --------------------------------------------------------------------------- #
def engineer(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn RAW_SCHEMA columns into MODEL_FEATURES (numeric, NaN allowed)."""
    out = pd.DataFrame(index=raw.index)
    for col in NUMERIC_RAW:
        out[col] = pd.to_numeric(raw[col], errors="coerce").astype(float)
    for foot in FOOT_OPTIONS:
        out[f"foot_{foot}"] = raw["foot"].eq(foot).astype(int)
    out["club_retired"] = raw["club_status"].eq("retired").astype(int)
    out["club_without"] = raw["club_status"].eq("without_club").astype(int)
    for col in ["is_eu", "dual_nationality", "has_agent", "on_loan",
                "has_social_media", "has_kit_sponsor"]:
        out[col] = raw[col].astype(bool).astype(int)
    return out[MODEL_FEATURES]


# --------------------------------------------------------------------------- #
# API record validation
# --------------------------------------------------------------------------- #
_TRUE = {"true", "yes", "1", "y"}
_FALSE = {"false", "no", "0", "n"}


def _to_bool(name: str, value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in _TRUE | _FALSE:
        return value.strip().lower() in _TRUE
    raise SchemaError(f"'{name}' must be true/false or Yes/No")


def validate_record(data: Any) -> dict[str, Any]:
    """Validate one JSON object against RAW_SCHEMA and return a clean record."""
    if not isinstance(data, dict):
        raise SchemaError("Expected a JSON object")
    missing = [f for f in RAW_FIELDS if f not in data]
    extra = [k for k in data if k not in RAW_FIELDS]
    if missing or extra:
        err = SchemaError("Input schema mismatch")
        err.missing, err.extra = missing, extra  # type: ignore[attr-defined]
        raise err

    clean: dict[str, Any] = {}
    for spec in RAW_SCHEMA:
        name, value = spec["name"], data[spec["name"]]
        if value is None or value == "":
            if not spec["nullable"]:
                raise SchemaError(f"'{name}' is required")
            clean[name] = None
            continue
        if spec["kind"] == "number":
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise SchemaError(f"'{name}' must be a number") from None
            if isinstance(value, bool) or not math.isfinite(number):
                raise SchemaError(f"'{name}' must be a finite number")
            if not spec["min"] <= number <= spec["max"]:
                raise SchemaError(f"'{name}' must be between {spec['min']} and {spec['max']}")
            clean[name] = number
        elif spec["kind"] == "category":
            text = str(value).strip().lower()
            if text not in spec["options"]:
                raise SchemaError(f"'{name}' must be one of {spec['options']}")
            clean[name] = text
        else:
            clean[name] = _to_bool(name, value)
    return clean


def record_to_frame(record: dict[str, Any]) -> pd.DataFrame:
    """One validated record -> one-row MODEL_FEATURES frame."""
    raw = pd.DataFrame([{k: (np.nan if v is None else v) for k, v in record.items()}])
    return engineer(raw)
