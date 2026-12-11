"""
backend/scouting/service.py
Squad Gap & Free-Agent Finder: practical scouting help for clubs without a scouting department.

  * search_clubs   - find a club by name (clubs are keyed by id: names are not unique)
  * squad          - squad overview + rule-based gap analysis, each gap carrying a market query
  * market         - free agents / players whose contract ends soon, with filters
  * replacements   - available players most similar to a chosen player (same position)

All dates are relative to the dataset snapshot (REFERENCE_DATE), never "today".
"""

from __future__ import annotations

import math
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.features import REFERENCE_DATE

GROUPS = ["Goalkeeper", "Defender", "Midfield", "Attack"]
GROUP_PLURAL = {"Goalkeeper": "goalkeepers", "Defender": "defenders", "Midfield": "midfielders", "Attack": "attackers"}
FOOT_OPTIONS = ["right", "left", "both"]
AVAILABILITY = {
    "free": "Without a club",
    "expiring_6m": "Contract ends within 6 months",
    "expiring_12m": "Contract ends within 12 months",
    "any": "Free or contract ends within 12 months",
}
# Minimum healthy squad shape (a deliberately simple, documented rule set).
GROUP_TARGET = {"Goalkeeper": 2, "Defender": 6, "Midfield": 6, "Attack": 4}
POSITION_TARGET = {"Centre-Back": ("Defender", 2), "Left-Back": ("Defender", 1),
                   "Right-Back": ("Defender", 1), "Centre-Forward": ("Attack", 1)}
VETERAN_AGE = 31
SMALL_SQUAD = 18
FREE_SINCE_DEFAULT_MONTHS = 12
SNAPSHOT = REFERENCE_DATE.strftime("%Y-%m-%d")


class QueryError(ValueError):
    """Bad query parameters (reported to the client as HTTP 400)."""


def _fold(text: Any) -> str:
    """Lower-case, accent-free text for forgiving name search."""
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).lower().strip()


def _clean(value: Any) -> Any:
    """pandas/numpy scalar -> JSON-safe python value."""
    if value is None or value is pd.NA or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


def _months_from_snapshot(months: int) -> pd.Timestamp:
    return REFERENCE_DATE + pd.DateOffset(months=months)


