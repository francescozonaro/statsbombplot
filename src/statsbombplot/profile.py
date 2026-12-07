"""The layout shared by the team profiles: a row of stat cards above a row of plot cards.

A profile is one image. On top, the team's crest and a row of cards, each a metric against the
league average. Below, a row of white cards with a caption, a key line and a plot each. Sizes are
in inches, so that cards, corners and margins stay true whatever their number and widths.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch

from .config import (
    FIG_BACKGROUND_COLOR,
    GRAY_HEX,
    PERSONAL_WATERMARK,
    PLAIN_WHITE_HEX,
    PURPLE_HEX,
)
from .data import get_all_matches_from_season, get_team_matches_from_season
from .plotting import draw_team_logo, save_figure

CARD_BORDER_HEX = "#e3dfd6"
CAPTION_SIZE = 8
KEY_SIZE = CAPTION_SIZE - 0.5

# The colours of a difference from the league: sand below it, purple above it
BELOW_LEAGUE_HEX = "#e9c796"
VS_LEAGUE_CMAP = LinearSegmentedColormap.from_list(
    "vs_league", [BELOW_LEAGUE_HEX, PLAIN_WHITE_HEX, PURPLE_HEX]
)
# Percentage points from the league at which the colour is at its fullest, the same for every
# team so that profiles can be compared
VS_LEAGUE_LIMIT = 10

# Space (inches, left and bottom) a scatterplot's axis labels need inside its card
SCATTER_ROOM = (0.5, 0.4)

# Layout, in inches
FIG_W = 16
MARGIN, GAP, PAD = 0.48, 0.24, 0.18
HEADER = 0.62  # a plot card's caption and key
FOOTER, STATS_H, STATS_GAP, TOP = 0.45, 1.0, 0.25, 0.15


def games_played(competition_id: int, season_id: int, team: str) -> tuple[int, int]:
    """The games a team played in the season, and the team-games of the whole league.

    A league's total is each game counted twice, once for each team, so that per-game averages
    of the league and of the team are made over the same kind of unit.
    """
    team_games = len(get_team_matches_from_season(competition_id, season_id, team))
    return team_games, 2 * len(get_all_matches_from_season(competition_id, season_id))


def draw_badge_scatter(
    ax,
    table: pd.DataFrame,
    team: str,
    x_axis: tuple,
    y_axis: tuple,
    corners: tuple,
    x_format: str = "{:.0%}",
    y_format: str = "{:.0%}",
    badge_size: float = 0.055,
) -> None:
    """Every team as its badge, the chosen team in colour and the others in grey.

    `table` has one row per team; `badge_size` is the width of a badge as a share of the plot's. The medians (dashed) cut the plot in four, and each corner
    (top left, top right, bottom left, bottom right) says what it means.
    """
    (x_column, x_label), (y_column, y_label) = x_axis, y_axis  # column of `table`, axis label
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
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: x_format.format(value)))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: y_format.format(value)))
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
        draw_team_logo(ax, other, x[other], y[other], size=badge_size, saturation=0)
    draw_team_logo(ax, team, x[team], y[team], size=badge_size * 1.8, saturation=1)


def marker(kind: str, face: str, edge: str, label: str) -> Line2D:
    """A legend handle: a marker with a fill and an edge."""
    return Line2D([], [], marker=kind, ls="", mfc=face, mec=edge, label=label)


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


class ProfileFigure:
    """The figure of a profile: stat cards on top and rows of plot cards below.

    `rows` has one entry for each row of plot cards, from the top: the width of each of its cards
    and the height of its plots, all in inches. `width` is the width of the figure.
    """

    def __init__(
        self,
        rows: list[tuple[list[float], float]],
        header_height: float = STATS_H,
        width: float = FIG_W,
    ):
        self.width = width
        self.rows = rows
        self.header_height = header_height
        self.card_heights = [PAD + HEADER + plot_height + PAD for _, plot_height in rows]
        self.cards_height = sum(self.card_heights) + (len(rows) - 1) * GAP
        self.height = FOOTER + self.cards_height + STATS_GAP + header_height + TOP
        self.fig = plt.figure(figsize=(self.width, self.height), dpi=100)
        self.fig.patch.set_facecolor(FIG_BACKGROUND_COLOR)

    @staticmethod
    def equal_widths(count: int) -> list[float]:
        """Widths that fill the figure with `count` cards of the same size."""
        return [(FIG_W - 2 * MARGIN - (count - 1) * GAP) / count] * count

    def place(self, x: float, y: float, width: float, height: float):
        """New axes at a position given in inches from the figure's bottom left corner."""
        return self.fig.add_axes(
            [x / self.width, y / self.height, width / self.width, height / self.height]
        )

    def add_card(self, row: int, index: int, caption: str, room: tuple[float, float] = (0, 0)):
        """A white card with its caption. Returns its plot area and where the key line starts.

        `room` leaves that much space (inches, on the left and at the bottom) for axis labels.
        """
        widths, plot_height = self.rows[row]
        card_height = self.card_heights[row]
        x = MARGIN + sum(widths[:index]) + index * GAP
        y = FOOTER + sum(self.card_heights[row + 1 :]) + (len(self.rows) - 1 - row) * GAP
        self.fig.add_artist(
            FancyBboxPatch(
                (x / self.width, y / self.height),
                widths[index] / self.width,
                card_height / self.height,
                boxstyle=f"round,pad=0,rounding_size={0.1 / self.width}",
                mutation_aspect=self.width / self.height,  # keeps the corners round in inches
                facecolor=PLAIN_WHITE_HEX,
                edgecolor=CARD_BORDER_HEX,
                linewidth=1,
                transform=self.fig.transFigure,
                zorder=-1,
            )
        )
        top = y + card_height - PAD
        self.fig.text(
            (x + PAD) / self.width,
            (top - 0.1) / self.height,
            caption,
            fontsize=9,
            weight="bold",
            va="center",
        )
        left_room, bottom_room = room
        ax = self.place(
            x + PAD + left_room,
            y + PAD + bottom_room,
            widths[index] - 2 * PAD - left_room,
            plot_height - bottom_room,
        )
        return ax, (x + PAD, top - 0.42)

    def legend(self, handles: list, key_position: tuple) -> None:
        """A one-line key of marker handles, starting at the card's key position."""
        x, y = key_position
        self.fig.legend(
            handles=handles,
            loc="center left",
            bbox_to_anchor=(x / self.width, y / self.height),
            frameon=False,
            borderpad=0,
            borderaxespad=0,
            fontsize=KEY_SIZE,
            handlelength=1,
            handletextpad=0.3,
            columnspacing=1.2,
            ncol=len(handles),
        )

    def scale_key(self, key_position: tuple) -> None:
        """The key of a difference from the league: the colour scale and where it is fullest."""
        x, y = key_position
        self.fig.text(
            x / self.width, y / self.height, f"Fewer (≤ -{VS_LEAGUE_LIMIT}%)", fontsize=KEY_SIZE,
            va="center",
        )  # fmt: skip
        bar = self.place(x + 1.0, y - 0.05, 1.2, 0.1)
        bar.imshow(np.linspace(0, 1, 256)[None, :], cmap=VS_LEAGUE_CMAP, aspect="auto")
        bar.axis("off")
        self.fig.text(
            (x + 2.3) / self.width,
            y / self.height,
            f"More (≥ +{VS_LEAGUE_LIMIT}%)",
            fontsize=KEY_SIZE,
            va="center",
        )

    def add_header(
        self, team: str, team_stats: dict | None = None, league_stats: dict | None = None
    ) -> None:
        """The team's crest. With stats, the crest is a square as high as the stat cards, aligned
        with them to its right; without, it is centred on its own.
        """
        bottom = FOOTER + self.cards_height + STATS_GAP
        size = self.header_height
        left = MARGIN if team_stats else (self.width - size) / 2
        crest = self.place(left, bottom, size, size)
        crest.set_xlim(0, 1)
        crest.set_ylim(0, 1)
        crest.axis("off")
        draw_team_logo(crest, team, 0.5, 0.5, size=1.0, saturation=1)
        if team_stats:
            cards_left = MARGIN + size + GAP
            draw_stats(
                self.place(cards_left, bottom, self.width - MARGIN - cards_left, size),
                team_stats,
                league_stats,
            )

    def save(self, path) -> None:
        """Add the footer and write the image."""
        y = 0.15 / self.height
        self.fig.text(MARGIN / self.width, y, "Data: StatsBomb", fontsize=7, color=GRAY_HEX)
        self.fig.text(
            1 - MARGIN / self.width, y, PERSONAL_WATERMARK, ha="right", fontsize=7, color=GRAY_HEX
        )
        save_figure(self.fig, path)
