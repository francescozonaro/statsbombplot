"""The numbers behind the season profiles, which decide what their images say."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

PLOTS = Path(__file__).parent.parent / "plots"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, PLOTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def goalkeeper_profile():
    return load_script("goalkeeper_profile")


@pytest.fixture(scope="module")
def shot_profile():
    return load_script("shot_profile")


def test_zone_of_splits_area_flanks_and_halves(goalkeeper_profile):
    points = [
        (10, 40),  # in the box
        (20, 40),  # outside the box, inside the arc
        (25, 40),  # outside the arc: centre, own half
        (30, 10),  # below the box's width
        (30, 70),  # above it
        (80, 40),
    ]
    x, y = (pd.Series(v, dtype=float) for v in zip(*points))
    assert list(goalkeeper_profile.zone_of(x, y)) == [
        "area",
        "area",
        "centre, own half",
        "bottom flank, own half",
        "top flank, own half",
        "centre, opposite half",
    ]


def test_build_up_shares_edges_fall_in_the_right_group(shot_profile):
    shots = pd.DataFrame({"passes_before": [0, 2, 3, 5, 6, 9, 10, 25]})
    shares = shot_profile.build_up_shares(shots)
    assert list(shares) == [25.0] * 4
    assert shares.sum() == 100


def test_top_teams_break_ties_on_goal_difference(shot_profile, monkeypatch):
    games = pd.DataFrame(  # A and B both beat C, with the same points: B won by more goals
        {
            "home_team_name": ["A", "B"],
            "away_team_name": ["C", "C"],
            "home_score": [1, 4],
            "away_score": [0, 0],
        }
    )
    monkeypatch.setattr(shot_profile, "get_games", lambda competition_id, season_id: games)
    assert shot_profile.top_teams(1, 1, places=2) == ["B", "A"]


@pytest.fixture(scope="module")
def passing_networks():
    return load_script("passing_networks")


def network_events(rows):
    """rows: (type_name, player, recipient, outcome, location) for team 1."""
    return pd.DataFrame(
        [
            {
                "team_id": 1,
                "type_name": kind,
                "player_name": player,
                "location": location,
                "extra": {
                    "pass": {
                        **({"recipient": {"name": recipient}} if recipient else {}),
                        **({"outcome": {"name": outcome}} if outcome else {}),
                    }
                }
                if kind == "Pass"
                else {},
            }
            for kind, player, recipient, outcome, location in rows
        ]
    )


def test_network_of_a_team_that_made_no_substitution_keeps_all_its_passes(passing_networks):
    rows = [("Pass", "A", "B", None, [10.0, 20.0])] * 4 + [
        ("Pass", "A", None, None, [10.0, 20.0]),  # no recipient: not counted
        ("Pass", "A", "B", "Incomplete", [10.0, 20.0]),  # lost: not counted
        ("Pass", "B", "A", None, [30.0, 40.0]),
    ]
    players, pairs = passing_networks.network_tables(network_events(rows), 1)
    assert players.loc["A", "num_passes"] == 4
    assert players.loc["B", "y"] == 40.0  # y is flipped: 80 - 40
    assert list(pairs.index) == [("A", "B")]
    assert pairs.iloc[0]["num_passes"] == 5


def test_network_stops_at_the_first_substitution(passing_networks):
    rows = [("Pass", "A", "B", None, [10.0, 20.0])] * 2 + [
        ("Substitution", "A", None, None, [0.0, 0.0]),
        ("Pass", "A", "B", None, [10.0, 20.0]),
    ]
    players, _ = passing_networks.network_tables(network_events(rows), 1)
    assert players.loc["A", "num_passes"] == 2


def test_pair_with_a_receiver_who_never_passed_is_left_out(passing_networks):
    rows = [("Pass", "A", "B", None, [10.0, 20.0])] * 4  # B only receives
    players, pairs = passing_networks.network_tables(network_events(rows), 1)
    assert list(players.index) == ["A"]
    assert pairs.empty
