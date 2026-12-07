import pandas as pd
import pytest

from statsbombplot import events


def make_events(rows):
    """rows: (type_name, team_name, location, extra, period_id, play_pattern_name)."""
    return pd.DataFrame(
        [
            {
                "game_id": 1,
                "index": position,
                "possession": 1,
                "possession_team_name": team,
                "type_name": type_name,
                "team_name": team,
                "player_name": "Player",
                "location": location,
                "extra": extra,
                "period_id": period,
                "play_pattern_name": "Regular Play",
            }
            for position, (type_name, team, location, extra, period) in enumerate(rows)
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


def test_shots_count_the_passes_of_the_team_before_them():
    pass_row = ("Pass", "A", [30.0, 40.0], {"pass": {}}, 1)
    other = ("Pass", "B", [60.0, 40.0], {"pass": {}}, 1)
    rows = [pass_row, other, pass_row, shot("A", [100.0, 30.0], 0.2)]
    assert events.shots(make_events(rows)).iloc[0]["passes_before"] == 2


def test_cumulative_goals_and_xg_stay_flat_in_games_without_a_shot():
    player_shots = pd.DataFrame(
        {"game_id": [1, 1, 3], "is_goal": [True, False, True], "xg": [0.5, 0.25, 0.25]}
    )
    table = events.cumulative_goals_and_xg(player_shots, [1, 2, 3])
    assert list(table["goals"]) == [1, 1, 2]
    assert list(table["xg"]) == [0.75, 0.75, 1.0]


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


def gk_pass(team, length, height="Ground Pass", outcome=None, end=(60.0, 40.0)):
    detail = {"length": length, "height": {"name": height}, "end_location": list(end)}
    if outcome:
        detail["outcome"] = {"name": outcome}
    return ("Pass", team, [5.0, 40.0], {"pass": detail}, 1)


def test_goalkeeper_passes_read_length_completion_and_end_location():
    rows = [
        gk_pass("A", 50.0),  # long on the ground
        gk_pass("A", 30.0, height="High Pass"),  # long as a high ball
        gk_pass("A", 30.0, outcome="Incomplete", end=(80.0, 10.0)),  # short, lost
    ]
    frame = make_events(rows)
    frame["position_name"] = "Goalkeeper"
    frame["under_pressure"] = [False, True, None]
    table = events.goalkeeper_passes(frame)
    assert list(table["pressed"]) == [False, True, False]
    assert list(table["is_long"]) == [True, True, False]
    assert list(table["completed"]) == [True, True, False]
    assert list(table.iloc[2][["end_x", "end_y"]]) == [80.0, 10.0]


def test_goalkeeper_passes_skip_outfield_players():
    frame = make_events([gk_pass("A", 20.0), gk_pass("A", 20.0)])
    frame["position_name"] = ["Goalkeeper", "Center Back"]
    frame["under_pressure"] = False
    assert len(events.goalkeeper_passes(frame)) == 1


def test_goalkeeper_possessions_count_the_ones_that_reach_the_last_third():
    def event(possession, kind, position, x, index):
        return {
            "game_id": 1, "period_id": 1, "possession": possession, "index": index,
            "possession_team_name": "A", "team_name": "A", "type_name": kind,
            "position_name": position, "location": [x, 40.0],
        }  # fmt: skip

    frame = pd.DataFrame(
        [
            event(1, "Pass", "Goalkeeper", 5, 1),  # starts with the goalkeeper
            event(1, "Pass", "Center Back", 30, 2),
            event(1, "Pass", "Left Wing", 85, 3),  # and gets to the last third
            event(2, "Pass", "Goalkeeper", 5, 4),
            event(2, "Pass", "Center Back", 30, 5),  # and stays deep
            event(3, "Pass", "Center Back", 30, 6),  # not started by the goalkeeper
            event(3, "Pass", "Goalkeeper", 5, 7),
        ]
    )
    table = events.goalkeeper_possessions(frame)
    assert list(table["reached_final_third"]) == [True, False]
