"""Every shot of a match on one pitch, sized by xG: the home team attacks to the right, the away
team to the left. Shoot-out penalties are left out.
"""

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
    PITCH_WIDTH,
)
from statsbombplot.data import fetch_match
from statsbombplot.events import shots
from statsbombplot.pitch import FullPitch
from statsbombplot.plotting import apply_style, save_figure

XG_TO_MARKER_AREA = 900


def main():
    apply_style()
    args = game_args("Every shot of a match, sized by xG.", game_id=3795506)  # Italy - England
    match = fetch_match(resolve_game(args.game_id))
    match_shots = shots(match.events)

    pitch = FullPitch()
    fig, ax = plt.subplots(1, 1, figsize=(15, 15 * PITCH_RATIO), dpi=300)
    fig.patch.set_facecolor(FIG_BACKGROUND_COLOR)
    ax.set_facecolor(FIG_BACKGROUND_COLOR)
    pitch.draw(ax)

    notes = []
    for team, color, attacks_right in (
        (match.home_team_name, HOME_TEAM_COLOR, True),
        (match.away_team_name, AWAY_TEAM_COLOR, False),
    ):
        team_shots = match_shots[match_shots["team_name"] == team]
        x = team_shots["x"] if attacks_right else PITCH_WIDTH - team_shots["x"]
        y = PITCH_HEIGHT - team_shots["y"] if attacks_right else team_shots["y"]
        goal = team_shots["is_goal"].to_numpy()
        ax.scatter(
            x[~goal],
            y[~goal],
            s=team_shots["xg"][~goal] * XG_TO_MARKER_AREA + 20,
            facecolor="none",
            edgecolor=color,
            linewidth=1.6,
            alpha=0.8,
            zorder=5,
        )
        ax.scatter(
            x[goal],
            y[goal],
            s=team_shots["xg"][goal] * XG_TO_MARKER_AREA + 20,
            facecolor=color,
            edgecolor="black",
            linewidth=1.6,
            zorder=6,
        )
        for _, shot in team_shots[team_shots["is_goal"]].iterrows():
            gx = shot["x"] if attacks_right else PITCH_WIDTH - shot["x"]
            gy = PITCH_HEIGHT - shot["y"] if attacks_right else shot["y"]
            ax.annotate(
                shot["player_name"].split()[-1],
                xy=(gx, gy),
                xytext=(0, 14),
                textcoords="offset points",
                ha="center",
                weight="bold",
                size=8,
                zorder=7,
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
            )
        notes.append(f"{team}: {len(team_shots)} shots, {team_shots['xg'].sum():.2f} xG.")

    legend = [
        mlines.Line2D([], [], marker="o", ls="", mfc="none", mec=HOME_TEAM_COLOR, mew=1.6,
                      markersize=8, label=match.home_team_name),
        mlines.Line2D([], [], marker="o", ls="", mfc="none", mec=AWAY_TEAM_COLOR, mew=1.6,
                      markersize=8, label=match.away_team_name),
        mlines.Line2D([], [], marker="o", ls="", mfc="#999999", mec="black", mew=1.6,
                      markersize=8, label="Goal"),
        mlines.Line2D([], [], marker="o", ls="", mfc="none", mec="#999999", mew=1.6,
                      markersize=14, label="Bigger = higher xG"),
    ]  # fmt: skip
    pitch.add_pitch_legend(ax, legend)
    pitch.add_pitch_notes(
        ax,
        [
            " ".join(notes) + " Marker area is proportional to xG.",
            f"{match.home_team_name} attack left to right, {match.away_team_name} right to left. "
            "Penalty shoot-out excluded.",
        ],
    )
    save_figure(fig, OUTPUT_DIR / "shot_map" / f"{match.game_id}.png")


if __name__ == "__main__":
    main()
