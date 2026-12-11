"""
backend/tests/test_scouting.py
Squad Gap & Free-Agent Finder: rule unit tests on a synthetic squad, API contract
tests on the real index, and a reproducibility check of the committed index.
"""

from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.ml.features import REFERENCE_DATE  # noqa: E402
from backend.scouting.index import DATA, INDEX_PATH, build_index  # noqa: E402
from backend.scouting.service import QueryError, ScoutingIndex, parse_market_params  # noqa: E402
from backend.app import app  # noqa: E402

client = app.test_client()


def _profile(pid, position, age, club="Test FC", club_id=1, foot="right", expires="2028-06-30",
             joined="2024-07-01", height=182):
    dob = (REFERENCE_DATE - pd.Timedelta(days=int(age * 365.25))).strftime("%Y-%m-%d")
    group = position.split(" - ")[0]
    return {"player_id": pid, "player_slug": f"p-{pid}", "player_name": f"Player {pid} ({pid})",
            "date_of_birth": dob, "height": height, "citizenship": "Spain", "is_eu": True,
            "position": position, "main_position": group, "foot": foot,
            "current_club_id": club_id, "current_club_name": club, "joined": joined,
            "contract_expires": expires, "player_agent_name": None,
            "on_loan_from_club_id": None, "date_of_death": None}


@pytest.fixture()
def tiny(tmp_path):
    rows = [
        _profile(1, "Goalkeeper", 33, expires="2026-01-31"),           # only GK, ageing, expiring
        _profile(2, "Defender - Centre-Back", 32, expires="2026-02-28"),
        _profile(3, "Defender - Centre-Back", 34, expires="2026-03-01"),
        _profile(4, "Defender - Right-Back", 25),
        _profile(5, "Midfield - Central Midfield", 24),
        _profile(6, "Attack - Centre-Forward", 22),
        _profile(7, "Defender - Left-Back", 23, club="Without Club", club_id=515,
                 foot="left", joined="2025-07-01"),                     # recent free agent
        _profile(8, "Defender - Left-Back", 24, club="Without Club", club_id=515,
                 foot="left", joined="2019-07-01"),                     # long-term free agent
        _profile(9, "Defender - Left-Back", 26, club="Other FC", club_id=2,
                 foot="left", expires="2026-01-31"),                    # expiring elsewhere
        _profile(10, "Goalkeeper", 30, club="Retired", club_id=123),    # excluded
    ]
    path = tmp_path / "index.csv.gz"
    build_index(pd.DataFrame(rows)).to_csv(path, index=False)
    return ScoutingIndex(path)


def test_index_keeps_only_current_players(tiny):
    assert set(tiny.df["player_id"]) == set(range(1, 10))
    assert tiny.df.loc[tiny.df["player_id"].eq(1), "name"].item() == "Player 1"
    assert tiny.df.loc[tiny.df["player_id"].eq(7), "status"].item() == "free"


def test_gap_rules(tiny):
    squad = tiny.squad(1)
    titles = {g["title"] for g in squad["gaps"]}
    assert "Short of goalkeepers" in titles
    assert "Ageing defenders" in titles                 # 2 of 3 are 31+
    assert "Defenders out of contract soon" in titles   # 2 of 3 end within 6 months
    assert "No cover at Left-Back" in titles
    assert "No left-footed defender" in titles
    assert [g["severity"] for g in squad["gaps"]] == sorted(
        (g["severity"] for g in squad["gaps"]), key=["high", "medium", "low"].index)
    left_back = next(g for g in squad["gaps"] if g["title"] == "No cover at Left-Back")
    assert left_back["query"] == {"group": "Defender", "position": "Left-Back"}


def test_market_filters_and_order(tiny):
    found = tiny.market({"position": "Left-Back", "availability": "any"})
    ids = [p["id"] for p in found["players"]]
    assert ids == [7, 9]          # recent free agent first, stale free agent (2019) excluded
    assert found["players"][0]["contract_expires"] is None
    assert tiny.market({"position": "Left-Back", "free_since_months": 120})["total"] == 3
    assert tiny.market({"position": "Left-Back", "availability": "free"})["total"] == 1
    assert tiny.market({"position": "Left-Back", "exclude_club_id": 2})["total"] == 1


def test_replacements_rank_similar_available_players(tiny):
    result = tiny.replacements(4)  # right-back -> falls back to available defenders
    assert result["basis"] == "same position group"
    assert {p["id"] for p in result["players"]} == {7, 9}
    matches = [p["match"] for p in result["players"]]
    assert matches == sorted(matches, reverse=True) and all(0 <= m <= 100 for m in matches)


@pytest.mark.parametrize("params", [
    {"availability": "soon"}, {"group": "Striker"}, {"foot": "both-ish"},
    {"min_age": "abc"}, {"min_age": 30, "max_age": 20}, {"limit": 0},
])
def test_bad_market_params(params):
    with pytest.raises(QueryError):
        parse_market_params(params)


# ------------------------------------------------------------------ API
def test_api_meta_and_club_search():
    meta = client.get("/scouting/meta").get_json()
    assert meta["snapshot_date"] == "2025-09-15" and meta["free_agents"] > 1000
    clubs = client.get("/scouting/clubs?q=arsenal").get_json()["clubs"]
    assert len({c["id"] for c in clubs if c["name"] == "Arsenal FC"}) >= 2  # same name, different clubs
    assert client.get("/scouting/clubs?q=a").status_code == 400


def test_api_squad_market_replacements():
    squad = client.get("/scouting/clubs/11").get_json()
    assert squad["club"]["name"] == "Arsenal FC" and squad["listed_players"] >= 18
    assert {g["group"] for g in squad["groups"]} == {"Goalkeeper", "Defender", "Midfield", "Attack"}
    market = client.get("/scouting/market?group=Defender&foot=left&max_age=25&limit=5").get_json()
    assert 0 < len(market["players"]) <= 5
    assert all(p["group"] == "Defender" and p["age"] <= 25 for p in market["players"])
    assert all(p["profile_url"].startswith("https://www.transfermarkt.com/") for p in market["players"])
    pid = squad["players"][0]["id"]
    repl = client.get(f"/scouting/players/{pid}/replacements").get_json()
    assert repl["target"]["id"] == pid and repl["players"]


def test_api_errors():
    assert client.get("/scouting/clubs/999999999").status_code == 404
    assert client.get("/scouting/players/1/replacements").status_code == 404
    assert client.get("/scouting/market?availability=soon").status_code == 400


def test_committed_index_is_reproducible():
    rebuilt = build_index(pd.read_csv(DATA, low_memory=False))
    committed = pd.read_csv(INDEX_PATH, dtype={"club_id": "Int64"})
    assert len(rebuilt) == len(committed)
    assert rebuilt["player_id"].tolist() == committed["player_id"].tolist()
