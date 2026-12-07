"""A team's goalkeeper passing over a season, set against the league.

Five cards on top are about the goalkeeper's passes. Below: where the completed passes landed,
compared with the league (the pitch is cut into seven zones, the two flanks apart), and two
scatterplots of every team's goalkeeper, with the chosen team highlighted: how far the possessions
that the goalkeeper starts get, and how the goalkeeper copes with pressure.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle, Wedge

from statsbombplot.cli import resolve_season, resolve_team, season_args
from statsbombplot.config import (
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    OUTPUT_DIR,
    PITCH_HEIGHT,
    PITCH_WIDTH,
    PLAIN_WHITE_HEX,
)
from statsbombplot.data import (
    get_all_matches_from_season,
    get_team_matches_from_season,
    iter_season_matches,
)
from statsbombplot.events import goalkeeper_passes, goalkeeper_possessions
from statsbombplot.pitch import FullPitch
from statsbombplot.plotting import apply_style, draw_team_logo
from statsbombplot.profile import (
    PAD,
    VS_LEAGUE_CMAP,
    VS_LEAGUE_LIMIT,
    ProfileFigure,
)

# ---------------------------------------------------------------------------------------------
# The part of the pitch that is shown (StatsBomb yards): from the goalkeeper's goal to x = 90
# ---------------------------------------------------------------------------------------------
VIEW_LEFT, VIEW_RIGHT = -0.15, 90  # the left edge shows the whole goal line
VIEW_BOTTOM, VIEW_TOP = -0.15, PITCH_HEIGHT + 0.15

# The pitch is cut into seven zones, each its own: the penalty area (with its arc), the centre
# and the two flanks before the halfway line, the centre and the two flanks after it. The
# flanks are what lies outside the width of the penalty box (y below 18 or above 62), and the
# two sides are separate zones. Each zone has the spot where its label goes.
HALFWAY = PITCH_WIDTH / 2
BOX_DEPTH, BOX_BOTTOM, BOX_TOP = 18, 18, 62
SPOT, ARC_RADIUS = (12, 40), 10
ZONE_LABELS = {
    "area": (9, 54),
    "bottom flank, own half": (30, 9),
    "centre, own half": (39, 40),
    "top flank, own half": (30, 71),
    "bottom flank, opposite half": (75, 9),
    "centre, opposite half": (75, 40),
    "top flank, opposite half": (75, 71),
}

# ---------------------------------------------------------------------------------------------
# Look
# ---------------------------------------------------------------------------------------------
SCATTER_ROOM = (0.5, 0.4)  # inches left of and below a scatterplot for its axis labels
OTHER_TEAMS_HEX = "#b9b4aa"
# Three cards of the same width. The pitch sets the height of the plots.
CARD_WIDTH = ProfileFigure.equal_widths(3)[0]
PLOT_HEIGHT = (CARD_WIDTH - 2 * PAD) * (VIEW_TOP - VIEW_BOTTOM) / (VIEW_RIGHT - VIEW_LEFT)
ROWS = [([CARD_WIDTH] * 3, PLOT_HEIGHT)]
SCATTER_ROOM = (0.5, 0.4)  # inches left of and below a scatterplot for its axis labels
OTHER_TEAMS_HEX = "#b9b4aa"

# The scatterplots, each: caption, (x column, label), (y column, label), what each corner
# means (top left, top right, bottom left, bottom right), as listed in team_table
SCATTERS = [
    (
        "Reaching the final third",
        ("long_share", "Share of long passes"),
        ("reach", "Possessions reaching the final third"),
        ("Builds short,\ngets forward", "Goes long,\ngets forward",
         "Builds short,\nstays deep", "Goes long,\nstays deep"),
    ),
    (
        "Passes under pressure",
        ("pressed_share", "Share of passes under pressure"),
        ("pressed_completion", "Completion under pressure"),
        ("Rarely pressed,\ncopes well", "Often pressed,\ncopes well",
         "Rarely pressed,\ncopes badly", "Often pressed,\ncopes badly"),
    ),
]  # fmt: skip


# ---------------------------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------------------------
def zone_of(x: pd.Series, y: pd.Series) -> pd.Series:
    """The zone each point of the pitch is in."""
    in_box = (x < BOX_DEPTH) & y.between(BOX_BOTTOM, BOX_TOP)
    in_arc = (x - SPOT[0]) ** 2 + (y - SPOT[1]) ** 2 <= ARC_RADIUS**2
    area = in_box | (in_arc & (x >= BOX_DEPTH))
    half = np.where(x < HALFWAY, "own half", "opposite half")
    lane = np.select([y < BOX_BOTTOM, y > BOX_TOP], ["bottom flank", "top flank"], "centre")
    zone = pd.Series(lane + ", " + half, index=x.index)
    return zone.mask(area, "area")


def zone_shares(passes: pd.DataFrame) -> dict:
    """Share (in %) of the completed passes that landed in each zone."""
    landed = passes[passes["completed"]]
    counts = zone_of(landed["end_x"], landed["end_y"]).value_counts()
    return {zone: 100 * counts.get(zone, 0) / counts.sum() for zone in ZONE_LABELS}


def summarize(passes: pd.DataFrame, games: int) -> dict:
    """The stat cards: the goalkeeper's passes."""
    long_passes = passes[passes["is_long"]]
    return {
        "Passes per game": f"{len(passes) / games:.1f}",
        "Long-pass share": f"{passes['is_long'].mean():.1%}",
        "Pass completion": f"{passes['completed'].mean():.1%}",
        "Long-pass completion": f"{long_passes['completed'].mean():.1%}",
        "Average pass length": f"{passes['length'].mean():.1f} yd",
    }


