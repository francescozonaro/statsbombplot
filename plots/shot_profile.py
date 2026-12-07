"""A team's season of shots, set against the league average.

Five cards on top are about goals; four plots below are about shots: how each move started, a map
of every shot, and where the shots were taken (outside the box, in the penalty area, in the
six-yard box) against the league, by number of shots and by xG. Penalties are left out: they would
hide where the chances come from.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle, Wedge

from statsbombplot.cli import resolve_season, resolve_team, season_args
from statsbombplot.config import (
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    OUTPUT_DIR,
    PERSONAL_WATERMARK,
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
from statsbombplot.plotting import apply_style, draw_team_logo, save_figure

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
CARD_BORDER_HEX = "#e3dfd6"
LEAGUE_BAR_HEX = "#cfcac0"
BELOW_LEAGUE_HEX = "#e9c796"  # warm sand: the counterpart of the purple on the diverging scale
VS_LEAGUE_CMAP = LinearSegmentedColormap.from_list(
    "vs_league", [BELOW_LEAGUE_HEX, PLAIN_WHITE_HEX, PURPLE_HEX]
)
# Percentage points from the league at which the colour is at its fullest, the same for every
# team so that profiles can be compared
VS_LEAGUE_LIMIT = 10
XG_TO_MARKER_AREA = 350
CAPTION_SIZE = 8

# Layout, in inches: a row of stat cards above four plot cards, then a footer
FIG_W = 16
MARGIN, GAP, PAD = 0.48, 0.24, 0.18
HEADER = 0.62  # a plot card's caption and key
CARD_W = (FIG_W - 2 * MARGIN - 3 * GAP) / 4
PLOT_W = CARD_W - 2 * PAD
PLOT_H = PLOT_W * (VIEW_TOP - VIEW_BOTTOM) / (VIEW_RIGHT - VIEW_LEFT)
CARD_H = PAD + HEADER + PLOT_H + PAD
FOOTER, STATS_H, STATS_GAP, TOP = 0.45, 1.0, 0.25, 0.15
FIG_H = FOOTER + CARD_H + STATS_GAP + STATS_H + TOP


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


def draw_stats(ax, team_stats: dict, league_stats: dict) -> None:
    """One card per metric: the team's value, with the league average underneath."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    gap = 0.02
    width = (1 - gap * (len(team_stats) - 1)) / len(team_stats)
    for i, label in enumerate(team_stats):
        left = i * (width + gap)
        ax.add_patch(
            FancyBboxPatch(
                (left, 0),
                width,
                1,
                boxstyle="round,pad=0,rounding_size=0.03",
                facecolor=PLAIN_WHITE_HEX,
                edgecolor=CARD_BORDER_HEX,
                linewidth=1,
            )
        )
        center = left + width / 2
        ax.text(center, 0.8, label, ha="center", va="center", fontsize=CAPTION_SIZE, color=GRAY_HEX)
        ax.text(
            center, 0.46, team_stats[label], ha="center", va="center", fontsize=17, weight="bold"
        )
        ax.text(
            center,
            0.16,
            f"League average {league_stats[label]}",
            ha="center",
            va="center",
            fontsize=CAPTION_SIZE - 1,
            color=GRAY_HEX,
        )


# ---------------------------------------------------------------------------------------------
# Figure: cards and keys, placed in inches
# ---------------------------------------------------------------------------------------------
def place(fig, x: float, y: float, width: float, height: float):
    """New axes at a position given in inches from the figure's bottom left corner."""
    return fig.add_axes([x / FIG_W, y / FIG_H, width / FIG_W, height / FIG_H])


def draw_card(fig, index: int, caption: str):
    """A white card with its caption. Returns the plot area and where the key line starts."""
    x = MARGIN + index * (CARD_W + GAP)
    fig.add_artist(
        FancyBboxPatch(
            (x / FIG_W, FOOTER / FIG_H),
            CARD_W / FIG_W,
            CARD_H / FIG_H,
            boxstyle=f"round,pad=0,rounding_size={0.1 / FIG_W}",
            mutation_aspect=FIG_W / FIG_H,  # keeps the corners round in inches, not stretched
            facecolor=PLAIN_WHITE_HEX,
            edgecolor=CARD_BORDER_HEX,
            linewidth=1,
            transform=fig.transFigure,
            zorder=-1,
        )
    )
    top = FOOTER + CARD_H - PAD
    fig.text(
        (x + PAD) / FIG_W, (top - 0.1) / FIG_H, caption, fontsize=9, weight="bold", va="center"
    )
    return place(fig, x + PAD, FOOTER + PAD, PLOT_W, PLOT_H), (x + PAD, top - 0.42)


