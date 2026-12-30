"""Единый стиль графиков."""
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from src.data import IMAGES

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
MUTED = "#c2c2c2"
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
BLUES = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"])


def set_style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
        "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.titlepad": 12, "axes.edgecolor": MUTED,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "legend.frameon": False, "lines.linewidth": 2,
    })


def barh(ax, series, fmt, highlight=0, title=""):
    """Горизонтальные столбцы с подписями. Первые highlight столбцов выделены."""
    colors = [BLUE if i < highlight or not highlight else MUTED for i in range(len(series))]
    bars = ax.barh(series.index.astype(str), series.to_numpy(), color=colors, height=0.65)
    ax.bar_label(bars, labels=[fmt.format(v) for v in series], padding=4, color=INK)
    ax.invert_yaxis()
    ax.set_title(title)
    ax.xaxis.set_visible(False)
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    ax.margins(x=0.15)


def save(fig, name):
    IMAGES.mkdir(exist_ok=True)
    fig.savefig(IMAGES / f"{name}.png", facecolor="white")
