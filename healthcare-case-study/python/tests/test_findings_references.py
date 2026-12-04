"""Tests for dashboard pages 10 (Findings) and 11 (References), T16 part 3:
every number in the findings is recomputed from the data, the reference
list follows the project's rules, and the software versions match the
installed environment.

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import ast
import importlib.metadata
import json
import re
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_DIR / "app"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
RESULTS_DIR = PROJECT_DIR / "model" / "results"
sys.path.insert(0, str(PROJECT_DIR / "python" / "viz"))


def content(name: str) -> str:
    """An app/content file's text."""
    return (APP_DIR / "content" / f"{name}.md").read_text(encoding="utf-8")


class FindingsFactTests(unittest.TestCase):
    """Each research question's answer, recomputed."""

    @classmethod
    def setUpClass(cls):
        cls.text = content("10_findings")
        cls.xsec = pd.read_csv(PROCESSED_DIR / "xsec_eap.csv")
        cls.panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")

    def test_question_1(self):
        points = self.xsec.dropna(subset=["che_pc", "life_exp"])
        slope, intercept = np.polyfit(np.log10(points["che_pc"]), points["life_exp"], 1)
        r = np.corrcoef(np.log10(points["che_pc"]), points["life_exp"])[0, 1]
        phl = points[points["iso3"] == "PHL"].iloc[0]
        residual = phl["life_exp"] - (intercept + slope * np.log10(phl["che_pc"]))
        u5 = self.xsec[["che_pc", "u5_mort"]].corr("spearman").iloc[0, 1]
        self.assertIn(f"rises by {slope:.1f} years for each tenfold increase in spending per person (r = {r:.2f})",
                      self.text)
        self.assertIn(f"(Spearman {u5:.2f})".replace("-", "−"), self.text)
        self.assertIn(f"spends ${phl['che_pc']:,.0f} per person and has a life expectancy of {phl['life_exp']:.1f} "
                      f"years, {-residual:.1f} years below the trend line", self.text)

    def test_question_2(self):
        phl = self.panel[self.panel["iso3"] == "PHL"].set_index("year")
        others = self.panel[self.panel["iso3"] != "PHL"].groupby("year")
        life = others["life_exp"].median()
        gap = {year: life[year] - phl.loc[year, "life_exp"] for year in (2000, 2023)}
        self.assertIn(f"Between 2000 and 2023 its life expectancy gap to the median of the other economies widened "
                      f"from {gap[2000]:.1f} to {gap[2023]:.1f} years", self.text)
        u5 = others["u5_mort"].median()
        self.assertAlmostEqual(phl.loc[2000, "u5_mort"], u5[2000], delta=0.5)  # "level with the median in 2000"
        self.assertIn(f"was {phl.loc[2023, 'u5_mort']:.1f} per 1,000 in 2023 against {u5[2023]:.1f}", self.text)
        self.assertIn(f"peaked at {phl['oop_share'].max():.1f}% in {int(phl['oop_share'].idxmax())}", self.text)
        decline = phl.loc[2011:2017, "oop_share"]
        self.assertTrue((decline.diff().dropna() < 0).all())  # falls every year from 2011 to 2017
        self.assertIn(f"fell to {decline.iloc[-1]:.1f}% by 2017, before the 2019 UHC Act", self.text)
        oop = others["oop_share"].median()
        self.assertIn(f"median of the other economies fell from {oop[2000]:.1f}% to {oop[2023]:.1f}% between 2000 "
                      "and 2023", self.text)

    def test_question_3(self):
        columns = list(pd.read_csv(PROJECT_DIR / "docs" / "data_dictionary.csv")["short_name"])
        matrix = self.xsec[columns].corr("spearman")
        lower = matrix.to_numpy()[np.tril_indices(len(columns), k=-1)]
        self.assertIn(f"{int((np.abs(lower) >= 0.7).sum())} of the {len(lower)} pairs", self.text)
        oop = matrix["oop_share"].drop("oop_share").abs().max()
        self.assertIn(f"(|ρ| ≤ {oop:.2f})", self.text)

    def test_question_4(self):
        import clustermap
        sys.path.insert(0, str(PROJECT_DIR / "model"))
        from plot_spec import load_spec
        chart, clustering = load_spec()["charts"]["clustermap"], load_spec()["clustering"]
        matrix = clustermap.feature_matrix(pd.read_csv(PROCESSED_DIR / "cluster_matrix.csv"))
        groups = clustermap.numbered_groups(matrix, clustermap.cluster_linkage(matrix, clustering), chart["groups"],
                                            chart["group_order_column"])
        self.assertEqual(groups.nunique(), 4)
        self.assertIn("cut into four groups", self.text)
        self.assertEqual(groups["PHL"], 3)
        # Group 3's profile: mortality above, spending and physicians below, out-of-pocket above average
        means = matrix[groups == 3].mean()
        self.assertTrue((means[["u5_mort", "mat_mort", "tb_inc", "ncd_mort", "oop_share"]] > 0).all())
        self.assertTrue((means[["che_pc_log10", "physicians"]] < 0).all())
        # TB and NCD mortality more than one standard deviation above the group's mean
        difference = matrix.loc["PHL"] - means
        self.assertTrue((difference[["tb_inc", "ncd_mort"]] > 1).all())
        self.assertIn("TB incidence and NCD mortality are more than one standard deviation above the group's mean",
                      self.text)
        self.assertEqual(sorted(groups.index[groups == 3]), ["IDN", "KHM", "LAO", "MMR", "PHL", "TLS", "VNM"])
        self.assertIn("belongs to Group 3 with Cambodia, Indonesia, Lao PDR, Myanmar, Timor-Leste and Viet Nam",
                      self.text)

    def test_question_5(self):
        summary = pd.read_csv(RESULTS_DIR / "model_summary.csv")
        folds = summary[summary["scheme"] == "group_kfold"].set_index("model")["mae_mean"]
        self.assertIn(f"within {folds['random_forest']:.2f} years on average, against {folds['baseline']:.2f} years",
                      self.text)
        top = pd.read_csv(RESULTS_DIR / "importance.csv").sort_values("shap_rank")["feature"].head(4).tolist()
        self.assertEqual(top, ["sanit_basic", "water_basic", "gdp_pc_ppp_log10", "che_pc_log10"])
        self.assertIn("The top 4 features by mean absolute SHAP value, the ones the model relies on most, are basic "
                      "sanitation, basic drinking water, GDP per capita and health spending per capita", self.text)
        # The 5 largest contributions and their signs
        rows = pd.read_csv(RESULTS_DIR / "shap_philippines.csv")
        largest = rows.reindex(rows["shap"].abs().sort_values(ascending=False).index).head(5).set_index("feature")
        self.assertEqual(sorted(largest.index[largest["shap"] > 0]), ["sanit_basic", "water_basic"])
        self.assertEqual(sorted(largest.index[largest["shap"] < 0]), ["che_pc_log10", "gdp_pc_ppp_log10", "physicians"])
        self.assertIn("of the 5 largest contributions by absolute value", self.text)
        phl = pd.read_csv(RESULTS_DIR / "shap_philippines_summary.csv").iloc[0]
        self.assertIn(f"(predicted {phl['prediction']:.2f}, actual {phl['actual']:.2f}, in-sample)", self.text)

    def test_conclusion(self):
        eda = pd.read_csv(PROJECT_DIR / "docs" / "eda_philippines.csv").set_index("indicator")
        row = eda.loc
        self.assertIn(f"spends ${row['che_pc', 'value']:,.0f} per person against a median of "
                      f"${row['che_pc', 'others_median']:,.0f}", self.text)
        self.assertIn(f"pays {row['oop_share', 'value']:.1f}% of health spending out of pocket against "
                      f"{row['oop_share', 'others_median']:.1f}%", self.text)
        self.assertIn(f"basic sanitation for {row['sanit_basic', 'value']:.1f}% of people against "
                      f"{row['sanit_basic', 'others_median']:.1f}%", self.text)
        self.assertIn(f"near the median ({row['water_basic', 'value']:.1f}% against "
                      f"{row['water_basic', 'others_median']:.1f}%)", self.text)
        self.assertTrue((eda.loc[["che_pc", "oop_share", "water_basic", "sanit_basic"], "year"] == 2023).all())
        # "fell further behind between 2000 and 2023": both gaps to the median widened
        phl = self.panel[self.panel["iso3"] == "PHL"].set_index("year")
        median = self.panel[self.panel["iso3"] != "PHL"].groupby("year")[["life_exp", "u5_mort"]].median()
        life_gap = median["life_exp"] - phl["life_exp"]
        u5_gap = phl["u5_mort"] - median["u5_mort"]
        self.assertGreater(life_gap[2023], life_gap[2000])
        self.assertGreater(u5_gap[2023], u5_gap[2000])
        self.assertIn("Between 2000 and 2023 it fell further behind the regional median", self.text)

    def test_questions_match_overview(self):
        # The five questions are word for word the Overview's QUESTIONS
        source = (APP_DIR / "pages" / "0_Overview.py").read_text(encoding="utf-8")
        assignment = next(node for node in ast.walk(ast.parse(source))
                          if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "QUESTIONS")
        questions = [question for question, _ in ast.literal_eval(assignment.value)]
        for number, question in enumerate(questions, start=1):
            self.assertIn(f"**{number}. {question}**", self.text)


