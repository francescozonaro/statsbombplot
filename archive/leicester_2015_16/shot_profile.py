"""A team's season of shots, set against the top five of the league, for a team that attacked directly.

Four plots about shots, each on its own: a map of every shot, how the shots began and how many
passes came before them, the last two against the top five of the league. What a direct team does
differently is in red (counter-attacks, shots after at most two passes). Penalties are left
out: they would hide where the chances come from.
"""

import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from statsbombplot.cli import resolve_season, resolve_team, season_args
from statsbombplot.config import (
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    OUTPUT_DIR,
    PITCH_HEIGHT,
    PITCH_WIDTH,
    PLAIN_BLACK_HEX,
    PURPLE_HEX,
)
from statsbombplot.data import get_games, iter_season_matches
from statsbombplot.events import shots
from statsbombplot.pitch import FullPitch
from statsbombplot.plotting import apply_style
from statsbombplot.profile import (
    PAD,
    SCATTER_ROOM,
    ProfileFigure,
    draw_badge_scatter,
    marker,
)

# ---------------------------------------------------------------------------------------------
# The part of the pitch that is shown, in StatsBomb yards (x towards the goal, y across)
# ---------------------------------------------------------------------------------------------
VIEW_LEFT, VIEW_RIGHT = 80, PITCH_WIDTH + 0.15  # the right edge shows the whole goal line
VIEW_BOTTOM, VIEW_TOP = 10, 70
PENALTY_BOX_LEFT, PENALTY_BOX_BOTTOM, PENALTY_BOX_TOP = 102, 18, 62
SIX_YARD_LEFT, SIX_YARD_BOTTOM, SIX_YARD_TOP = 114, 30, 50
PENALTY_SPOT = (108, 40)
ARC_RADIUS = 10
# Where the arc meets the edge of the box, as the angle from the penalty spot
ARC_EDGE_ANGLE = np.degrees(np.arccos((PENALTY_BOX_LEFT - PENALTY_SPOT[0]) / ARC_RADIUS))
GOAL_BOTTOM, GOAL_TOP = 36, 44

# ---------------------------------------------------------------------------------------------
# What is counted
# ---------------------------------------------------------------------------------------------
# How a move started, from StatsBomb's play pattern; anything else is "Other"
SHOT_SOURCES = {
    "Regular Play": "Open play",
    "From Counter": "Counter-attack",
    "From Corner": "Corner",
    "From Free Kick": "Free kick",
    "From Throw In": "Throw-in",
}
COUNTER = "From Counter"
# Passes before a shot, in groups: (label, first, last). The first group is the direct shots.
BUILD_UPS = [
    ("0-2 passes", 0, 2),
    ("3-5 passes", 3, 5),
    ("6-9 passes", 6, 9),
    ("10+ passes", 10, 10_000),
]
DIRECT_MAX_PASSES = BUILD_UPS[0][2]

# ---------------------------------------------------------------------------------------------
# Look
# ---------------------------------------------------------------------------------------------
LEAGUE_BAR_HEX = "#cfcac0"
TOP_FIVE_BAR_HEX = "#a39d92"
COUNTER_HEX = "#c8452d"  # the counter-attacks stand out from everything else
XG_TO_MARKER_AREA = 350

# The plots are as wide as four equal cards leave them, and as high as the cropped pitch needs
CARD_WIDTHS = ProfileFigure.equal_widths(4)
PLOT_HEIGHT = (CARD_WIDTHS[0] - 2 * PAD) * (VIEW_TOP - VIEW_BOTTOM) / (VIEW_RIGHT - VIEW_LEFT)


# ---------------------------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------------------------
def build_up_shares(shot_rows: pd.DataFrame) -> pd.Series:
    """Share (in %) of the shots by the number of passes before them, in the order of BUILD_UPS."""
    passes = shot_rows["passes_before"]
    counts = [passes.between(first, last).sum() for _, first, last in BUILD_UPS]
    return pd.Series(100 * np.array(counts) / len(shot_rows), index=[b[0] for b in BUILD_UPS])


def directness_table(season_shots: pd.DataFrame) -> pd.DataFrame:
    """One row per team: the share of its shots that came after at most DIRECT_MAX_PASSES passes
    and the average xG of a shot.
    """
    grouped = season_shots.groupby("team_name")
    return pd.DataFrame(
        {
            "direct_share": grouped["passes_before"].apply(
                lambda passes: (passes <= DIRECT_MAX_PASSES).mean()
            ),
            "xg_per_shot": grouped["xg"].mean(),
        }
    )


def shot_sources(shot_rows: pd.DataFrame) -> pd.Series:
    """Share (in %) of the shots by how the move started, in the order of SHOT_SOURCES."""
    sources = shot_rows["play_pattern"].map(SHOT_SOURCES).fillna("Other")
    order = [*SHOT_SOURCES.values(), "Other"]
    return 100 * sources.value_counts(normalize=True).reindex(order, fill_value=0)


# ---------------------------------------------------------------------------------------------
# Plots, each drawn on the axes it is given
# ---------------------------------------------------------------------------------------------
def draw_paired_bars(
    ax,
    team_share: pd.Series,
    other_share: pd.Series,
    other_color: str = LEAGUE_BAR_HEX,
    red: str | None = None,
):
    """Paired bars per group: the team's share above, the comparison's below. `red` names the group
    whose team bar is red.
    """
    group_height = 1.3
    ax.set_xlim(0, max(team_share.max(), other_share.max()) * 1.25)
    ax.set_ylim(-0.4, group_height * len(team_share) - 0.3)
    ax.axis("off")
    for i, group in enumerate(team_share.index):
        center = group_height * (len(team_share) - 1 - i)
        ax.text(0, center + 0.72, group, fontsize=8, va="center", color=GRAY_HEX)
        for offset, value, color in (
            (0.38, team_share[group], COUNTER_HEX if group == red else PURPLE_HEX),
            (0.0, other_share[group], other_color),
        ):
            ax.barh(center + offset, value, height=0.3, color=color)
            ax.text(value, center + offset, f"  {value:.2f}%", fontsize=8, va="center")