class ScoutingIndex:
    def __init__(self, path: Path):
        d = pd.read_csv(path, dtype={"club_id": "Int64"})
        d["joined_ts"] = pd.to_datetime(d["joined"], errors="coerce")
        d["expires_ts"] = pd.to_datetime(d["contract_expires"], errors="coerce")
        d.loc[d["status"].eq("free"), ["contract_expires", "expires_ts"]] = None  # stale for free agents
        active = d[d["status"].eq("active")]
        self.df = d
        clubs = active.groupby("club_id").agg(club=("club", "first"), players=("player_id", "size"))
        clubs["club_key"] = clubs["club"].map(_fold)
        top = (active.groupby(["club_id", "nationality"]).size().rename("n").reset_index()
               .sort_values(["club_id", "n"], ascending=[True, False]))
        clubs["nations"] = top.groupby("club_id").head(2).groupby("club_id")["nationality"].agg(list)
        clubs["nations"] = clubs["nations"].apply(lambda v: v if isinstance(v, list) else [])
        self.clubs = clubs
        # Scale for the similarity search (age in years, height in cm).
        def spread(s: pd.Series, fallback: float) -> float:
            v = float(s.std())
            return v if v > 0 else fallback  # tiny/constant samples would divide by zero
        self.age_std = spread(d["age"], 4.0)
        self.height_std = spread(d["height"], 6.0)
        self.height_mean = float(d["height"].mean()) if d["height"].notna().any() else 182.0

    # ------------------------------------------------------------------ meta
    def meta(self) -> dict[str, Any]:
        d = self.df
        return {
            "snapshot_date": SNAPSHOT,
            "players": int(len(d)),
            "free_agents": int(d["status"].eq("free").sum()),
            "clubs": int(len(self.clubs)),
            "groups": GROUPS,
            "positions": {g: sorted(d.loc[d["group"].eq(g), "position"].unique().tolist()) for g in GROUPS},
            "availability": AVAILABILITY,
            "rules": {"group_minimum": GROUP_TARGET,
                      "position_minimum": {p: n for p, (_, n) in POSITION_TARGET.items()},
                      "veteran_age": VETERAN_AGE},
        }

    # ------------------------------------------------------------- players
    def _player(self, row: pd.Series) -> dict[str, Any]:
        expires = row["expires_ts"]
        months_left = None
        if not pd.isna(expires):
            months_left = round((expires - REFERENCE_DATE).days / 30.44, 1)
        return {
            "id": int(row["player_id"]),
            "name": row["name"],
            "age": _clean(row["age"]),
            "height": _clean(row["height"]),
            "foot": _clean(row["foot"]),
            "group": row["group"],
            "position": row["position"],
            "status": row["status"],
            "club_id": _clean(row["club_id"]),
            "club": _clean(row["club"]),
            "contract_expires": _clean(row["contract_expires"]),
            "months_left": months_left,
            "free_since": _clean(row["joined"]) if row["status"] == "free" else None,
            "on_loan": bool(row["on_loan"]),
            "nationality": _clean(row["nationality"]),
            "second_nationality": _clean(row["second_nationality"]),
            "is_eu": bool(row["is_eu"]),
            "agent": _clean(row["agent"]),
            "profile_url": f"https://www.transfermarkt.com/{row['slug']}/profil/spieler/{int(row['player_id'])}",
        }

    # --------------------------------------------------------------- clubs
    def search_clubs(self, query: str, limit: int = 15) -> list[dict[str, Any]]:
        q = _fold(query)
        if len(q) < 2:
            raise QueryError("Type at least 2 characters of the club name")
        hits = self.clubs[self.clubs["club_key"].str.contains(q, regex=False)]
        # Exact/prefix matches first, then bigger listed squads.
        hits = hits.assign(rank=np.where(hits["club_key"].eq(q), 0, np.where(hits["club_key"].str.startswith(q), 1, 2)))
        hits = hits.sort_values(["rank", "players"], ascending=[True, False]).head(limit)
        return [{"id": int(cid), "name": r["club"], "players": int(r["players"]), "nationalities": r["nations"]}
                for cid, r in hits.iterrows()]

    def squad(self, club_id: int) -> dict[str, Any]:
        if club_id not in self.clubs.index:
            raise KeyError(club_id)
        s = self.df[self.df["club_id"].eq(club_id) & self.df["status"].eq("active")]
        s = s.assign(order=s["group"].map(GROUPS.index)).sort_values(["order", "position", "age"])
        in_6m = s["expires_ts"].le(_months_from_snapshot(6))
        in_12m = s["expires_ts"].le(_months_from_snapshot(12))

        groups = []
        for g in GROUPS:
            gs = s[s["group"].eq(g)]
            groups.append({
                "group": g,
                "count": int(len(gs)),
                "target": GROUP_TARGET[g],
                "average_age": round(float(gs["age"].mean()), 1) if len(gs) else None,
                "veterans": int(gs["age"].ge(VETERAN_AGE).sum()),
                "under_23": int(gs["age"].lt(23).sum()),
                "left_footed": int(gs["foot"].isin(["left", "both"]).sum()),
                "expiring_6m": int(in_6m[gs.index].sum()),
                "expiring_12m": int(in_12m[gs.index].sum()),
            })

        return {
            "club": {"id": int(club_id), "name": self.clubs.at[club_id, "club"]},
            "snapshot_date": SNAPSHOT,
            "listed_players": int(len(s)),
            "small_listing": bool(len(s) < SMALL_SQUAD),
            "average_age": round(float(s["age"].mean()), 1),
            "expiring_6m": int(in_6m.sum()),
            "expiring_12m": int(in_12m.sum()),
            "groups": groups,
            "gaps": self._gaps(s, in_6m, in_12m),
            "players": [self._player(r) for _, r in s.iterrows()],
        }

    def _gaps(self, s: pd.DataFrame, in_6m: pd.Series, in_12m: pd.Series) -> list[dict[str, Any]]:
        gaps: list[dict[str, Any]] = []

        def add(severity: str, title: str, detail: str, query: dict[str, Any] | None) -> None:
            gaps.append({"severity": severity, "title": title, "detail": detail, "query": query})

        for g in GROUPS:
            gs = s[s["group"].eq(g)]
            n, target, plural = len(gs), GROUP_TARGET[g], GROUP_PLURAL[g]
            if n < target:
                add("high", f"Short of {plural}",
                    f"{n} listed; a squad normally carries at least {target}.", {"group": g})
            if n >= 2:
                vets = int(gs["age"].ge(VETERAN_AGE).sum())
                if vets >= 2 and vets / n >= 0.5:
                    add("medium", f"Ageing {plural}",
                        f"{vets} of {n} are {VETERAN_AGE} or older; plan a younger option.",
                        {"group": g, "max_age": 26})
                exp = int(in_6m[gs.index].sum())
                if exp >= 2 and exp / n >= 0.5:
                    add("high", f"{plural.capitalize()} out of contract soon",
                        f"{exp} of {n} contracts end within 6 months of the snapshot.", {"group": g})

        for pos, (g, need) in POSITION_TARGET.items():
            have = int(s["position"].eq(pos).sum())
            if have < need and s["group"].eq(g).any():
                add("medium", f"No cover at {pos}" if have == 0 else f"Thin at {pos}",
                    f"{have} specialist {pos.lower()}{'s' if need > 1 else ''} listed (want {need}).",
                    {"group": g, "position": pos})

        defenders = s[s["group"].eq("Defender")]
        if len(defenders) >= 3 and not defenders["foot"].isin(["left", "both"]).any():
            add("low", "No left-footed defender",
                "Every listed defender is right-footed or unknown; left-sided balance is missing.",
                {"group": "Defender", "foot": "left"})

        n, exp12 = len(s), int(in_12m.sum())
        if n and exp12 / n >= 0.5:
            add("low", "Most contracts end within a year",
                f"{exp12} of {n} contracts end by {_months_from_snapshot(12):%b %Y}. Common on one-year "
                "deals; start renewal talks early.", None)

        order = {"high": 0, "medium": 1, "low": 2}
        return sorted(gaps, key=lambda gap: order[gap["severity"]])

    # -------------------------------------------------------------- market
    def _available(self, availability: str, free_since_months: int) -> pd.Series:
        d = self.df
        free = d["status"].eq("free") & d["joined_ts"].ge(REFERENCE_DATE - pd.DateOffset(months=free_since_months))
        active = d["status"].eq("active")

        def expiring(months: int) -> pd.Series:
            return active & d["expires_ts"].ge(REFERENCE_DATE) & d["expires_ts"].le(_months_from_snapshot(months))

        if availability == "free":
            return free
        if availability == "expiring_6m":
            return expiring(6)
        if availability == "expiring_12m":
            return expiring(12)
        return free | expiring(12)

    def market(self, params: dict[str, Any]) -> dict[str, Any]:
        p = parse_market_params(params)
        d = self.df
        mask = self._available(p["availability"], p["free_since_months"])
        if p["group"]:
            mask &= d["group"].eq(p["group"])
        if p["position"]:
            mask &= d["position"].eq(p["position"])
        if p["foot"]:
            mask &= d["foot"].eq(p["foot"]) | (d["foot"].eq("both") if p["foot"] == "left" else False)
        if p["min_age"] is not None:
            mask &= d["age"].ge(p["min_age"])
        if p["max_age"] is not None:
            mask &= d["age"].le(p["max_age"])
        if p["min_height"] is not None:
            mask &= d["height"].ge(p["min_height"])
        if p["eu_only"]:
            mask &= d["is_eu"]
        if p["nationality"]:
            mask &= d["nationality"].fillna("").str.lower().eq(p["nationality"].lower()) | \
                    d["second_nationality"].fillna("").str.lower().eq(p["nationality"].lower())
        if p["exclude_club_id"] is not None:
            mask &= d["club_id"].ne(p["exclude_club_id"]).fillna(True)

        hits = d[mask]
        # Free agents first (no transfer fee), most recently released first;
        # then players under contract, soonest expiry first.
        free = hits[hits["status"].eq("free")].sort_values(["joined_ts", "age"], ascending=[False, True])
        contracted = hits[hits["status"].ne("free")].sort_values(["expires_ts", "age"])
        hits = pd.concat([free, contracted]).head(p["limit"])
        return {"snapshot_date": SNAPSHOT, "filters": p, "total": int(mask.sum()),
                "players": [self._player(r) for _, r in hits.iterrows()]}

    # -------------------------------------------------------- replacements
    def replacements(self, player_id: int, availability: str = "any", k: int = 10,
                     free_since_months: int = FREE_SINCE_DEFAULT_MONTHS) -> dict[str, Any]:
        if availability not in AVAILABILITY:
            raise QueryError(f"availability must be one of {list(AVAILABILITY)}")
        d = self.df
        found = d[d["player_id"].eq(player_id)]
        if found.empty:
            raise KeyError(player_id)
        target = found.iloc[0]
        pool = d[self._available(availability, free_since_months) & d["player_id"].ne(player_id)]
        if not pd.isna(target["club_id"]):  # never suggest the club's own players
            pool = pool[pool["club_id"].ne(target["club_id"]).fillna(True)]
        same = pool[pool["position"].eq(target["position"])]
        basis = "same position"
        if len(same) < k:
            same, basis = pool[pool["group"].eq(target["group"])], "same position group"

        t_height = target["height"] if not pd.isna(target["height"]) else self.height_mean
        heights = same["height"].fillna(self.height_mean)
        dist = (((same["age"] - target["age"]) / self.age_std) ** 2
                + ((heights - t_height) / self.height_std) ** 2
                + np.where(same["foot"].eq(target["foot"]) | pd.isna(target["foot"]), 0.0, 1.0))
        dist = np.sqrt(dist)
        best = same.assign(_d=dist).sort_values(["_d", "age"]).head(k)
        players = []
        for _, r in best.iterrows():
            player = self._player(r)
            player["match"] = round(100 * math.exp(-float(r["_d"])), 1)  # 100 = identical profile
            players.append(player)
        return {"snapshot_date": SNAPSHOT, "target": self._player(target), "basis": basis,
                "availability": availability, "players": players}


