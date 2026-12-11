"""
backend/scouting/index.py
Builds the compact player index used by the Squad Gap & Free-Agent Finder.

    python -m backend.scouting.index            # writes backend/models/scouting_index.csv.gz

Only current, living players aged 15-40 are kept: those at a club ("active") and
those listed as "Without Club" ("free"). Ages and contract windows are measured
at the dataset snapshot date (REFERENCE_DATE), never at "today".
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from backend.ml.features import REFERENCE_DATE

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "player_profiles.csv"
INDEX_PATH = ROOT / "backend" / "models" / "scouting_index.csv.gz"

NOT_A_CLUB = {"Retired", "Unknown", "---", "Career break", "Without Club"}
GROUPS = ["Goalkeeper", "Defender", "Midfield", "Attack"]


def build_index(df: pd.DataFrame) -> pd.DataFrame:
    club = df["current_club_name"].fillna("Unknown")
    free = club.eq("Without Club")
    active = ~club.isin(NOT_A_CLUB) & df["current_club_id"].notna()
    alive = df["date_of_death"].isna()
    keep = (free | active) & alive & df["main_position"].isin(GROUPS)
    d = df[keep].copy()

    dob = pd.to_datetime(d["date_of_birth"], errors="coerce")
    age = ((REFERENCE_DATE - dob).dt.days / 365.25).round(1)

    # "Silvio Adzic (12345)" -> "Silvio Adzic"; fall back to the URL slug.
    name = d["player_name"].fillna("").str.replace(r"\s*\(\d+\)$", "", regex=True).str.strip()
    name = name.where(name.ne(""), d["player_slug"].fillna("").str.replace("-", " ").str.title())

    detailed = d["position"].fillna(d["main_position"]).str.split(" - ").str[-1]
    citizenship = d["citizenship"].fillna("").str.split("  ")
    height = pd.to_numeric(d["height"], errors="coerce")
    agent = d["player_agent_name"].where(~d["player_agent_name"].isin(["no agent"]))

    out = pd.DataFrame({
        "player_id": d["player_id"].astype(int),
        "name": name,
        "slug": d["player_slug"].fillna(""),
        "age": age,
        "height": height.where(height > 0),
        "foot": d["foot"].where(d["foot"].isin(["right", "left", "both"])),
        "group": d["main_position"],
        "position": detailed,
        "status": free[keep].map({True: "free", False: "active"}),
        "club_id": d["current_club_id"].where(active[keep]).astype("Int64"),
        "club": d["current_club_name"].where(active[keep]),
        "joined": pd.to_datetime(d["joined"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "contract_expires": pd.to_datetime(d["contract_expires"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "on_loan": d["on_loan_from_club_id"].notna(),
        "nationality": citizenship.str[0].replace("", None),
        "second_nationality": citizenship.str[1],
        "is_eu": d["is_eu"].astype(str).eq("True"),
        "agent": agent,
    })
    out = out[out["age"].between(15, 40)]
    return out.sort_values("player_id").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--out", type=Path, default=INDEX_PATH)
    args = parser.parse_args()
    index = build_index(pd.read_csv(DATA, low_memory=False))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the gzip bytes identical between runs (reproducible artifact).
    index.to_csv(args.out, index=False, compression={"method": "gzip", "mtime": 0})
    counts = index["status"].value_counts().to_dict()
    print(f"Wrote {args.out} - {len(index)} players ({counts}), "
          f"{index['club_id'].nunique()} clubs, snapshot {REFERENCE_DATE.date()}")


if __name__ == "__main__":
    main()
