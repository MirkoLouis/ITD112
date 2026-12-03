"""T14: descriptive statistics and EDA tables for dashboard page 3.

Reads the processed files and docs/data_dictionary.csv and writes three
tables to docs/, in the same number format as the processed files:

    eda_descriptive.csv   per indicator, over the 19 East Asia and Pacific
                          economies (latest value 2019-2023): n, missing,
                          mean, sd, min, quartiles, max, and the economies
                          holding the min and the max (ties all listed)
    eda_missing.csv       per indicator, missing country-years in
                          panel_eap.csv (19 economies x 2000-2023) and the
                          economies that never report it
    eda_philippines.csv   per indicator, the Philippines' latest value, its
                          year, the median of the other economies, and its
                          rank among the economies with a value
                          and how many share its value

Statistics are on the raw values (health spending and GDP per capita in
dollars, not log10). Quartiles use linear interpolation (R type 7).

Run from healthcare-case-study/:
    .venv/bin/python python/eda.py
"""

import sys

import pandas as pd

from clean import PROCESSED_DIR, write_frame
from wdi_common import PROJECT_DIR, active_indicators, load_config

DOCS_DIR = PROJECT_DIR / "docs"


def indicator_names(config: dict) -> list[str]:
    """Short names of the active indicators, in config order."""
    return [indicator["short_name"] for indicator in active_indicators(config)]


def economies_at(values: pd.Series, target: float) -> str:
    """Every economy whose value equals target, "; "-separated (ties are
    all listed; names such as "Korea, Rep." contain commas)."""
    return "; ".join(sorted(values.index[values == target]))


def descriptive_table(xsec: pd.DataFrame, names: list[str], dictionary: pd.DataFrame) -> pd.DataFrame:
    """One row per indicator: count, missing, mean, sample sd, min,
    quartiles, max, and the economies holding the min and the max."""
    rows = []
    # Each indicator is summarized over the economies that have a value
    for name in names:
        values = xsec.set_index("country")[name].dropna()
        rows.append({
            "indicator": name, "description": dictionary.loc[name, "description"],
            "unit": dictionary.loc[name, "unit"], "n": len(values), "missing": int(xsec[name].isna().sum()),
            "mean": values.mean(), "sd": values.std(ddof=1), "min": values.min(),
            "q1": values.quantile(0.25), "median": values.median(), "q3": values.quantile(0.75),
            "max": values.max(), "min_economy": economies_at(values, values.min()), "max_economy": economies_at(values, values.max()),
        })
    return pd.DataFrame(rows)


def missing_table(panel: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """One row per indicator: missing country-years out of all cells, as a
    count and a percentage, and the economies with no value in any year."""
    total = len(panel)
    rows = []
    # Missing cells and never-reporting economies per indicator
    for name in names:
        missing = int(panel[name].isna().sum())
        reported = panel.dropna(subset=[name])["iso3"].unique()
        never = sorted(set(panel["iso3"]) - set(reported))
        rows.append({"indicator": name, "missing_cells": missing, "total_cells": total,
                     "missing_pct": 100 * missing / total, "never_reported": " ".join(never)})
    return pd.DataFrame(rows)


def focus_table(xsec: pd.DataFrame, names: list[str], focus: str) -> pd.DataFrame:
    """One row per indicator: the focus economy's latest value and year,
    the median of the other economies, the focus economy's rank by
    value (1 = highest, ties share a rank) among the economies with a
    value, and how many other economies share its value."""
    others = xsec[xsec["iso3"] != focus]
    row_of_focus = xsec.set_index("iso3").loc[focus]
    rows = []
    # Rank within the economies that report the indicator
    for name in names:
        present = xsec.dropna(subset=[name])
        value = row_of_focus[name]
        # No value for the focus economy: leave value, year and rank empty
        rank = pd.NA if pd.isna(value) else int((present[name] > value).sum()) + 1
        tied = pd.NA if pd.isna(value) else int((present[name] == value).sum()) - 1
        rows.append({"indicator": name, "value": value, "year": row_of_focus[f"{name}_year"],
                     "others_median": others[name].median(), "rank_highest_first": rank,
                     "tied_with": tied, "economies": len(present)})
    return pd.DataFrame(rows)


def main() -> int:
    """Build and write the three EDA tables."""
    # Inputs: config, data dictionary and the processed files
    config = load_config()
    names = indicator_names(config)
    dictionary = pd.read_csv(DOCS_DIR / "data_dictionary.csv").set_index("short_name")
    xsec = pd.read_csv(PROCESSED_DIR / "xsec_eap.csv")
    panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")

    # Three tables, written in the processed files' number format
    tables = {
        "eda_descriptive.csv": (descriptive_table(xsec, names, dictionary), ["n", "missing"]),
        "eda_missing.csv": (missing_table(panel, names), ["missing_cells", "total_cells"]),
        "eda_philippines.csv": (focus_table(xsec, names, config["focus_country"]),
                                ["year", "rank_highest_first", "tied_with", "economies"]),
    }
    # Write each table and report its size
    for file_name, (frame, integer_columns) in tables.items():
        write_frame(frame, DOCS_DIR / file_name, integer_columns)
        print(f"Wrote docs/{file_name}: {len(frame)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