def _int(params: dict[str, Any], key: str, lo: int, hi: int, default: int | None = None) -> int | None:
    raw = params.get(key)
    if raw in (None, ""):
        return default
    try:
        value = int(float(raw))
    except (TypeError, ValueError):
        raise QueryError(f"'{key}' must be a number") from None
    if not lo <= value <= hi:
        raise QueryError(f"'{key}' must be between {lo} and {hi}")
    return value


def parse_market_params(params: dict[str, Any]) -> dict[str, Any]:
    availability = params.get("availability") or "any"
    if availability not in AVAILABILITY:
        raise QueryError(f"availability must be one of {list(AVAILABILITY)}")
    group = params.get("group") or None
    if group and group not in GROUPS:
        raise QueryError(f"group must be one of {GROUPS}")
    foot = params.get("foot") or None
    if foot and foot not in FOOT_OPTIONS:
        raise QueryError(f"foot must be one of {FOOT_OPTIONS}")
    p = {
        "availability": availability,
        "group": group,
        "position": params.get("position") or None,
        "foot": foot,
        "min_age": _int(params, "min_age", 15, 40),
        "max_age": _int(params, "max_age", 15, 40),
        "min_height": _int(params, "min_height", 150, 210),
        "eu_only": str(params.get("eu_only", "")).lower() in {"1", "true", "yes"},
        "nationality": (params.get("nationality") or "").strip() or None,
        "exclude_club_id": _int(params, "exclude_club_id", 0, 10**9),
        "free_since_months": _int(params, "free_since_months", 1, 240, FREE_SINCE_DEFAULT_MONTHS),
        "limit": _int(params, "limit", 1, 100, 25),
    }
    if p["min_age"] is not None and p["max_age"] is not None and p["min_age"] > p["max_age"]:
        raise QueryError("min_age cannot be greater than max_age")
    return p