def marker(kind: str, face: str, edge: str, label: str) -> Line2D:
    return Line2D([], [], marker=kind, ls="", mfc=face, mec=edge, label=label)


def draw_legend(fig, handles: list, key_position: tuple) -> None:
    x, y = key_position
    fig.legend(
        handles=handles,
        loc="center left",
        bbox_to_anchor=(x / FIG_W, y / FIG_H),
        frameon=False,
        borderpad=0,
        borderaxespad=0,
        fontsize=CAPTION_SIZE - 0.5,
        handlelength=1,
        handletextpad=0.3,
        columnspacing=1.2,
        ncol=len(handles),
    )


def draw_scale_key(fig, key_position: tuple) -> None:
    """The key of the two area plots: the colour scale and where it is at its fullest."""
    x, y = key_position
    size = CAPTION_SIZE - 0.5
    fig.text(x / FIG_W, y / FIG_H, f"Fewer (≤ -{VS_LEAGUE_LIMIT}%)", fontsize=size, va="center")
    bar = place(fig, x + 1.0, y - 0.05, 1.2, 0.1)
    bar.imshow(np.linspace(0, 1, 256)[None, :], cmap=VS_LEAGUE_CMAP, aspect="auto")
    bar.axis("off")
    fig.text(
        (x + 2.3) / FIG_W, y / FIG_H, f"More (≥ +{VS_LEAGUE_LIMIT}%)", fontsize=size, va="center"
    )


def draw_header(fig, team: str, team_shots: pd.DataFrame, season_shots: pd.DataFrame, games):
    """The crest, a square as high as the stat cards and aligned with them, and the cards."""
    team_games, league_games = games
    bottom = FOOTER + CARD_H + STATS_GAP
    crest = place(fig, MARGIN, bottom, STATS_H, STATS_H)
    crest.set_xlim(0, 1)
    crest.set_ylim(0, 1)
    crest.axis("off")
    draw_team_logo(crest, team, 0.5, 0.5, size=1.0, saturation=1)
    left = MARGIN + STATS_H + GAP
    draw_stats(
        place(fig, left, bottom, FIG_W - MARGIN - left, STATS_H),
        summarize(team_shots, team_games),
        summarize(season_shots, league_games),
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
    games = (
        len(get_team_matches_from_season(competition_id, season_id, team)),
        2 * len(get_all_matches_from_season(competition_id, season_id)),
    )

    fig = plt.figure(figsize=(FIG_W, FIG_H), dpi=100)
    fig.patch.set_facecolor(FIG_BACKGROUND_COLOR)
    draw_header(fig, team, team_shots, season_shots, games)

    ax, key = draw_card(fig, 0, "Shots by how the move started")
    draw_shot_sources(ax, team_shots, season_shots)
    draw_legend(
        fig,
        [marker("s", PURPLE_HEX, "none", team), marker("s", LEAGUE_BAR_HEX, "none", "League")],
        key,
    )

    ax, key = draw_card(fig, 1, "Where the shots were taken")
    draw_shot_map(ax, team_shots)
    draw_legend(
        fig,
        [
            marker("o", "none", PURPLE_HEX, "Shot (size = xG)"),
            marker("o", PURPLE_HEX, PLAIN_BLACK_HEX, "Goal"),
        ],
        key,
    )

    ax, key = draw_card(fig, 2, "Shots by area, % points vs league")
    draw_zone_difference(ax, area_shares(team_shots), area_shares(season_shots))
    draw_scale_key(fig, key)

    ax, key = draw_card(fig, 3, "Chance quality (xG), % points vs league")
    draw_zone_difference(ax, area_shares(team_shots, "xg"), area_shares(season_shots, "xg"))
    draw_scale_key(fig, key)

    fig.text(MARGIN / FIG_W, 0.15 / FIG_H, "Data: StatsBomb", fontsize=7, color=GRAY_HEX)
    fig.text(
        1 - MARGIN / FIG_W,
        0.15 / FIG_H,
        PERSONAL_WATERMARK,
        ha="right",
        fontsize=7,
        color=GRAY_HEX,
    )

    save_figure(
        fig,
        OUTPUT_DIR / "shot_profile" / f"{competition_id}_{season_id}_{team.replace(' ', '_')}.png",
    )


if __name__ == "__main__":
    main()
