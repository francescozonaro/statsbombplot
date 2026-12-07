from __future__ import annotations

import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from PIL import Image, ImageEnhance

from .config import FONT_FAMILY, GRAY_HEX, TEAM_LOGO_URL


def apply_style() -> None:
    """Apply the default matplotlib style (font family) used by all plots."""
    plt.rcParams["font.family"] = FONT_FAMILY


LOGO_TIMEOUT_SECONDS = 10


_network_down = False  # once a download times out or cannot connect, the others are not tried


@lru_cache(maxsize=None)
def load_team_logo(team: str, mode: str = "RGBA") -> Image.Image | None:
    """Download a team's logo (once for each run), or return None if we have none or the
    download fails. After the first timeout or connection failure no more downloads are tried,
    so an offline run does not wait for every team.
    """
    global _network_down
    url = TEAM_LOGO_URL.get(team)
    if url is None or _network_down:
        return None
    try:
        response = urllib.request.urlopen(url, timeout=LOGO_TIMEOUT_SECONDS)
    except urllib.error.HTTPError:  # this logo is missing; others may be fine
        return None
    except OSError:  # timeout or no connection
        _network_down = True
        return None
    try:
        with response:
            return Image.open(response).convert(mode)
    except OSError:  # an unreadable image
        return None


def draw_team_logo(
    ax: Axes, team: str, x: float, y: float, size: float = 0.05, saturation: float = 0.5
) -> None:
    """Draw a team's logo centred on the data point (x, y), or its name if there is no logo.

    `size` is the logo's width as a share of the axes width (the logo stays square), so it does
    not depend on the data units. Set the axis limits and the figure layout before calling.
    """
    logo = load_team_logo(team)
    if logo is None:
        ax.text(x, y, team, ha="center", va="center", fontsize=7, color=GRAY_HEX)
        return
    logo = ImageEnhance.Color(logo).enhance(saturation)
    width, height = ax.get_window_extent().size
    center = ax.transAxes.inverted().transform(ax.transData.transform((x, y)))
    box = (center[0] - size / 2, center[1] - size * width / height / 2, size, size * width / height)
    logo_ax = ax.inset_axes(box, transform=ax.transAxes)
    logo_ax.imshow(logo)
    logo_ax.axis("off")


def save_figure(fig: Figure, path: str | Path, dpi: int = 300) -> None:
    """Save the figure as a PNG at `path`, creating parent folders if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", format="png", dpi=dpi)
