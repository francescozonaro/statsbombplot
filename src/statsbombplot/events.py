"""Turn the raw events of one game into the tables the season plots aggregate.

All coordinates are StatsBomb's: 120 x 80, and every team attacks towards x = 120.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import PITCH_HEIGHT, PITCH_WIDTH

PENALTY_SHOOTOUT_PERIOD = 5


def shots(events: pd.DataFrame) -> pd.DataFrame:
    """Return one row per shot: game_id, team_name, x, y, xg, is_goal, shot_type, play_pattern.

    Penalty shoot-outs are not included. `shot_type` is "Open Play", "Free Kick" or "Penalty".
    """
    is_shot = (events["type_name"] == "Shot") & (events["period_id"] != PENALTY_SHOOTOUT_PERIOD)
    rows = events[is_shot]
    details = [extra["shot"] for extra in rows["extra"]]
    return pd.DataFrame(
        {
            "game_id": rows["game_id"].to_numpy(),
            "team_name": rows["team_name"].to_numpy(),
            "x": [location[0] for location in rows["location"]],
            "y": [location[1] for location in rows["location"]],
            "xg": [shot["statsbomb_xg"] for shot in details],
            "is_goal": [shot["outcome"]["name"] == "Goal" for shot in details],
            "shot_type": [shot["type"]["name"] for shot in details],
            "play_pattern": rows["play_pattern_name"].to_numpy(),
        }
    )


def shot_distance(x: pd.Series, y: pd.Series) -> pd.Series:
    """Distance from each shot to the centre of the goal line."""
    return np.hypot(PITCH_WIDTH - x, PITCH_HEIGHT / 2 - y)
