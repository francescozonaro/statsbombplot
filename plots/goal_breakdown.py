"""How each goal of a match was built: the team's passes (solid arrows) and carries (dotted
lines) of the possession, numbered in order, up to the shot. Shoot-out penalties are left out.
"""

import matplotlib.colors as mcolors
import matplotlib.lines as mlines
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt

from statsbombplot.cli import game_args, resolve_game
from statsbombplot.config import (
    AWAY_TEAM_COLOR,
    FIG_BACKGROUND_COLOR,
    HOME_TEAM_COLOR,
    OUTPUT_DIR,
    PITCH_HEIGHT,
    PITCH_RATIO,
)
from statsbombplot.data import fetch_match
from statsbombplot.events import PENALTY_SHOOTOUT_PERIOD
from statsbombplot.pitch import FullPitch
from statsbombplot.plotting import apply_style, save_figure

ACTIONS = ["Pass", "Carry", "Shot"]
MAX_ACTIONS = 12  # a long possession is cut to its last actions
NODE_SIZE = 520
NODE_TINT = 0.28  # how much of the team's colour is in the fill of a player's circle


def blend(color: str, background: str, share: float) -> tuple:
    """`color` mixed with `background`, `share` of it being the color (an opaque light tint)."""
    return tuple(
        share * c + (1 - share) * b
        for c, b in zip(mcolors.to_rgb(color), mcolors.to_rgb(background))
    )


def end_of(event) -> list[float]:
    """Where a pass, carry or shot ended (StatsBomb gives the shot's end with a height too)."""
    return event["extra"][event["type_name"].lower()]["end_location"][:2]


def build_up(events, shot):
    """The team's passes, carries and the shot of the possession, in order, up to the shot."""
    mine = events[
        (events["game_id"] == shot["game_id"])
        & (events["possession"] == shot["possession"])
        & (events["team_id"] == shot["team_id"])
        & events["type_name"].isin(ACTIONS)
        & (events["index"] <= shot["index"])
    ].sort_values("index")
    return mine.tail(MAX_ACTIONS)


def draw_goal(ax, actions, color: str) -> None:
    """Passes are arrows, carries dotted lines, and each pass or shot starts at a numbered node."""
    number = 0
    rows = list(actions.iterrows())
    fill = blend(color, FIG_BACKGROUND_COLOR, NODE_TINT)
    for i, (_, action) in enumerate(rows):
        x, y = action["location"]
        x_end, y_end = end_of(action)
        kind = action["type_name"]
        # A pass that is followed by a pass or the shot, with no carry between, goes on to that
        # next player's circle: StatsBomb places the shot a few yards from where the pass landed
        following = rows[i + 1][1] if i + 1 < len(rows) else None
        joins_next = kind == "Pass" and following is not None and following["type_name"] != "Carry"
        if joins_next:
            x_end, y_end = following["location"]
        y, y_end = PITCH_HEIGHT - y, PITCH_HEIGHT - y_end
        if kind == "Carry":
            ax.plot([x, x_end], [y, y_end], ls=":", lw=2, color=color, zorder=4)
            continue
        ax.annotate(
            "",
            xy=(x_end, y_end),
            xytext=(x, y),
            arrowprops={
                "arrowstyle": "-|>",
                "color": color,
                "lw": 3.2 if kind == "Shot" else 1.8,
                "shrinkA": 9,
                "shrinkB": 9 if joins_next else 0,
            },
            zorder=4,
        )
        ax.scatter(x, y, s=NODE_SIZE, facecolor=fill, edgecolor=color,
                   linewidth=2, zorder=5)  # fmt: skip
        ax.annotate(str(number), xy=(x, y), ha="center", va="center", weight="bold", size=8,
                    zorder=6)  # fmt: skip
        ax.annotate(
            action["player_name"].split()[-1],
            xy=(x, y),
            xytext=(0, 17 if y > PITCH_HEIGHT / 2 else -17),  # away from the middle of the pitch
            textcoords="offset points",
            ha="center",
            va="bottom" if y > PITCH_HEIGHT / 2 else "top",
            weight="bold",
            size=8,
            zorder=7,
            path_effects=[pe.withStroke(linewidth=2, foreground="white")],
        )
        number += 1


def main():
    apply_style()
    args = game_args("How each goal of a match was built.", game_id=3795506)  # Italy - England
    match = fetch_match(resolve_game(args.game_id))
    events = match.events[match.events["period_id"] < PENALTY_SHOOTOUT_PERIOD]
    goals = events[events["type_name"] == "Shot"]
    goals = goals[[extra["shot"]["outcome"]["name"] == "Goal" for extra in goals["extra"]]]

    for _, goal in goals.iterrows():
        color = HOME_TEAM_COLOR if goal["team_name"] == match.home_team_name else AWAY_TEAM_COLOR
        pitch = FullPitch()
        fig, ax = plt.subplots(1, 1, figsize=(15, 15 * PITCH_RATIO), dpi=300)
        fig.patch.set_facecolor(FIG_BACKGROUND_COLOR)
        ax.set_facecolor(FIG_BACKGROUND_COLOR)
        pitch.draw(ax)
        draw_goal(ax, build_up(events, goal), color)

        pitch.add_pitch_legend(
            ax,
            [
                mlines.Line2D([], [], color=color, lw=1.8, label="Pass"),
                mlines.Line2D([], [], color=color, lw=2, ls=":", label="Carry"),
                mlines.Line2D([], [], color=color, lw=3.2, label="Shot"),
            ],
        )
        xg = goal["extra"]["shot"]["statsbomb_xg"]
        pitch.add_pitch_notes(
            ax,
            [
                f"Goal by {goal['player_name']} ({goal['team_name']}), {goal['minute']}:{goal['second']:02d}, "
                f"{xg:.2f} xG. The possession that led to it, action by action.",
                "Each numbered circle is where a player passes or shoots, in order. A dotted line is that "
                "player carrying the ball.",
            ],
        )
        surname = goal["player_name"].split()[-1]
        save_figure(fig, OUTPUT_DIR / "goal_breakdown" / f"{match.game_id}_{surname}.png")


if __name__ == "__main__":
    main()