def team_table(season_passes: pd.DataFrame, season_possessions: pd.DataFrame) -> pd.DataFrame:
    """One row per team, with the numbers the scatterplots use."""
    by_team = season_passes.groupby("team_name")
    pressed = season_passes[season_passes["pressed"]].groupby("team_name")
    return pd.DataFrame(
        {
            "long_share": by_team["is_long"].mean(),
            "pressed_share": by_team["pressed"].mean(),
            "pressed_completion": pressed["completed"].mean(),
            "reach": season_possessions.groupby("team_name")["reached_final_third"].mean(),
        }
    )


# ---------------------------------------------------------------------------------------------
# Plots, each drawn on the axes it is given
# ---------------------------------------------------------------------------------------------
def draw_zone_difference(ax, team_shares: dict, league_shares: dict) -> None:
    """The pitch up to x = 90, each zone coloured by how far the team's share is from the league's."""
    pitch = FullPitch()
    pitch.draw(ax)
    # The sides of the penalty box go on across the pitch, so that the flanks are split from
    # the centre by the same line that closes the area
    for y in (BOX_BOTTOM, BOX_TOP):
        ax.plot(
            [BOX_DEPTH, VIEW_RIGHT],
            [y, y],
            "-",
            alpha=0.8,
            lw=1.5,
            zorder=3,
            color=pitch.lines_color,
        )
    ax.set_xlim(VIEW_LEFT, VIEW_RIGHT)
    ax.set_ylim(VIEW_BOTTOM, VIEW_TOP)
    ax.set_aspect("equal")
    ax.set_facecolor(FIG_BACKGROUND_COLOR)
    norm = TwoSlopeNorm(vmin=-VS_LEAGUE_LIMIT, vcenter=0, vmax=VS_LEAGUE_LIMIT)
    shapes = {  # the zones that are not simple rectangles are drawn over the ones beneath them
        "centre, own half": [Rectangle((0, BOX_BOTTOM), HALFWAY, BOX_TOP - BOX_BOTTOM)],
        "area": [
            Rectangle((0, BOX_BOTTOM), BOX_DEPTH, BOX_TOP - BOX_BOTTOM),
            Wedge(SPOT, ARC_RADIUS, -53.13, 53.13),
        ],
        "bottom flank, own half": [Rectangle((0, 0), HALFWAY, BOX_BOTTOM)],
        "top flank, own half": [Rectangle((0, BOX_TOP), HALFWAY, 80 - BOX_TOP)],
        "centre, opposite half": [Rectangle((HALFWAY, BOX_BOTTOM), HALFWAY, BOX_TOP - BOX_BOTTOM)],
        "bottom flank, opposite half": [Rectangle((HALFWAY, 0), HALFWAY, BOX_BOTTOM)],
        "top flank, opposite half": [Rectangle((HALFWAY, BOX_TOP), HALFWAY, 80 - BOX_TOP)],
    }
    for zone, patches in shapes.items():
        difference = team_shares[zone] - league_shares[zone]
        for patch in patches:
            patch.set(
                facecolor=VS_LEAGUE_CMAP(norm(difference)),
                edgecolor="none",  # the pitch's own lines, at zorder 3, divide the zones
                zorder=2,
            )
            ax.add_patch(patch)
        dark_fill = norm(difference) > 0.8  # only the purple end is dark enough for white text
        ax.text(
            *ZONE_LABELS[zone],
            f"{difference:+.1f}%",
            ha="center",
            va="center",
            fontsize=8.5,
            weight="bold",
            color=PLAIN_WHITE_HEX if dark_fill else "black",
            zorder=7,
        )