class ReferenceTests(unittest.TestCase):
    """APA entries: alphabetical, studies from 2022 on, each with a link."""

    @staticmethod
    def entries() -> list[str]:
        """The reference list's entries (lines starting with an author)."""
        text = content("11_references").split("### Data source")[0]
        return [line for line in text.splitlines() if re.match(r"^[A-Z][a-z]+, [A-Z]\.", line)]

    def test_entries(self):
        entries = self.entries()
        self.assertEqual(len(entries), 9)
        self.assertEqual(entries, sorted(entries, key=str.lower))  # APA order by first author
        # Every study is from 2022 or later and has a DOI link
        for entry in entries:
            self.assertGreaterEqual(int(re.search(r"\((\d{4})\)", entry).group(1)), 2022, entry)
            self.assertRegex(entry, r"https://doi\.org/")

    def test_cited_both_ways(self):
        # Every listed study is cited on a page, and every citation is listed
        listed = {(entry.split(",")[0], re.search(r"\((\d{4})\)", entry).group(1)) for entry in self.entries()}
        pages = "\n".join(path.read_text(encoding="utf-8") for path in (APP_DIR / "content").glob("*.md")
                          if path.name != "11_references.md")
        # APA forms: "(Author, 2023)", "(Author et al., 2023; ...)" and "Author et al. (2023)"
        cited = set(re.findall(r"([A-Z][a-z]+)(?: et al\.)?, (\d{4})[;)]", pages))
        # Narrative form only with "et al.", so "UHC Act (2019)" is not mistaken for a citation
        cited |= set(re.findall(r"([A-Z][a-z]+) et al\. \((\d{4})\)", pages))
        self.assertEqual(listed - cited, set(), "listed but never cited")
        self.assertEqual(cited - listed, set(), "cited but not listed")


