import matplotlib.patches as patches

from ..config import (
    ARC_RADIUS,
    BOX_BOTTOM,
    BOX_DEPTH,
    BOX_TOP,
    FIG_BACKGROUND_COLOR,
    PENALTY_SPOT,
    PITCH_HEIGHT,
    PITCH_WIDTH,
)


class FullPitch:
    """A full horizontal pitch in StatsBomb coordinates (120 x 80)."""

    def __init__(self):
        self.height = float(PITCH_HEIGHT)
        self.width = float(PITCH_WIDTH)
        self.lines_color = "#919191"

    def _draw_pitch_elements(self, ax):

        w, h = self.width, self.height
        # Plot outer lines
        outer_line_pts = [
            [[0, 0], [0, h]],  # Left line
            [[w, 0], [w, h]],  # Right line
            [[0, h], [w, h]],  # Top line
            [[0, 0], [w, 0]],  # Bottom line
        ]

        for line_pt in outer_line_pts:
            ax.plot(
                [line_pt[0][0], line_pt[1][0]],
                [line_pt[0][1], line_pt[1][1]],
                "-",
                alpha=0.8,
                lw=1.5,
                zorder=3,
                color=self.lines_color,
            )

        line_pts = [
            # Center line
            [[w / 2, 0], [w / 2, h]],
            # Left penalty box
            [[0, BOX_BOTTOM], [BOX_DEPTH, BOX_BOTTOM]],  # Bottom line
            [[0, BOX_TOP], [BOX_DEPTH, BOX_TOP]],  # Top line
            [[BOX_DEPTH, BOX_BOTTOM], [BOX_DEPTH, BOX_TOP]],  # Side line
            # Left goal area
            [[0, 30], [6, 30]],  # Bottom line
            [[0, 50], [6, 50]],  # Top line
            [[6, 30], [6, 50]],  # Side line
            [[-0.1, 36], [-0.1, 44]],  # Goal posts (left goal)
            [[0.0, 36], [0.0, 44]],  # Goal posts (left goal)
            [[0.1, 36], [0.1, 44]],
            [[0.2, 36], [0.2, 44]],
            # Right penalty box
            [[w, BOX_BOTTOM], [w - BOX_DEPTH, BOX_BOTTOM]],  # Bottom line
            [[w, BOX_TOP], [w - BOX_DEPTH, BOX_TOP]],  # Top line
            [[w - BOX_DEPTH, BOX_BOTTOM], [w - BOX_DEPTH, BOX_TOP]],  # Side line
            # Right goal area
            [[120, 30], [114, 30]],  # Bottom line
            [[120, 50], [114, 50]],  # Top line
            [[114, 30], [114, 50]],  # Side line
            [[119.8, 36], [119.8, 44]],
            [[119.9, 36], [119.9, 44]],  # Goal posts (right goal)
            [[120, 36], [120, 44]],
            [[120.1, 36], [120.1, 44]],
        ]

        for line_pt in line_pts:
            ax.plot(
                [line_pt[0][0], line_pt[1][0]],
                [line_pt[0][1], line_pt[1][1]],
                "-",
                alpha=0.8,
                lw=1.5,
                zorder=3,
                color=self.lines_color,
            )

        # Left penalty arc
        ax.add_patch(
            patches.Wedge(
                PENALTY_SPOT,  # Center of the arc: the penalty spot
                ARC_RADIUS,
                -53.13,  # Where the arc meets the edge of the box
                53.13,
                fill=True,
                edgecolor=self.lines_color,
                facecolor=self.lines_color,
                zorder=4,
                width=0.02,
                alpha=0.8,
            )
        )

        # Right penalty arc
        ax.add_patch(
            patches.Wedge(
                (w - PENALTY_SPOT[0], PENALTY_SPOT[1]),  # Center of the arc: the penalty spot
                ARC_RADIUS,
                126.87,  # Where the arc meets the edge of the box
                233.13,
                fill=True,
                edgecolor=self.lines_color,
                facecolor=self.lines_color,
                zorder=4,
                width=0.02,
                alpha=0.8,
            )
        )

        # Center circle
        ax.add_patch(
            patches.Wedge(
                (60, 40),  # Middle of the pitch
                10,  # Radius of the center circle
                0,
                360,
                fill=True,
                edgecolor=self.lines_color,
                facecolor=self.lines_color,
                zorder=4,
                width=0.02,
                alpha=0.8,
            )
        )

        ax.add_patch(
            patches.Circle(
                (60, 40),  # Middle of the pitch
                0.5,  # Radius of the center circle
                fill=True,
                edgecolor=self.lines_color,
                facecolor=self.lines_color,
                zorder=4,
                alpha=1,
            )
        )

    def draw(self, ax):
        """
        Plot an empty horizontal football pitch, returning Matplotlib's ax object so we can keep adding elements to it.
        """

        ax.set_ylim([-5, self.height + 5])
        ax.set_xlim([-5, self.width + 5])
        ax.add_patch(patches.Rectangle((0, 0), self.width, self.height, color=FIG_BACKGROUND_COLOR))

        self._draw_pitch_elements(ax)

        ax.set_aspect("equal")  # so that the circles are round
        ax.axis("off")
        return ax

    def add_pitch_notes(self, ax, extra_text=None):
        """
        Adds author tag and extra text to the bottom left of the plot.
        """
        if extra_text:
            for i, text in enumerate(extra_text):
                ax.text(
                    -0.25,
                    -2.4 - 2 * i,
                    text,
                    fontsize=10,
                    va="center",
                    ha="left",
                )

    def add_pitch_legend(self, ax, legend_elements):
        """
        Adds legend at the top of the plot
        """
        ax.legend(
            handles=legend_elements,
            loc="upper center",
            ncol=len(legend_elements),
            bbox_to_anchor=(0.5, 1),
            fontsize=10,
            fancybox=True,
            frameon=False,
            handletextpad=0.5,
            handleheight=1.2,
        )
