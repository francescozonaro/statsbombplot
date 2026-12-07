import pandas as pd
import pytest

from statsbombplot import events


def make_events(rows):
    """rows: (type_name, team_name, location, extra, period_id, play_pattern_name)."""
    return pd.DataFrame(
        [
            {
                "game_id": 1,
                "type_name": type_name,
                "team_name": team,
                "location": location,
                "extra": extra,
                "period_id": period,
                "play_pattern_name": "Regular Play",
            }
            for type_name, team, location, extra, period in rows
        ]
    )


def shot(team, location, xg, outcome="Saved", shot_type="Open Play", period=1):
    extra = {
        "shot": {"statsbomb_xg": xg, "outcome": {"name": outcome}, "type": {"name": shot_type}}
    }
    return ("Shot", team, location, extra, period)


def test_shots_reads_xg_goal_and_location():
    table = events.shots(make_events([shot("A", [100.0, 30.0], 0.2, outcome="Goal")]))
    row = table.iloc[0]
    assert (row["team_name"], row["x"], row["y"], row["xg"], row["is_goal"]) == (
        "A",
        100.0,
        30.0,
        0.2,
        True,
    )


def test_shots_skips_other_events_and_penalty_shootouts():
    rows = [
        shot("A", [100.0, 30.0], 0.2),
        shot("A", [108.0, 40.0], 0.76, shot_type="Penalty", period=5),
        ("Pass", "A", [50.0, 40.0], {"pass": {}}, 1),
    ]
    assert len(events.shots(make_events(rows))) == 1


def test_shot_distance_is_measured_to_the_middle_of_the_goal_line():
    distance = events.shot_distance(pd.Series([108.0, 120.0]), pd.Series([40.0, 30.0]))
    assert list(distance) == pytest.approx([12.0, 10.0])