class SoftwareVersionTests(unittest.TestCase):
    """The software table matches the installed Python packages and renv.lock."""

    def test_versions(self):
        text = content("11_references")
        version = importlib.metadata.version
        # Each table row lists its packages' installed versions in order
        rows = {"| pandas, numpy, scipy | ": ("pandas", "numpy", "scipy"),
                "| matplotlib, seaborn | ": ("matplotlib", "seaborn"), "| scikit-learn | ": ("scikit-learn",),
                "| shap | ": ("shap",), "| wbgapi | ": ("wbgapi",),
                "| Streamlit, Pillow, PyYAML | ": ("streamlit", "pillow", "pyyaml")}
        for row, packages in rows.items():
            self.assertIn(row + ", ".join(version(package) for package in packages) + " |", text)
        lock = json.loads((PROJECT_DIR / "renv.lock").read_text(encoding="utf-8"))
        self.assertIn(f"| R | {lock['R']['Version']} |", text)
        r_rows = {"| ggplot2 | ": ("ggplot2",), "| pheatmap | ": ("pheatmap",),
                  "| dplyr, readr, tidyr | ": ("dplyr", "readr", "tidyr"), "| WDI (R) | ": ("WDI",),
                  "| yaml, gtable (R) | ": ("yaml", "gtable")}
        # Each R row lists the locked versions in order
        for row, packages in r_rows.items():
            self.assertIn(row + ", ".join(lock["Packages"][package]["Version"] for package in packages) + " |", text)
        self.assertIn(f"| Python | {sys.version.split()[0]} |", text)


class PageTests(unittest.TestCase):
    """Pages 10 and 11 render their text."""

    def test_pages(self):
        from streamlit.testing.v1 import AppTest
        # Each page through the router; no placeholder or error
        for page, first_line in (("pages/10_Findings.py", "### Findings by research question"),
                                 ("pages/11_References.py", "### References")):
            with self.subTest(page):
                app = AppTest.from_file(str(APP_DIR / "Home.py")).run(timeout=30)
                app.switch_page(page).run(timeout=60)
                self.assertEqual(len(app.exception), 0)
                self.assertEqual([info.value for info in app.info], [])
                self.assertTrue(any(block.value.startswith(first_line) for block in app.markdown))


if __name__ == "__main__":
    unittest.main()
