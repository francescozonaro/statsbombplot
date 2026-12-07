import matplotlib
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from statsbombplot import plotting  # noqa: E402
from statsbombplot.plotting import save_figure  # noqa: E402


def test_save_figure_creates_missing_folders(tmp_path):
    fig, _ = plt.subplots()
    target = tmp_path / "a" / "b" / "fig.png"
    save_figure(fig, target, dpi=50)
    assert target.is_file()
    plt.close(fig)


def test_team_without_a_logo_is_written_as_text(monkeypatch):
    monkeypatch.setattr(plotting, "load_team_logo", lambda team: None)
    fig, ax = plt.subplots()
    plotting.draw_team_logo(ax, "Leicester City", 1, 2)
    assert [t.get_text() for t in ax.texts] == ["Leicester City"]
    plt.close(fig)


def test_logo_is_an_inset_axes_at_the_data_point(monkeypatch):
    from PIL import Image

    monkeypatch.setattr(plotting, "load_team_logo", lambda team: Image.new("RGBA", (10, 10)))
    fig, ax = plt.subplots()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    plotting.draw_team_logo(ax, "A", 5, 5, size=0.1)
    (logo_ax,) = ax.child_axes
    box = logo_ax.get_position()
    assert (box.x0 + box.x1) / 2 == pytest.approx(
        ax.get_position().x0 + ax.get_position().width / 2
    )
    plt.close(fig)


def test_pitch_keeps_its_proportions():
    from statsbombplot.pitch import FullPitch

    fig, ax = plt.subplots(figsize=(15, 10))
    FullPitch().draw(ax)
    assert ax.get_aspect() == 1.0  # equal: a circle is not stretched
    plt.close(fig)
