"""Each drawing function of the profiles draws what it should, on made-up numbers (no network)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from test_profiles import load_script  # noqa: E402

from statsbombplot import plotting  # noqa: E402
from statsbombplot.profile import SCATTER_ROOM, ProfileFigure, draw_badge_scatter, marker  # noqa: E402


@pytest.fixture(autouse=True)
def no_logos(monkeypatch):
    """A team is written as text: nothing is downloaded."""
    monkeypatch.setattr(plotting, "load_team_logo", lambda team, mode="RGBA": None)


@pytest.fixture
def ax():
    fig, axes = plt.subplots()
    yield axes
    plt.close(fig)


def texts(axes):
    return [t.get_text() for t in axes.texts]


def test_shot_map_draws_goals_and_misses_for_open_play_and_counters(ax):
    shot_profile = load_script("shot_profile")
    team_shots = pd.DataFrame(
        {
            "x": [100.0, 110.0, 105.0, 90.0],
            "y": [30.0, 40.0, 45.0, 20.0],
            "xg": [0.1, 0.5, 0.3, 0.05],
            "is_goal": [False, True, True, False],
            "play_pattern": ["Regular Play", "Regular Play", "From Counter", "From Counter"],
        }
    )
    shot_profile.draw_shot_map(ax, team_shots)
    sizes = [len(c.get_offsets()) for c in ax.collections]
    assert sorted(sizes) == [1, 1, 1, 1]  # open play and counter, goal and miss: one shot each


def test_paired_bars_write_a_value_for_each_bar(ax):
    shot_profile = load_script("shot_profile")
    team = pd.Series([50.0, 30.0, 20.0], index=["a", "b", "c"])
    other = pd.Series([40.0, 35.0, 25.0], index=["a", "b", "c"])
    shot_profile.draw_paired_bars(ax, team, other, red="a")
    assert texts(ax).count("a") == 1
    assert "  50.00%" in texts(ax) and "  25.00%" in texts(ax)
    assert len(ax.patches) == 6


def test_zone_difference_labels_each_of_the_seven_zones(ax):
    goalkeeper_profile = load_script("goalkeeper_profile")
    zones = goalkeeper_profile.ZONE_LABELS
    team = {zone: 20.0 for zone in zones}
    league = {zone: 10.0 for zone in zones}
    goalkeeper_profile.draw_zone_difference(ax, team, league)
    assert texts(ax) == ["+10.0%"] * 7


def test_badge_scatter_marks_every_team(ax):
    table = pd.DataFrame({"share": [0.2, 0.5, 0.8], "xg": [0.08, 0.1, 0.09]}, index=["A", "B", "C"])
    corners = ("tl", "tr", "bl", "br")
    draw_badge_scatter(ax, table, "B", ("share", "Share"), ("xg", "xG"), corners, y_format="{:.2f}")
    assert {"A", "B", "C"} <= set(texts(ax))
    assert set(corners) <= set(texts(ax))


def test_profile_figure_is_saved(tmp_path):
    profile = ProfileFigure([(ProfileFigure.equal_widths(3), 3.0)], header_height=0.6)
    profile.add_header("A")
    for index in range(3):
        _, key = profile.add_card(0, index, f"Card {index}", SCATTER_ROOM)
        profile.legend([marker("o", "none", "black", "Shot")], key)
    target = tmp_path / "profile.png"
    profile.save(target)
    plt.close(profile.fig)
    assert target.is_file()
