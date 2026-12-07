"""How a match went, minute by minute, in xG: one line, the home team's xG minus the away team's
(smoothed), above zero when the home team led and below it when the away team did. Shoot-out
left out.
"""

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from statsbombplot.cli import game_args, resolve_game
from statsbombplot.config import (
    AWAY_TEAM_COLOR,
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    HOME_TEAM_COLOR,
    OUTPUT_DIR,
)
from statsbombplot.data import fetch_match
from statsbombplot.events import PENALTY_SHOOTOUT_PERIOD
from statsbombplot.plotting import apply_style

SMOOTHING = 4  # minutes: the width of the bell curve each minute's xG is spread with
DPI = 300
# The size in inches of the pitch plots once cropped (3547 x 2375 pixels), so that the plots of a
# story line up side by side
SIZE_INCHES = (3547 / DPI, 2375 / DPI)
NOTE_X = 0.0444  # figure fractions: where the notes of the pitch plots start
NOTE_LINES_Y = (0.0447, 0.0230)  # and the height of their two lines
# The match in stages: a line marks where the first two end, each stage is named between its lines
STAGES = ["First Half", "Second Half", "Extra Time"]
PERIOD_CLOCK_START = {1: 0, 2: 45, 3: 90, 4: 105}  # the match clock when each period begins
PERIOD_LENGTHS = {1: 45, 2: 45, 3: 15, 4: 15}  # minutes, without stoppage time


def period_starts(events: pd.DataFrame) -> pd.Series:
    """Minutes of play before each period begins, each period lasting as long as it really did
    (so the stoppage time of one period does not overlap the start of the next).
    """
    seconds = events["timestamp"].dt.total_seconds()
    return (seconds.groupby(events["period_id"]).max().cumsum().shift(fill_value=0)) / 60


def elapsed_minutes(events: pd.DataFrame, starts: pd.Series) -> pd.Series:
    """Minutes of play since kick-off."""
    return events["timestamp"].dt.total_seconds() / 60 + events["period_id"].map(starts)


def main():
    apply_style()
    args = game_args("How a match went, minute by minute.", game_id=3795506)  # Italy - England
    match = fetch_match(resolve_game(args.game_id))
    events = match.events[match.events["period_id"] < PENALTY_SHOOTOUT_PERIOD].copy()
    starts = period_starts(events)
    events["elapsed"] = elapsed_minutes(events, starts)
    end = int(np.ceil(events["elapsed"].max()))
    minutes = np.arange(end + 1)

    fig, ax = plt.subplots(figsize=SIZE_INCHES, dpi=DPI)
    # the plot spans what the pitch spans in the pitch plots
    fig.subplots_adjust(left=0.0461, right=0.9539, top=0.95, bottom=0.11)
    fig.patch.set_facecolor(FIG_BACKGROUND_COLOR)
    ax.set_facecolor(FIG_BACKGROUND_COLOR)

    shot_rows = events[events["type_name"] == "Shot"]
    xg = pd.Series(
        [extra["shot"]["statsbomb_xg"] for extra in shot_rows["extra"]], index=shot_rows.index
    )
    per_minute = {
        team: xg[shot_rows["team_name"] == team]
        .groupby(shot_rows["elapsed"].astype(int))
        .sum()
        .reindex(minutes, fill_value=0)
        for team in (match.home_team_name, match.away_team_name)
    }
    # Above zero the home team created more xG around that minute, below zero the away team
    # (each minute's xG is spread over its neighbours, so that the line is a continuous one)
    kernel = np.exp(-0.5 * (np.arange(-3 * SMOOTHING, 3 * SMOOTHING + 1) / SMOOTHING) ** 2)
    delta = pd.Series(
        np.convolve(
            per_minute[match.home_team_name] - per_minute[match.away_team_name],
            kernel / kernel.sum(),
            mode="same",
        ),
        index=minutes,
    )
    limit = delta.abs().max()
    for side, color in ((delta >= 0, HOME_TEAM_COLOR), (delta <= 0, AWAY_TEAM_COLOR)):
        ax.fill_between(
            minutes, 0, delta, where=side, interpolate=True, color=color, alpha=0.35, lw=0
        )
    ax.plot(minutes, delta, color=GRAY_HEX, lw=1.4, zorder=4)
    # The lines where the first half and the second half end, and each stage named between them
    stops = [events.loc[events["period_id"] == period, "elapsed"].max() for period in (1, 2)]
    for stop in stops:
        ax.axvline(stop, color=GRAY_HEX, lw=0.8, ls=":", alpha=0.8)
    edges = [0, *stops, end]
    for left, right, stage in zip(edges, edges[1:], STAGES):
        ax.text((left + right) / 2, limit * 1.12, stage, color=GRAY_HEX, size=9, ha="center")

    # Goals
    goals = events[(events["type_name"] == "Shot")]
    goals = goals[[extra["shot"]["outcome"]["name"] == "Goal" for extra in goals["extra"]]]
    for _, goal in goals.iterrows():
        sign = 1 if goal["team_name"] == match.home_team_name else -1
        color = HOME_TEAM_COLOR if sign == 1 else AWAY_TEAM_COLOR
        ax.scatter(goal["elapsed"], 0, s=90, color=color, edgecolor="black", lw=1.4, zorder=6)
        ax.annotate(
            f"{goal['player_name'].split()[-1]} {goal['minute'] + 1}'",
            xy=(goal["elapsed"], 0),
            xytext=(0, 14 * sign),
            textcoords="offset points",
            ha="center",
            va="bottom" if sign == 1 else "top",
            weight="bold",
            size=8,
            path_effects=[pe.withStroke(linewidth=2, foreground=FIG_BACKGROUND_COLOR)],
        )

    ax.axhline(0, color=GRAY_HEX, lw=0.8)
    ax.set_ylim(delta.min() * 1.5, limit * 1.2)
    # Ticks at the match clock, every 15 minutes within each period (a period's start is the
    # previous period's end, so it is not labelled twice)
    ticks = {
        starts[period] + step * 15: PERIOD_CLOCK_START[period] + step * 15
        for period, length in PERIOD_LENGTHS.items()
        for step in range(0 if period == 1 else 1, length // 15 + 1)
    }
    ax.set_xticks(list(ticks), [f"{clock}'" for clock in ticks.values()])
    ax.set_xlim(0, end)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, labelsize=9, colors=GRAY_HEX)
    for side in ax.spines.values():
        side.set_visible(False)
    home, away = match.home_team_name, match.away_team_name
    # The notes sit where they do in the pitch plots (the same left margin and the same two
    # lines at the foot of the image), so that the plots of a story line up
    for y, note in zip(
        NOTE_LINES_Y,
        (
            f"Delta xG over time: {home}'s xG minus {away}'s, smoothed with a Gaussian kernel "
            f"(sigma = {SMOOTHING} min).",
            f"Blue: {home} ahead on xG. Red: {away} ahead on xG.",
        ),
    ):
        fig.text(NOTE_X, y, note, size=10, ha="left", va="center")
    path = OUTPUT_DIR / "momentum" / f"{match.game_id}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="png", dpi=DPI)  # not cropped: the size is the point


if __name__ == "__main__":
    main()
