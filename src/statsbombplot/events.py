"""Turn the raw events of one game into the tables the season plots aggregate.

All coordinates are StatsBomb's: 120 x 80, and every team attacks towards x = 120.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PENALTY_SHOOTOUT_PERIOD = 5


def shots(events: pd.DataFrame) -> pd.DataFrame:
    """Return one row per shot: game_id, team_name, player_name, x, y, xg, is_goal, shot_type,
    play_pattern, passes_before.

    Penalty shoot-outs are not included. `shot_type` is "Open Play", "Free Kick" or "Penalty".
    `passes_before` is the number of passes the team made in the possession before the shot.
    """
    is_shot = (events["type_name"] == "Shot") & (events["period_id"] != PENALTY_SHOOTOUT_PERIOD)
    rows = events[is_shot]
    details = [extra["shot"] for extra in rows["extra"]]

    # A team's events in a possession, in order (a shot can come just after the other team's
    # possession was recorded, so the team and not the possession's owner is what groups them)
    # Only passes and shots matter for the count, and they are a small part of the events
    play = events[events["type_name"].isin(["Pass", "Shot"])].sort_values("index")
    team_possession = [play["game_id"], play["possession"], play["team_name"]]
    is_pass = play["type_name"] == "Pass"
    passes_before = is_pass.groupby(team_possession).cumsum() - is_pass
    return pd.DataFrame(
        {
            "game_id": rows["game_id"].to_numpy(),
            "team_name": rows["team_name"].to_numpy(),
            "player_name": rows["player_name"].to_numpy(),
            "x": [location[0] for location in rows["location"]],
            "y": [location[1] for location in rows["location"]],
            "xg": [shot["statsbomb_xg"] for shot in details],
            "is_goal": [shot["outcome"]["name"] == "Goal" for shot in details],
            "shot_type": [shot["type"]["name"] for shot in details],
            "play_pattern": rows["play_pattern_name"].to_numpy(),
            "passes_before": passes_before.loc[rows.index].to_numpy(),
        }
    )


# A goalkeeper pass is long above this many yards: lower for high balls, which are always kicks
LONG_PASS_YARDS = {"High Pass": 25, "other": 45}


def goalkeeper_passes(events: pd.DataFrame) -> pd.DataFrame:
    """Return one row per goalkeeper pass: game_id, team_name, end_x, end_y, length, is_long,
    completed, pressed.

    A pass is completed when StatsBomb gives it no outcome (any outcome, such as Incomplete or
    Out, is a failure).
    """
    is_pass = (events["type_name"] == "Pass") & (events["position_name"] == "Goalkeeper")
    rows = events[is_pass]
    details = [extra["pass"] for extra in rows["extra"]]
    lengths = np.array([detail["length"] for detail in details])
    thresholds = [
        LONG_PASS_YARDS.get(detail["height"]["name"], LONG_PASS_YARDS["other"])
        for detail in details
    ]
    return pd.DataFrame(
        {
            "game_id": rows["game_id"].to_numpy(),
            "team_name": rows["team_name"].to_numpy(),
            "end_x": [detail["end_location"][0] for detail in details],
            "end_y": [detail["end_location"][1] for detail in details],
            "length": lengths,
            "is_long": lengths > np.array(thresholds),
            "completed": ["outcome" not in detail for detail in details],
            "pressed": rows["under_pressure"].fillna(False).astype(bool).to_numpy(),
        }
    )


FINAL_THIRD_X = 80  # StatsBomb yards: the last third of the pitch starts here


def goalkeeper_possessions(events: pd.DataFrame) -> pd.DataFrame:
    """Return one row per possession that began with a goalkeeper pass: game_id, team_name,
    reached_final_third (the team had the ball in the last third, or took a shot).
    """
    play = events[
        (events["period_id"] < 5) & (events["team_name"] == events["possession_team_name"])
    ]
    keys = [play["game_id"], play["possession"]]
    first_pass = (
        play[play["type_name"] == "Pass"]
        .sort_values("index")
        .groupby(["game_id", "possession"])
        .head(1)
    )
    started = first_pass[first_pass["position_name"] == "Goalkeeper"]
    reached = (
        ((play["location"].str[0] >= FINAL_THIRD_X) | (play["type_name"] == "Shot"))
        .groupby(keys)
        .any()
    )
    index = pd.MultiIndex.from_frame(started[["game_id", "possession"]])
    return pd.DataFrame(
        {
            "game_id": started["game_id"].to_numpy(),
            "team_name": started["team_name"].to_numpy(),
            "reached_final_third": reached.reindex(index).to_numpy(),
        }
    )