def draw_scatter(ax, table: pd.DataFrame, team: str, x_axis: tuple, y_axis: tuple, corners: tuple):
    """Every team's goalkeeper as its badge, the chosen team in colour and the others in grey.

    The league medians (dashed) cut the plot in four, and each corner says what it means.
    """
    (x_column, x_label), (y_column, y_label) = x_axis, y_axis
    x, y = table[x_column], table[y_column]
    ax.set_facecolor(FIG_BACKGROUND_COLOR)
    ax.grid(visible=True, ls=":", color="#d9d5cc", zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b9b4aa")
    ax.tick_params(colors=GRAY_HEX, labelsize=7, length=0)
    ax.set_xlabel(x_label, fontsize=8, color=GRAY_HEX, labelpad=6)
    ax.set_ylabel(y_label, fontsize=8, color=GRAY_HEX, labelpad=6)
    pad_x, pad_y = (
        (x.max() - x.min()) * 0.1,
        (y.max() - y.min()) * 0.25,
    )  # room for the corner texts
    ax.set_xlim(x.min() - pad_x, x.max() + pad_x)
    ax.set_ylim(y.min() - pad_y, y.max() + pad_y)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(plt.FuncFormatter(lambda value, _: f"{value:.0%}"))
    ax.axvline(x.median(), ls="--", lw=0.8, color=GRAY_HEX, zorder=1)
    ax.axhline(y.median(), ls="--", lw=0.8, color=GRAY_HEX, zorder=1)
    for text, (px, py), align in zip(
        corners, [(0.03, 0.97), (0.97, 0.97), (0.03, 0.03), (0.97, 0.03)], [
            ("left", "top"), ("right", "top"), ("left", "bottom"), ("right", "bottom"),
        ],
        strict=True,
    ):  # fmt: skip
        ax.text(
            px, py, text, transform=ax.transAxes, ha=align[0], va=align[1],
            fontsize=7, color=GRAY_HEX, style="italic", zorder=1,
        )  # fmt: skip

    for other in table.index[table.index != team]:  # others in grey, the chosen team on top
        draw_team_logo(ax, other, x[other], y[other], size=0.055, saturation=0)
    draw_team_logo(ax, team, x[team], y[team], size=0.1, saturation=1)


def load_season(competition_id: int, season_id: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every goalkeeper pass of the season, and every possession that began with one."""
    matches = [match.events for match in iter_season_matches(competition_id, season_id)]
    return (
        pd.concat([goalkeeper_passes(events) for events in matches]),
        pd.concat([goalkeeper_possessions(events) for events in matches]),
    )


def main():
    apply_style()
    args = season_args(
        "How a team's goalkeeper distributes the ball over a season, compared with the league.",
        team=True,
    )
    competition_id, season_id = resolve_season(args.competition_id, args.season_id)
    team = resolve_team(args.team, competition_id, season_id)

    season_passes, season_possessions = load_season(competition_id, season_id)
    team_passes = season_passes[season_passes["team_name"] == team]
    team_games = len(get_team_matches_from_season(competition_id, season_id, team))
    league_games = 2 * len(get_all_matches_from_season(competition_id, season_id))
    table = team_table(season_passes, season_possessions)

    profile = ProfileFigure(ROWS)
    profile.add_header(
        team, summarize(team_passes, team_games), summarize(season_passes, league_games)
    )

    ax, key = profile.add_card(0, 0, "Where the passes landed, % points vs league")
    draw_zone_difference(ax, zone_shares(team_passes), zone_shares(season_passes))
    profile.scale_key(key)

    median = Line2D([], [], ls="--", lw=0.8, color=GRAY_HEX, label="League median")
    for index, (caption, x_axis, y_axis, corners) in enumerate(SCATTERS):
        ax, key = profile.add_card(0, index + 1, caption, SCATTER_ROOM)
        draw_scatter(ax, table, team, x_axis, y_axis, corners)
        profile.legend([median], key)

    profile.save(
        OUTPUT_DIR
        / "goalkeeper_profile"
        / f"{competition_id}_{season_id}_{team.replace(' ', '_')}.png"
    )


if __name__ == "__main__":
    main()
