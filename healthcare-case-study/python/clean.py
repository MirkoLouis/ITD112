"""T08: clean the frozen WDI snapshot into the four processed files.

Reads data/raw/wdi_<raw_snapshot>.csv and wdi_countries_<raw_snapshot>.csv
(raw_snapshot is set in config/indicators.yaml) and writes:

    panel_all.csv       all economies by year (ITD105 model)
    panel_eap.csv       East Asia and Pacific countries by year (line plot)
    xsec_eap.csv        one row per EAP country, latest value 2019-2023 and
                        the year used, per indicator (scatterplot, heatmap)
    cluster_matrix.csv  EAP countries with every indicator, z-scored
                        (cluster map)

R/02_clean.R implements the same rules and must produce byte-identical
files; python/check_clean_match.py verifies that. Both therefore share
one output format: numbers as "%.6f", years as integers, missing values
empty, rows sorted by iso3 then year, LF line endings.

Run from healthcare-case-study/:
    .venv/bin/python python/clean.py [--out DIR]
"""

import argparse
import csv
import math
import sys
from pathlib import Path

import pandas as pd

from wdi_common import POPULATION_CODE, PROJECT_DIR, active_indicators, load_config

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
ID_COLUMNS = ["iso3", "country", "region", "income_group"]


def load_snapshot(config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The raw country-year table and the country metadata of the
    snapshot named in the config."""
    date = config.get("raw_snapshot")
    # The snapshot must be named explicitly, never picked as "the newest"
    if not date:
        raise ValueError("config/indicators.yaml has no raw_snapshot date")
    raw = pd.read_csv(RAW_DIR / f"wdi_{date}.csv", keep_default_na=False, na_values=[""])
    countries = pd.read_csv(RAW_DIR / f"wdi_countries_{date}.csv", keep_default_na=False)
    return raw, countries


def select_eap(countries: pd.DataFrame, raw: pd.DataFrame, region_name: str,
               threshold: float, focus: str) -> list[str]:
    """Economies in the region whose latest population is above the
    threshold, plus the focus country, sorted by iso3 (same rule as T02)."""
    population = raw.dropna(subset=[POPULATION_CODE]).sort_values("year")
    latest = population.groupby("iso3")[POPULATION_CODE].last()
    in_region = countries.loc[countries["region"] == region_name, "iso3"]
    selected = {iso3 for iso3 in in_region if latest.get(iso3, 0) > threshold}
    selected.add(focus)
    return sorted(selected)


def build_panel(raw: pd.DataFrame, countries: pd.DataFrame, indicators: list[dict],
                log10_names: list[str]) -> pd.DataFrame:
    """Country-year panel with short indicator names, metadata and log10
    columns, sorted by iso3 then year."""
    renames = {indicator["wdi_code"]: indicator["short_name"] for indicator in indicators}
    names = list(renames.values())
    panel = raw.rename(columns=renames)[["iso3", "year"] + names]
    panel = panel.merge(countries[ID_COLUMNS], on="iso3", how="left")
    panel = add_log10(panel, log10_names)
    columns = ID_COLUMNS + ["year"] + names + [f"{name}_log10" for name in log10_names]
    return panel[columns].sort_values(["iso3", "year"], ignore_index=True)


def add_log10(frame: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """Add <name>_log10 for each name (cleaning rule 3). C log10 via
    math.log10, as R's log10 uses; missing or non-positive stays empty."""
    frame = frame.copy()
    # One log column per listed indicator
    for name in names:
        frame[f"{name}_log10"] = [math.log10(value) if value == value and value > 0 else math.nan
                                  for value in frame[name]]
    return frame


def latest_values(panel: pd.DataFrame, names: list[str], start: int, end: int) -> pd.DataFrame:
    """One row per country: each indicator's value from the newest year in
    [start, end] that has one, and that year in <name>_year."""
    window = panel[panel["year"].between(start, end)]
    rows = []
    # Countries in iso3 order; each indicator picks its own latest year
    for iso3, group in window.groupby("iso3", sort=True):
        row = group.iloc[0][ID_COLUMNS].to_dict()
        for name in names:
            present = group.dropna(subset=[name])
            # No value in the window: leave the value and its year empty
            if present.empty:
                row[name], row[f"{name}_year"] = math.nan, pd.NA
                continue
            newest = present.loc[present["year"].idxmax()]
            row[name], row[f"{name}_year"] = newest[name], int(newest["year"])
        rows.append(row)
    columns = ID_COLUMNS + [column for name in names for column in (name, f"{name}_year")]
    return pd.DataFrame(rows, columns=columns)


def zscore(values: list[float]) -> list[float]:
    """(x - mean) / sd with the sample sd (n - 1), using exactly rounded
    sums (math.fsum) so the result matches R's extended-precision sum()."""
    count = len(values)
    mean = math.fsum(values) / count
    sd = math.sqrt(math.fsum((value - mean) ** 2 for value in values) / (count - 1))
    return [(value - mean) / sd for value in values]


def cluster_matrix(xsec: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Countries with every feature present, each feature z-scored."""
    complete = xsec.dropna(subset=features).reset_index(drop=True)
    matrix = complete[ID_COLUMNS].copy()
    # Each feature is standardized on its own column
    for feature in features:
        matrix[feature] = zscore(complete[feature].astype(float).tolist())
    return matrix


def format_value(value) -> str:
    """A number as "%.6f" (what R's sprintf writes), missing as empty."""
    # NaN is the only value not equal to itself
    if value is None or value is pd.NA or value != value:
        return ""
    return f"{value:.6f}"


def format_cell(value, integer: bool) -> str:
    """Text for one cell: integers plain, other numbers "%.6f", text as is."""
    # Missing values of any kind become empty cells
    if value is None or value is pd.NA or (isinstance(value, float) and value != value):
        return ""
    if integer:
        return str(int(value))
    if isinstance(value, str):
        return value
    return format_value(float(value))


def write_frame(frame: pd.DataFrame, path: Path, integer_columns: list[str]) -> None:
    """Write a frame in the shared byte-exact format (UTF-8, LF, minimal quoting)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(frame.columns)
        # Format row by row so every cell follows the same rules
        for row in frame.itertuples(index=False):
            writer.writerow([format_cell(value, column in integer_columns)
                             for column, value in zip(frame.columns, row)])


def run(out_dir: Path) -> dict:
    """Build and write the four processed files; returns their row counts."""
    config = load_config()
    raw, countries = load_snapshot(config)
    indicators = active_indicators(config)
    names = [indicator["short_name"] for indicator in indicators]
    log10_names = config["log10_columns"]
    start, end = config["latest_window"]

    panel_all = build_panel(raw, countries, indicators, log10_names)
    eap = select_eap(countries, raw, config["region_name"],
                     config["population_threshold"], config["focus_country"])
    panel_eap = panel_all[panel_all["iso3"].isin(eap)].reset_index(drop=True)
    xsec = add_log10(latest_values(panel_eap, names, start, end), log10_names)
    features = [f"{name}_log10" if name in log10_names else name for name in names]
    matrix = cluster_matrix(xsec, features)

    year_columns = ["year"] + [f"{name}_year" for name in names]
    outputs = {"panel_all.csv": panel_all, "panel_eap.csv": panel_eap,
               "xsec_eap.csv": xsec, "cluster_matrix.csv": matrix}
    # Same writer for all four files
    for file_name, frame in outputs.items():
        write_frame(frame, out_dir / file_name, year_columns)
    return {file_name: len(frame) for file_name, frame in outputs.items()}


def main() -> int:
    """Command line: write the processed files to data/processed or --out."""
    parser = argparse.ArgumentParser(description="Clean the WDI snapshot (T08).")
    parser.add_argument("--out", type=Path, default=PROCESSED_DIR, help="output folder")
    arguments = parser.parse_args()
    counts = run(arguments.out.resolve())
    # One line per file with its row count
    for file_name, count in counts.items():
        print(f"{file_name}: {count} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
