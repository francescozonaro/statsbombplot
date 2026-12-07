"""The penalty shoot-out: the two goals seen from behind the shooter, a dot where each penalty
went (filled if it was a goal, hollow if it was saved or hit the post).
"""

import matplotlib.lines as mlines
import matplotlib.pyplot as plt

from statsbombplot.cli import game_args, resolve_game
from statsbombplot.config import (
    AWAY_TEAM_COLOR,
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    HOME_TEAM_COLOR,
    OUTPUT_DIR,
    PITCH_HEIGHT,
)
from statsbombplot.data import fetch_match
from statsbombplot.events import PENALTY_SHOOTOUT_PERIOD
from statsbombplot.plotting import apply_style

DPI = 300
SIZE_INCHES = (3547 / DPI, 1770 / DPI)  # as wide as the other plots; alone on its row, so shorter
GOAL_WIDTH, GOAL_HEIGHT = 8, 2.67  # yards
GOAL_CENTRES = {"home": -5.5, "away": 5.5}  # where each goal is drawn, in yards


def main():
    apply_style()
    args = game_args("The penalty shoot-out, goal by goal.", game_id=3795506)  # Italy - England
    match = fetch_match(resolve_game(args.game_id))
    kicks = match.events[
        (match.events["period_id"] == PENALTY_SHOOTOUT_PERIOD)
        & (match.events["type_name"] == "Shot")
    ].sort_values("index")

    fig = plt.figure(figsize=SIZE_INCHES, dpi=DPI, facecolor=FIG_BACKGROUND_COLOR)
    ax = fig.add_axes((0.0461, 0.02, 0.9078, 0.86), facecolor=FIG_BACKGROUND_COLOR)
    ax.set_xlim(-10, 10)
    ax.set_aspect("equal", anchor="N")
    ax.axis("off")

    # One goal each: the frame (two posts, a crossbar, the ground) in the pitch's grey
    for centre in GOAL_CENTRES.values():
        half = GOAL_WIDTH / 2
        ax.plot(
            [centre - half, centre - half, centre + half, centre + half],
            [0, GOAL_HEIGHT, GOAL_HEIGHT, 0],
            color=GRAY_HEX, lw=4, solid_capstyle="projecting", zorder=2,
        )  # fmt: skip
        ax.plot([centre - 10, centre + 10], [0, 0], color=GRAY_HEX, lw=1.2, zorder=1)
    ax.set_ylim(-5.7, GOAL_HEIGHT + 0.65)

    teams = {
        "home": (match.home_team_name, HOME_TEAM_COLOR),
        "away": (match.away_team_name, AWAY_TEAM_COLOR),
    }
    scored = dict.fromkeys(teams, 0)
    taken = dict.fromkeys(teams, 0)
    takers = {side: [] for side in teams}
    for _, kick in kicks.iterrows():
        side = "home" if kick["team_name"] == match.home_team_name else "away"
        color = teams[side][1]
        shot = kick["extra"]["shot"]
        _, y, z = shot["end_location"]
        # Seen from behind the shooter, a higher y is further right
        x = GOAL_CENTRES[side] + (y - PITCH_HEIGHT / 2)
        goal = shot["outcome"]["name"] == "Goal"
        scored[side] += goal
        taken[side] += 1
        ax.scatter(
            x, z, s=520, facecolor=color if goal else "none", edgecolor=color if not goal else "black",
            linewidth=2.2 if not goal else 1.6, zorder=5,
        )  # fmt: skip
        ax.text(x, z, str(taken[side]), ha="center", va="center", weight="bold", size=9,
                color="white" if goal else "black", zorder=7)  # fmt: skip
        takers[side].append(
            (f"{taken[side]}  {kick['player_name'].split()[-1]}", shot["outcome"]["name"])
        )
    # The kickers of each team under its goal, in order, with what became of each penalty
    for side, rows in takers.items():
        half = GOAL_WIDTH / 2
        for i, (name, result) in enumerate(rows):
            y = -1.3 - i * 0.95
            ax.text(GOAL_CENTRES[side] - half, y, name, ha="left", va="center", size=13)
            ax.text(GOAL_CENTRES[side] + half, y, result, ha="right", va="center", size=13,
                    color=GRAY_HEX)  # fmt: skip

    handles = [
        mlines.Line2D([], [], marker="o", ls="", ms=9, mfc="none", mec=teams[side][1], mew=2,
                      label=teams[side][0])
        for side in teams
    ] + [  # fmt: skip
        mlines.Line2D([], [], marker="o", ls="", ms=9, mfc=GRAY_HEX, mec="black", label="Goal"),
        mlines.Line2D([], [], marker="o", ls="", ms=9, mfc="none", mec=GRAY_HEX, mew=2,
                      label="Saved or off target"),
    ]  # fmt: skip
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, fontsize=10,
               bbox_to_anchor=(0.5, 0.995))  # fmt: skip

    path = OUTPUT_DIR / "shootout" / f"{match.game_id}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="png", dpi=DPI)


if __name__ == "__main__":
    main()
