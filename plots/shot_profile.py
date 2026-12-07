"""A team's season of shots, set against the league average.

Five cards on top are about goals; four plots below are about shots: how each move started, a map
of every shot, and where the shots were taken (outside the box, in the penalty area, in the
six-yard box) against the league, by number of shots and by xG. Penalties are left out: they would
hide where the chances come from.
"""

import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Rectangle, Wedge

from statsbombplot.cli import resolve_season, resolve_team, season_args
from statsbombplot.config import (
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    OUTPUT_DIR,
    PITCH_HEIGHT,
    PITCH_WIDTH,
    PLAIN_BLACK_HEX,
    PLAIN_WHITE_HEX,
    PURPLE_HEX,
)
from statsbombplot.data import (
    get_all_matches_from_season,
    get_team_matches_from_season,
    iter_season_matches,
)
from statsbombplot.events import shot_distance, shots
from statsbombplot.pitch import FullPitch
from statsbombplot.plotting import apply_style
from statsbombplot.profile import (
    PAD,
    VS_LEAGUE_CMAP,
    VS_LEAGUE_LIMIT,
    ProfileFigure,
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

# The three areas shots are grouped in, drawn from the outermost inwards: (left, bottom, top).
# The arc outside the box counts as part of the penalty area.
AREAS = {
    "outside": (VIEW_LEFT, VIEW_BOTTOM, VIEW_TOP),
    "penalty area": (PENALTY_BOX_LEFT, PENALTY_BOX_BOTTOM, PENALTY_BOX_TOP),
    "six-yard box": (SIX_YARD_LEFT, SIX_YARD_BOTTOM, SIX_YARD_TOP),
}
AREA_LABEL_POSITIONS = {"outside": (90, 40), "penalty area": (108, 54), "six-yard box": (116.7, 40)}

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
SET_PIECES = ("From Corner", "From Free Kick")  # throw-ins are left out

# ---------------------------------------------------------------------------------------------
# Look
# ---------------------------------------------------------------------------------------------
LEAGUE_BAR_HEX = "#cfcac0"
XG_TO_MARKER_AREA = 350

# The plots are as wide as four equal cards leave them, and as high as the cropped pitch needs
CARD_WIDTHS = ProfileFigure.equal_widths(4)
PLOT_HEIGHT = (CARD_WIDTHS[0] - 2 * PAD) * (VIEW_TOP - VIEW_BOTTOM) / (VIEW_RIGHT - VIEW_LEFT)


# ---------------------------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------------------------
def area_shares(shot_rows: pd.DataFrame, weight: str | None = None) -> dict:
    """Share (in %) of the shots, or of their `weight` column, taken from each area."""
    x, y = shot_rows["x"], PITCH_HEIGHT - shot_rows["y"]
    weights = pd.Series(1.0, index=shot_rows.index) if weight is None else shot_rows[weight]
    six_yard = (x >= SIX_YARD_LEFT) & y.between(SIX_YARD_BOTTOM, SIX_YARD_TOP)
    in_arc = (np.hypot(x - PENALTY_SPOT[0], y - PENALTY_SPOT[1]) <= ARC_RADIUS) & (
        x < PENALTY_BOX_LEFT
    )
    in_box = (x >= PENALTY_BOX_LEFT) & y.between(PENALTY_BOX_BOTTOM, PENALTY_BOX_TOP)
    penalty_area = (in_box & ~six_yard) | in_arc
    masks = {
        "outside": ~six_yard & ~penalty_area,
        "penalty area": penalty_area,
        "six-yard box": six_yard,
    }
    return {area: 100 * weights[mask].sum() / weights.sum() for area, mask in masks.items()}


def shot_sources(shot_rows: pd.DataFrame) -> pd.Series:
    """Share (in %) of the shots by how the move started, in the order of SHOT_SOURCES."""
    sources = shot_rows["play_pattern"].map(SHOT_SOURCES).fillna("Other")
    order = [*SHOT_SOURCES.values(), "Other"]
    return 100 * sources.value_counts(normalize=True).reindex(order, fill_value=0)


def summarize(shot_rows: pd.DataFrame, games: int) -> dict:
    """The stat cards: all about the goals (penalties are left out, as in the plots)."""
    goals = shot_rows[shot_rows["is_goal"]]
    return {
        "Goals per game": f"{len(goals) / games:.2f}",
        "Average goal distance": f"{shot_distance(goals['x'], goals['y']).mean():.1f} yd",
        "xG per goal": f"{goals['xg'].mean():.3f}",
        "Goals from counter-attacks": f"{(goals['play_pattern'] == 'From Counter').mean():.1%}",
        "Goals from set pieces": f"{goals['play_pattern'].isin(SET_PIECES).mean():.1%}",
    }


# ---------------------------------------------------------------------------------------------
# Plots, each drawn on the axes it is given
# ---------------------------------------------------------------------------------------------
def draw_shot_sources(ax, team_shots: pd.DataFrame, season_shots: pd.DataFrame) -> None:
    """Paired bars per source: the team's share of shots above, the league's below."""
    team_share, league_share = shot_sources(team_shots), shot_sources(season_shots)
    group_height = 1.3
    ax.set_xlim(0, max(team_share.max(), league_share.max()) * 1.25)
    ax.set_ylim(-0.4, group_height * len(team_share) - 0.3)
    ax.axis("off")
    for i, source in enumerate(team_share.index):
        center = group_height * (len(team_share) - 1 - i)
        ax.text(0, center + 0.72, source, fontsize=8, va="center", color=GRAY_HEX)
        for offset, value, color in (
            (0.38, team_share[source], PURPLE_HEX),
            (0.0, league_share[source], LEAGUE_BAR_HEX),
        ):
            ax.barh(center + offset, value, height=0.3, color=color)
            ax.text(value, center + offset, f"  {value:.0f}%", fontsize=8, va="center")


def draw_half_pitch(ax) -> None:
    """The attacking end of the pitch, cropped to the part that is shown."""
    FullPitch().draw(ax)
    ax.set_xlim(VIEW_LEFT, VIEW_RIGHT)
    ax.set_ylim(VIEW_BOTTOM, VIEW_TOP)
    ax.set_aspect("equal")
    ax.set_facecolor(FIG_BACKGROUND_COLOR)


def draw_shot_map(ax, team_shots: pd.DataFrame) -> None:
    """Every shot, sized by xG; goals are filled."""
    draw_half_pitch(ax)
    for is_goal in (False, True):
        group = team_shots[team_shots["is_goal"] == is_goal]
        ax.scatter(
            group["x"],
            PITCH_HEIGHT - group["y"],
            s=group["xg"] * XG_TO_MARKER_AREA + 10,
            facecolor=PURPLE_HEX if is_goal else "none",
            edgecolor=PLAIN_BLACK_HEX if is_goal else PURPLE_HEX,
            alpha=1 if is_goal else 0.45,
            linewidth=1.2 if is_goal else 0.8,
            zorder=6 if is_goal else 5,
        )


def draw_zone_difference(ax, team_shares: dict, league_shares: dict) -> None:
    """Each area coloured by how far the team's share is from the league's, labelled with it."""
    draw_half_pitch(ax)
    difference = {area: team_shares[area] - league_shares[area] for area in AREAS}
    norm = TwoSlopeNorm(vmin=-VS_LEAGUE_LIMIT, vcenter=0, vmax=VS_LEAGUE_LIMIT)
    for area, (left, bottom, top) in AREAS.items():
        color = VS_LEAGUE_CMAP(norm(difference[area]))
        ax.add_patch(
            Rectangle((left, bottom), PITCH_WIDTH - left, top - bottom, facecolor=color, zorder=2)
        )
        if area == "penalty area":  # the arc outside the box is filled like the box
            ax.add_patch(
                Wedge(
                    PENALTY_SPOT,
                    ARC_RADIUS,
                    ARC_EDGE_ANGLE,
                    360 - ARC_EDGE_ANGLE,
                    facecolor=color,
                    zorder=2,
                )
            )
        dark_fill = norm(difference[area]) > 0.8  # only the purple end is dark enough for white
        ax.text(
            *AREA_LABEL_POSITIONS[area],
            f"{difference[area]:+.1f}%",
            ha="center",
            va="center",
            fontsize=8.5,
            weight="bold",
            color=PLAIN_WHITE_HEX if dark_fill else PLAIN_BLACK_HEX,
            zorder=7,
        )
    # The goal, dark enough to stand out on the six-yard box whatever its colour
    ax.add_patch(
        Rectangle(
            (PITCH_WIDTH - 0.5, GOAL_BOTTOM),
            0.5,
            GOAL_TOP - GOAL_BOTTOM,
            facecolor=GRAY_HEX,
            zorder=8,
        )
    )


def load_season_shots(competition_id: int, season_id: int) -> pd.DataFrame:
    """Every non-penalty shot of the season."""
    season_shots = pd.concat(
        [shots(match.events) for match in iter_season_matches(competition_id, season_id)]
    )
    return season_shots[season_shots["shot_type"] != "Penalty"]


def main():
    apply_style()
    args = season_args(
        "Where a team's shots come from over a season, compared with the league.", team=True
    )
    competition_id, season_id = resolve_season(args.competition_id, args.season_id)
    team = resolve_team(args.team, competition_id, season_id)

    season_shots = load_season_shots(competition_id, season_id)
    team_shots = season_shots[season_shots["team_name"] == team]
    team_games = len(get_team_matches_from_season(competition_id, season_id, team))
    league_games = 2 * len(get_all_matches_from_season(competition_id, season_id))

    profile = ProfileFigure([(CARD_WIDTHS, PLOT_HEIGHT)])
    profile.add_header(
        team, summarize(team_shots, team_games), summarize(season_shots, league_games)
    )

    ax, key = profile.add_card(0, 0, "Shots by how the move started")
    draw_shot_sources(ax, team_shots, season_shots)
    profile.legend(
        [marker("s", PURPLE_HEX, "none", team), marker("s", LEAGUE_BAR_HEX, "none", "League")],
        key,
    )

    ax, key = profile.add_card(0, 1, "Where the shots were taken")
    draw_shot_map(ax, team_shots)
    profile.legend(
        [
            marker("o", "none", PURPLE_HEX, "Shot (size = xG)"),
            marker("o", PURPLE_HEX, PLAIN_BLACK_HEX, "Goal"),
        ],
        key,
    )

    ax, key = profile.add_card(0, 2, "Shots by area, % points vs league")
    draw_zone_difference(ax, area_shares(team_shots), area_shares(season_shots))
    profile.scale_key(key)

    ax, key = profile.add_card(0, 3, "Chance quality (xG), % points vs league")
    draw_zone_difference(ax, area_shares(team_shots, "xg"), area_shares(season_shots, "xg"))
    profile.scale_key(key)

    profile.save(
        OUTPUT_DIR / "shot_profile" / f"{competition_id}_{season_id}_{team.replace(' ', '_')}.png"
    )


if __name__ == "__main__":
    main()
