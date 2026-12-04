"""Shared helpers for the Streamlit pages: project paths and the
R-vs-Python side-by-side figure view used by pages 4 to 7, and the
interpretation text under each chart (pages 4 to 8)."""

from pathlib import Path

import streamlit as st
from PIL import Image

# Paths are anchored to this file, not the working directory, so the app
# works both locally and on Streamlit Community Cloud (main file path
# healthcare-case-study/app/Home.py).
APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
FIGURES_DIR = PROJECT_DIR / "figures"
CONTENT_DIR = APP_DIR / "content"


def figure_path(language: str, figure_name: str) -> Path:
    """Return figures/<language>/<figure_name>.png, refusing any name
    that would resolve outside the figures folder."""
    base_dir = (FIGURES_DIR / language).resolve()
    candidate = (base_dir / f"{figure_name}.png").resolve()
    # Guard against path traversal through the language or figure name
    if not candidate.is_relative_to(base_dir):
        raise ValueError(f"Figure path escapes {base_dir}: {candidate}")
    return candidate


def show_figure(label: str, path: Path) -> None:
    """Show one figure under a heading, or a placeholder if it has not
    been generated yet."""
    st.subheader(label)
    # Missing figure: tell the reader which script output is expected
    if not path.is_file():
        relative = path.relative_to(PROJECT_DIR)
        st.info(f"Figure not generated yet. Expected at `{relative}`.")
        return
    st.image(Image.open(path), width="stretch")


def show_r_vs_python(figure_name: str) -> None:
    """Show the R and Python versions of a figure side by side."""
    r_column, python_column = st.columns(2)
    # Left column: R (ggplot2 / pheatmap) output
    with r_column:
        show_figure("R", figure_path("r", figure_name))
    # Right column: Python (Matplotlib / Seaborn) output
    with python_column:
        show_figure("Python", figure_path("py", figure_name))


def content_path(name: str) -> Path:
    """Return app/content/<name>.md, refusing any name that would resolve
    outside the content folder."""
    base_dir = CONTENT_DIR.resolve()
    candidate = (base_dir / f"{name}.md").resolve()
    # Guard against path traversal through the name
    if not candidate.is_relative_to(base_dir):
        raise ValueError(f"Content path escapes {base_dir}: {candidate}")
    return candidate


def show_interpretation(name: str) -> None:
    """Render the interpretation text app/content/<name>.md (written in
    T15, also the source for the paper's chapter 4), or a placeholder."""
    path = content_path(name)
    # Missing text: tell the reader which file is expected
    if not path.is_file():
        st.info(f"Interpretation not written yet. Expected at `{path.relative_to(PROJECT_DIR)}`.")
        return
    st.markdown(path.read_text(encoding="utf-8"))


def stop_if_missing(paths: list[Path]) -> None:
    """Show which required project files are missing and stop the page,
    instead of failing with a traceback."""
    missing = [path for path in paths if not path.is_file()]
    # Nothing missing: let the page continue
    if not missing:
        return
    names = ", ".join(f"`{path.relative_to(PROJECT_DIR)}`" for path in missing)
    st.error(f"Missing project files: {names}. Regenerate them with the scripts in the README.")
    st.stop()


@st.cache_data
def file_bytes(path: str) -> bytes:
    """A file's bytes, read once per file and reused across reruns (for
    download buttons)."""
    return Path(path).read_bytes()
