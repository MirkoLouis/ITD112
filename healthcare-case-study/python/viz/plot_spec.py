"""Shared plotting helpers for the Seaborn figures (T03, used by T10).

Loads config/plot_spec.yaml and turns it into a matplotlib theme,
colormaps and a save function, so every Python figure uses the same
colours, size and resolution as its R counterpart (R/plot_spec.R).

Chart checklist: every colour or line encoding gets a legend entry;
render and compare with the R version before review; no bare y/n YAML
keys in the spec (R's yaml package reads them as booleans).
"""

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # file output only; no display needed

import matplotlib.pyplot as plt  # noqa: E402
import yaml  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parents[2]
SPEC_PATH = PROJECT_DIR / "config" / "plot_spec.yaml"
FIGURES_DIR = PROJECT_DIR / "figures" / "py"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"


def load_spec(path: Path = SPEC_PATH) -> dict:
    """Read the shared plot specification."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def apply_theme(spec: dict) -> None:
    """Set matplotlib defaults from the spec: text colours, font size,
    recessive grid, no top/right spines, white surface."""
    colors, figure = spec["colors"], spec["figure"]
    plt.rcParams.update({
        "figure.facecolor": colors["surface"],
        "axes.facecolor": colors["surface"],
        "savefig.facecolor": colors["surface"],
        "font.size": figure["base_font_size"],
        "text.color": colors["text"],
        "axes.labelcolor": colors["text"],
        "axes.titlecolor": colors["text"],
        "axes.edgecolor": colors["text_secondary"],
        "xtick.color": colors["text_secondary"],
        "ytick.color": colors["text_secondary"],
        "axes.grid": True,
        "grid.color": colors["grid"],
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": figure["line_width_pt"],
    })


def diverging_cmap(spec: dict) -> LinearSegmentedColormap:
    """Blue -> grey -> red colormap for signed values (centre set per chart)."""
    diverging = spec["colors"]["diverging"]
    return LinearSegmentedColormap.from_list(
        "spec_diverging", [diverging["low"], diverging["mid"], diverging["high"]])


def sequential_cmap(spec: dict) -> LinearSegmentedColormap:
    """One-hue light -> dark colormap for magnitudes."""
    return LinearSegmentedColormap.from_list("spec_sequential", spec["colors"]["sequential"])


def new_figure(spec: dict, **subplot_args):
    """Figure at the spec's size with constrained layout. The saved image
    is exactly width x height x dpi pixels, as in R."""
    figure = spec["figure"]
    return plt.subplots(figsize=(figure["width_in"], figure["height_in"]),
                        layout="constrained", **subplot_args)


def marker_area(spec: dict) -> float:
    """matplotlib marker area (points squared) for the spec's diameter."""
    return spec["figure"]["point_size_pt"] ** 2


def dollar_label(value: float) -> str:
    """Tick label such as "$1,000" for a log-scaled dollar axis."""
    return f"${value:,.0f}"


def reserve_label_margin(fig, spec: dict, bottom_fraction: float = 0.0) -> None:
    """Keep the spec's right margin free for direct labels at line ends,
    and optionally a bottom strip for a caption. Constrained layout
    ignores annotations and free text, so without this they could run off
    the figure or overlap the legend (R reserves the same margin)."""
    figure = spec["figure"]
    right_fraction = figure["label_margin_pt"] / (figure["width_in"] * 72)
    fig.get_layout_engine().set(rect=(0, bottom_fraction, 1 - right_fraction, 1 - bottom_fraction))


def add_caption(fig, text: str, spec: dict, width: int = 150) -> None:
    """Caption in the bottom strip kept free by reserve_label_margin, at
    ggplot2's caption size (0.8 x base), wrapped to two lines at most."""
    fig.text(0.01, 0.01, textwrap.fill(text, width), ha="left", va="bottom",
             color=spec["colors"]["text_secondary"], fontsize=spec["figure"]["base_font_size"] * 0.8)


def save_figure(fig, file_stem: str, spec: dict) -> Path:
    """Save as figures/py/<file_stem>.png at the spec's dpi and close it.
    No bbox_inches="tight", which would change the pixel size."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / f"{file_stem}.png"
    fig.savefig(path, dpi=spec["figure"]["dpi"])
    plt.close(fig)
    return path