def draw_half_pitch(
    ax, left: float = VIEW_LEFT, bottom: float = VIEW_BOTTOM, top: float = VIEW_TOP
):
    """The attacking end of the pitch, cropped to the part that is shown."""
    FullPitch().draw(ax)
    ax.set_xlim(left, VIEW_RIGHT)
    ax.set_ylim(bottom, top)
    ax.set_aspect("equal")
    ax.set_facecolor(FIG_BACKGROUND_COLOR)


def draw_shot_map(ax, team_shots: pd.DataFrame) -> None:
    """Every shot, sized by xG; goals are filled and counter-attacks are red."""
    draw_half_pitch(ax)
    is_counter = team_shots["play_pattern"] == COUNTER
    for counter in (False, True):
        for is_goal in (False, True):
            group = team_shots[(is_counter == counter) & (team_shots["is_goal"] == is_goal)]
            color = COUNTER_HEX if counter else PURPLE_HEX
            ax.scatter(
                group["x"],
                PITCH_HEIGHT - group["y"],
                s=group["xg"] * XG_TO_MARKER_AREA + 10,
                facecolor=color if is_goal else "none",
                edgecolor=PLAIN_BLACK_HEX if is_goal else color,
                alpha=1 if is_goal else 0.45,
                linewidth=1.2 if is_goal else 0.8,
                zorder=6 if is_goal else 5,
            )


def top_teams(competition_id: int, season_id: int, places: int = 5) -> list[str]:
    """The teams that finished in the first `places` of the league, best first."""
    games = get_games(competition_id, season_id)
    points = pd.concat(
        [
            pd.Series(
                np.select(
                    [
                        games[f"{me}_score"] > games[f"{you}_score"],
                        games[f"{me}_score"] == games[f"{you}_score"],
                    ],
                    [3, 1],
                    0,
                ),
                index=games[f"{me}_team_name"],
            )
            for me, you in (("home", "away"), ("away", "home"))
        ]
    )
    return points.groupby(level=0).sum().sort_values(ascending=False).index[:places].tolist()


def load_season_shots(competition_id: int, season_id: int) -> pd.DataFrame:
    """Every non-penalty shot of the season."""
    season_shots = pd.concat(
        [shots(match.events) for match in iter_season_matches(competition_id, season_id)]
    )
    return season_shots[season_shots["shot_type"] != "Penalty"]


def main():
    apply_style()
    args = season_args(
        "Where a team's shots come from over a season, compared with the league.",
        team="Leicester City",
        competition_id=2,  # Premier League
        season_id=27,  # 2015/16
    )
    competition_id, season_id = resolve_season(args.competition_id, args.season_id)
    team = resolve_team(args.team, competition_id, season_id)

    season_shots = load_season_shots(competition_id, season_id)
    team_shots = season_shots[season_shots["team_name"] == team]
    top_five = top_teams(competition_id, season_id)
    top_five_shots = season_shots[season_shots["team_name"].isin(top_five)]
    top_five_key = marker("s", TOP_FIVE_BAR_HEX, "none", "Top 5")

    profile = ProfileFigure([(CARD_WIDTHS, PLOT_HEIGHT)], header_height=0.8)
    profile.add_header(team)

    ax, key = profile.add_card(0, 0, "Where the shots were taken")
    draw_shot_map(ax, team_shots)
    profile.legend(
        [
            marker("o", "none", PURPLE_HEX, "Shot (size = xG)"),
            marker("o", PURPLE_HEX, PLAIN_BLACK_HEX, "Goal"),
            marker("o", "none", COUNTER_HEX, "Counter-attack"),
        ],
        key,
    )

    ax, key = profile.add_card(0, 1, "How shots began, vs top 5")
    draw_paired_bars(
        ax,
        shot_sources(team_shots),
        shot_sources(top_five_shots),
        TOP_FIVE_BAR_HEX,
        red="Counter-attack",
    )
    profile.legend([marker("s", PURPLE_HEX, "none", team), top_five_key], key)

    ax, key = profile.add_card(0, 3, "Passes before shots, vs top 5")
    draw_paired_bars(
        ax,
        build_up_shares(team_shots),
        build_up_shares(top_five_shots),
        TOP_FIVE_BAR_HEX,
        red=BUILD_UPS[0][0],
    )
    profile.legend([marker("s", PURPLE_HEX, "none", team), top_five_key], key)

    ax, key = profile.add_card(0, 2, "Going direct and chance quality", SCATTER_ROOM)
    draw_badge_scatter(
        ax,
        directness_table(season_shots),
        team,
        ("direct_share", f"Shots after 0-{DIRECT_MAX_PASSES} passes"),
        ("xg_per_shot", "xG per shot"),
        (
            "Builds up,\nbetter chances",
            "Goes direct,\nbetter chances",
            "Builds up,\nworse chances",
            "Goes direct,\nworse chances",
        ),
        y_format="{:.2f}",
    )
    profile.legend([Line2D([], [], ls="--", lw=0.8, color=GRAY_HEX, label="League median")], key)

    profile.save(
        OUTPUT_DIR / "shot_profile" / f"{competition_id}_{season_id}_{team.replace(' ', '_')}.png"
    )


if __name__ == "__main__":
    main()
