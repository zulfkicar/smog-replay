"""Draw the descriptive 24-hour replay. Called by warning_study --figure."""
from pathlib import Path

from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from pipeline.warning_study import at, budget_edges

INK, MUTED, GRID = "#16283B", "#44596C", "#DDE4EA"
NEW, HIGH = "#AA430F", "#006291"


def draw(curve, groups):
    total, half = curve[-1], at(curve, .5)
    matches = budget_edges(curve, total.false_high)
    with rc_context({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": MUTED}):
        fig = Figure(figsize=(12, 7.1), facecolor="white")
        fig.text(.055, .921, "At a 50% cutoff, most new smog crossings go undetected",
                 size=18, weight="bold")
        fig.text(.055, .868, f"Smog Replay   /   Four Pakistani cities   /   2021–2025   /   "
                 f"{sum(g.n for g, _ in groups):,} archived forecasts with complete outcomes", color=MUTED)
        legend = [Line2D([], [], marker=m, color=c, lw=2, ls=style, markersize=7)
                  for m, c, style in (("o", NEW, "-"), ("s", HIGH, "--"))]
        fig.legend(legend, [f"Prior mean ≤75 µg/m³   ·   {total.new} new crossings",
                            f"Prior mean >75 µg/m³   ·   {total.continued} continuations"],
                   loc="center left", bbox_to_anchor=(.045, .807), frameon=False, ncol=2, columnspacing=3)
        left = fig.add_axes([.085, .285, .385, .405])
        right = fig.add_axes([.58, .285, .385, .405])
        for ax, title, label in [(left, "A    Share of events caught", "Alert cutoff"),
                                 (right, "B    Observed event rate", "Mean forecast in each 20-point band")]:
            ax.set_title(title, loc="left", size=13, weight="bold", pad=14)
            ax.set(xlim=(0, 1), ylim=(0, 1))
            ax.set_xlabel(label, labelpad=9)
            ax.set_xticks([i / 5 for i in range(6)])
            ax.set_yticks([i / 5 for i in range(6)])
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0, pad=7, labelsize=10)
            ax.grid(axis="y", color=GRID, lw=.8)
            ax.set_axisbelow(True)

        left.axvline(.5, color=MUTED, lw=1, ls=":")
        right.plot([0, 1], [0, 1], color=MUTED, lw=1.2, ls=":")
        right.text(.73, .24, "Perfect agreement", ha="center", size=10, color=MUTED)
        right.annotate("", (.61, .61), (.73, .30), arrowprops={"arrowstyle": "->", "color": MUTED})
        for i, (field, color, marker, style) in enumerate([("new", NEW, "o", "-"), ("continued", HIGH, "s", "--")]):
            denominator = getattr(total, field)
            recall = getattr(half, field) / denominator
            points = [(pt.cutoff, getattr(pt, field) / denominator) for pt in curve[1:]]
            xs, ys = zip(*([(1, 0)] + points + [(0, 1)]))
            # Descending cutoffs retain the current count until the next score.
            left.step(xs, ys, where="post", color=color, lw=2, ls=style, clip_on=False)
            left.plot(.5, recall, marker=marker, ms=9, color=color, mec="white", mew=1.5)
            left.annotate(f"{recall:.0%}", (.5, recall), xytext=(-10, -18 if i else -8),
                          textcoords="offset points", ha="right", weight="bold", size=12, color=color)
            for j, band in enumerate(groups[i][1]):
                if not band:
                    continue
                xy = band.forecast, band.observed
                right.plot(*xy, marker=marker, color=color, ms=8, mec="white", mew=1)
                dx, dy = (0, -17) if not i else (0, 9)
                if j == 0 and not i:
                    dx, dy = 26, 2
                if j == 4 and i:
                    dx, dy = -22, -2
                right.annotate(f"{band.n:,}", xy, xytext=(dx, dy), textcoords="offset points",
                               ha="center", color=color, size=10, weight="bold")

        fig.text(.085, .158, f"The 50% cutoff produced {half.false} false alarms.", size=10.5, color=MUTED)
        fig.text(.58, .158, "Labels count forecasts, including non-events.", size=10.5, color=MUTED)
        fig.add_artist(Line2D([.055, .965], [.115, .115], transform=fig.transFigure, color=GRID))
        fig.text(.055, .061, f"With {total.false_high} false alarms, as for persistence, the model caught "
                 f"{matches[0].new}–{matches[-1].new} new crossings and missed "
                 f"{total.continued - matches[0].continued} continuations.", size=11.5, weight="bold")
        out = Path(__file__).resolve().parents[1] / "docs/images/warning-study.png"
        fig.savefig(out, dpi=210)
