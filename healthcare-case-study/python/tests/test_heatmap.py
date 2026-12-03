"""Unit tests for python/viz/heatmap.py (T10 chart 3).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import io
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

# Make python/ and python/viz importable without turning them into packages
PYTHON_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_DIR))
sys.path.insert(0, str(PYTHON_DIR / "viz"))

import heatmap  # noqa: E402
from plot_spec import load_spec  # noqa: E402
from wdi_common import active_indicators, load_config  # noqa: E402

PROJECT_DIR = PYTHON_DIR.parent
# R snippet: source the heatmap script's functions without running main(),
# then print the full Spearman matrix as CSV with 15 significant digits
# (eval runs only the parsed expressions of this repo's own R script, never
# outside input)
R_PARITY = '''
source(file.path("R", "wdi_common.R")); activate_renv(".")
exprs <- parse(file.path("R", "12_heatmap.R"))
for (e in exprs[-length(exprs)]) eval(e)
xsec <- readr::read_csv(file.path("data", "processed", "xsec_eap.csv"), na = "", show_col_types = FALSE)
columns <- names(yaml::read_yaml(file.path("config", "plot_spec.yaml"))[["indicator_labels"]])
write.csv(signif(spearman_matrix(xsec, columns), 15), stdout())
'''


class SpearmanTests(unittest.TestCase):
    """Correlations are ranked over the rows where both values are present."""

    def setUp(self):
        # a and b rise together except for row 4, where b is missing
        self.xsec = pd.DataFrame({
            "a": [1.0, 2.0, 3.0, 4.0, 5.0],
            "b": [10.0, 20.0, 30.0, None, 0.0],
            "c": [5.0, 4.0, 3.0, 2.0, 1.0],
        })

    def test_pairwise_ranks(self):
        matrix = heatmap.spearman_matrix(self.xsec, ["a", "b", "c"])
        # a and b over rows 0, 1, 2, 4: ranks (1, 2, 3, 4) vs (2, 3, 4, 1) -> rho = -0.2
        self.assertAlmostEqual(matrix.loc["a", "b"], -0.2)
        # a and c over all five rows: exactly reversed ranks
        self.assertAlmostEqual(matrix.loc["a", "c"], -1.0)

    def test_pair_counts(self):
        counts = heatmap.pair_counts(self.xsec, ["a", "b", "c"])
        self.assertEqual((counts.loc["a", "b"], counts.loc["a", "c"], counts.loc["b", "b"]), (4, 5, 4))


class LowerTriangleTests(unittest.TestCase):
    """Each pair is shown once, without the diagonal."""

    def test_shape_and_mask(self):
        names = ["a", "b", "c", "d"]
        matrix = pd.DataFrame(np.arange(16.0).reshape(4, 4), index=names, columns=names)
        trimmed, mask = heatmap.lower_triangle(matrix)
        self.assertEqual((list(trimmed.index), list(trimmed.columns)), (["b", "c", "d"], ["a", "b", "c"]))
        # Visible cells are exactly the 6 below-diagonal entries of the 4 x 4 matrix
        self.assertEqual(sorted(trimmed.to_numpy()[~mask]), [4.0, 8.0, 9.0, 12.0, 13.0, 14.0])


class IndicatorLabelTests(unittest.TestCase):
    """The spec's display names cover the active indicators, in config order."""

    def test_labels_match_config(self):
        names = [indicator["short_name"] for indicator in active_indicators(load_config())]
        self.assertEqual(list(load_spec()["indicator_labels"]), names)


@unittest.skipIf(shutil.which("Rscript") is None, "Rscript not installed")
class ParityTests(unittest.TestCase):
    """R's cor() and pandas give the same matrix on the real data."""

    def test_r_matches_pandas(self):
        # Argument list, no shell; run from the project folder like the scripts
        result = subprocess.run(["Rscript", "-e", R_PARITY], cwd=PROJECT_DIR, capture_output=True,
                                text=True, timeout=120, check=True)
        r_matrix = pd.read_csv(io.StringIO(result.stdout), index_col=0)
        columns = list(load_spec()["indicator_labels"])
        python_matrix = heatmap.spearman_matrix(pd.read_csv(PROJECT_DIR / "data" / "processed" / "xsec_eap.csv"),
                                                columns)
        self.assertEqual(list(r_matrix.columns), columns)
        np.testing.assert_allclose(r_matrix.to_numpy(), python_matrix.to_numpy(), rtol=0, atol=1e-9)


if __name__ == "__main__":
    unittest.main()
