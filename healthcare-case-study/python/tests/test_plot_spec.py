"""Unit tests for python/viz/plot_spec.py (T03).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Make python/viz importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viz"))

import plot_spec  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from PIL import Image  # noqa: E402

HEX = re.compile(r"^#[0-9a-f]{6}$")


class SpecContentTests(unittest.TestCase):
    """The spec has every value the R and Python figures rely on."""

    def setUp(self):
        self.spec = plot_spec.load_spec()

    def test_colours_are_hex(self):
        colors = self.spec["colors"]
        named = [colors[key] for key in ("focus", "comparison", "context", "text",
                                         "text_secondary", "grid", "surface")]
        named += list(colors["diverging"][key] for key in ("low", "mid", "high"))
        named += colors["sequential"]
        self.assertTrue(all(HEX.match(value) for value in named), named)

    def test_four_charts_with_files_and_titles(self):
        charts = self.spec["charts"]
        self.assertEqual([charts[key]["file"] for key in ("scatter", "line", "heatmap", "clustermap")],
                         ["01_scatter", "02_line", "03_heatmap", "04_clustermap"])
        self.assertTrue(all(charts[key]["title"] for key in charts))

    def test_clustering_settings(self):
        clustering = self.spec["clustering"]
        self.assertEqual((clustering["distance"], clustering["r_method"], clustering["python_method"],
                          clustering["scaling"]), ("euclidean", "ward.D2", "ward", "none"))


class ColormapTests(unittest.TestCase):
    """Colormaps run from the spec's first to last colour."""

    def test_diverging_and_sequential_ends(self):
        spec = plot_spec.load_spec()
        diverging = plot_spec.diverging_cmap(spec)
        self.assertEqual(to_hex(diverging(0.0)), spec["colors"]["diverging"]["low"])
        self.assertEqual(to_hex(diverging(1.0)), spec["colors"]["diverging"]["high"])
        sequential = plot_spec.sequential_cmap(spec)
        self.assertEqual(to_hex(sequential(1.0)), spec["colors"]["sequential"][-1])


class SaveTests(unittest.TestCase):
    """save_figure writes exactly width x height x dpi pixels."""

    def test_pixel_size(self):
        spec = plot_spec.load_spec()
        plot_spec.apply_theme(spec)
        fig, ax = plot_spec.new_figure(spec)
        ax.plot([0, 1], [0, 1])
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(plot_spec, "FIGURES_DIR", Path(folder)):
            path = plot_spec.save_figure(fig, "size_test", spec)
            size = Image.open(path).size
        figure = spec["figure"]
        self.assertEqual(size, (figure["width_in"] * figure["dpi"], figure["height_in"] * figure["dpi"]))


if __name__ == "__main__":
    unittest.main()
