"""Adapted from the StatsBomb loader of socceraction (MIT License,
Copyright (c) 2019 KU Leuven Machine Learning Research Group).

https://github.com/ML-KULeuven/socceraction - full notice in THIRD_PARTY_NOTICES.md
"""

import pandas as pd
from statsbombpy import sb


class Loader:
    def __init__(
        self,
        creds=None,
    ):
        self._creds = creds or sb.DEFAULT_CREDS

    def competitions(self):

        cols = [
            "season_id",
            "competition_id",
            "competition_name",
            "country_name",
            "competition_gender",
            "season_name",
        ]

        obj = list(sb.competitions(fmt="dict", creds=self._creds).values())

        if len(obj) == 0:
            return pd.DataFrame(columns=cols)

        return pd.DataFrame(obj)[cols]

    def games(self, competition_id: int, season_id: int):

        cols = [
            "game_id",
            "season_id",
            "season_name",
            "competition_id",
            "competition_name",
            "competition_stage",
            "game_day",
            "game_date",
            "home_team_id",
            "home_team_name",
            "away_team_id",
            "away_team_name",
            "home_score",
            "away_score",
            "venue",
            "referee",
        ]

        obj = list(sb.matches(competition_id, season_id, fmt="dict", creds=self._creds).values())

        if len(obj) == 0:
            return pd.DataFrame(columns=cols)

        gamesdf = pd.DataFrame(self._flatten(m) for m in obj)
        gamesdf["kick_off"] = gamesdf["kick_off"].fillna("12:00:00.000")
        gamesdf["match_date"] = pd.to_datetime(
            gamesdf[["match_date", "kick_off"]].agg(" ".join, axis=1)
        )
        gamesdf.rename(
            columns={
                "match_id": "game_id",
                "match_date": "game_date",
                "match_week": "game_day",
                "stadium_name": "venue",
                "referee_name": "referee",
                "competition_stage_name": "competition_stage",
            },
            inplace=True,
        )

        if "venue" not in gamesdf:
            gamesdf["venue"] = None
        if "referee" not in gamesdf:
            gamesdf["referee"] = None

        return gamesdf[cols]

    def _lineups(self, game_id: int):

        obj = list(sb.lineups(game_id, fmt="dict", creds=self._creds).values())

        if len(obj) != 2:
            raise ValueError("The retrieved data should contain two teams")

        return obj

    def teams(self, game_id: int):
        cols = ["team_id", "team_name"]
        obj = self._lineups(game_id)

        return pd.DataFrame(obj)[cols]

    def players(self, game_id: int):
        """The squad of both teams: ids, names and jersey numbers."""
        return pd.DataFrame(
            {
                "game_id": game_id,
                "team_id": lineup["team_id"],
                "player_id": p["player_id"],
                "player_name": p["player_name"],
                "nickname": p["player_nickname"],
                "jersey_number": p["jersey_number"],
            }
            for lineup in self._lineups(game_id)
            for p in lineup["lineup"]
        )

    def events(self, game_id: int):

        cols = [
            "game_id",
            "event_id",
            "period_id",
            "team_id",
            "player_id",
            "type_id",
            "type_name",
            "index",
            "timestamp",
            "minute",
            "second",
            "possession",
            "possession_team_id",
            "possession_team_name",
            "play_pattern_id",
            "play_pattern_name",
            "team_name",
            "duration",
            "extra",
            "related_events",
            "player_name",
            "position_id",
            "position_name",
            "location",
            "under_pressure",
            "counterpress",
        ]

        # Load the events
        obj = list(sb.events(game_id, fmt="dict", creds=self._creds).values())

        if len(obj) == 0:
            return pd.DataFrame(columns=cols)

        eventsdf = pd.DataFrame(self._flatten_id(e) for e in obj)
        eventsdf["match_id"] = game_id
        eventsdf["timestamp"] = pd.to_timedelta(eventsdf["timestamp"])
        eventsdf["related_events"] = eventsdf["related_events"].apply(
            lambda d: d if isinstance(d, list) else []
        )
        eventsdf["under_pressure"] = eventsdf["under_pressure"].fillna(False).astype(bool)
        eventsdf["counterpress"] = eventsdf["counterpress"].fillna(False).astype(bool)
        eventsdf.rename(
            columns={"id": "event_id", "period": "period_id", "match_id": "game_id"},
            inplace=True,
        )
        return eventsdf[cols]

    def _flatten_id(self, d):
        newd = {}
        extra = {}
        for k, v in d.items():
            if isinstance(v, dict):
                if "id" in v and "name" in v:
                    newd[k + "_id"] = v["id"]
                    newd[k + "_name"] = v["name"]
                else:
                    extra[k] = v
            else:
                newd[k] = v
        newd["extra"] = extra

        return newd

    def _flatten(self, d):
        newd = {}
        for k, v in d.items():
            if isinstance(v, dict):
                if "id" in v and "name" in v:
                    newd[k + "_id"] = v["id"]
                    newd[k + "_name"] = v["name"]
                    newd[k + "_extra"] = {key: w for (key, w) in v.items() if key in ("id", "name")}
                else:
                    newd = {**newd, **self._flatten(v)}
            else:
                newd[k] = v
        return newd
