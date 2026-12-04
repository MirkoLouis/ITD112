"""Tables for dashboard pages 1 (Dataset) and 2 (Preparation), read or
computed from the files on disk so the pages never restate numbers by
hand. Every path is a fixed project file; nothing comes from user input."""

import json
from pathlib import Path

import pandas as pd
import yaml

from figure_compare import PROJECT_DIR

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
DOCS_DIR = PROJECT_DIR / "docs"
CONFIG_PATH = PROJECT_DIR / "config" / "indicators.yaml"
PROCESSED_FILES = {
    "panel_all.csv": "All WDI economies by year: the ITD105 model data",
    "panel_eap.csv": "East Asia and Pacific economies by year: the line plot",
    "xsec_eap.csv": "One row per economy, latest value 2019 to 2023 and its year: scatterplot, heatmap, EDA",
    "cluster_matrix.csv": "Economies with every indicator, z-scored: the cluster map",
}


def project_config() -> dict:
    """config/indicators.yaml: the snapshot date, thresholds and indicator
    list the cleaning scripts used, so the pages state the same rules."""
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def snapshot_files(config: dict) -> dict[str, Path]:
    """The raw files of the snapshot named by raw_snapshot in the config
    (the one the cleaning scripts read), never just the newest one."""
    date = config["raw_snapshot"]
    return {"snapshot": RAW_DIR / f"wdi_{date}.csv", "countries": RAW_DIR / f"wdi_countries_{date}.csv",
            "manifest": RAW_DIR / f"wdi_{date}.manifest.json"}


def manifest(config: dict) -> dict:
    """The configured snapshot's manifest (retrieval time, versions,
    checksums), with its data file's name added."""
    files = snapshot_files(config)
    return json.loads(files["manifest"].read_text(encoding="utf-8")) | {"file": files["snapshot"].name}


def dataset_description(config: dict) -> pd.DataFrame:
    """One-table summary of the dataset: source, licence, access,
    snapshot, period, records, variables, region filter and why these
    indicators."""
    snapshot = manifest(config)
    panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")
    indicators = [indicator for indicator in config["indicators"] if not indicator.get("dropped")]
    groups = list(dict.fromkeys(indicator["group"] for indicator in indicators))
    first, last = config["years"]
    rows = [
        ("Source", "World Bank, World Development Indicators (WDI)"),
        ("Licence", "CC BY 4.0"),
        ("Access", f"World Bank API via wbgapi {snapshot['wbgapi_version']} (Python); the WDI R package "
                   f"{snapshot['r_wdi_version_pinned']} returned identical data"),
        ("Snapshot", f"data/raw/{snapshot['file']}, retrieved {snapshot['retrieved_utc'][:10]}"),
        ("Period", f"{first} to {last}, yearly"),
        ("Records", f"{snapshot['rows']:,} country-years ({snapshot['economies']} economies) for the model; "
                    f"{len(panel):,} ({panel['iso3'].nunique()} economies) for the charts"),
        ("Variables", f"{len(indicators)} indicators in {len(groups)} groups ({', '.join(groups).lower()}), "
                      "plus population to select economies"),
        ("Region filter", f"World Bank region \"{config['region_name']}\", latest population {first} to {last} "
                          f"above {config['population_threshold']:,}, plus the focus country "
                          f"({config['focus_country']})"),
        ("Why these indicators", "Health outcomes alongside the system inputs that may explain them (financing, "
                                 "workforce, services) and the determinants that confound them (water, "
                                 "sanitation, income), all available for the region and period"),
    ]
    return pd.DataFrame(rows, columns=["item", "description"])


def processed_summary() -> pd.DataFrame:
    """Rows and columns of each processed file, with its purpose."""
    rows = []
    # One line per processed file
    for name, purpose in PROCESSED_FILES.items():
        frame = pd.read_csv(PROCESSED_DIR / name)
        rows.append({"file": f"data/processed/{name}", "rows": len(frame), "columns": frame.shape[1],
                     "used for": purpose})
    return pd.DataFrame(rows)


def economies() -> pd.DataFrame:
    """The 19 East Asia and Pacific economies with their income group,
    and whether each is in the cluster map."""
    xsec = pd.read_csv(PROCESSED_DIR / "xsec_eap.csv")
    clustered = set(pd.read_csv(PROCESSED_DIR / "cluster_matrix.csv")["iso3"])
    table = xsec[["iso3", "country", "income_group"]].copy()
    table["in cluster map"] = table["iso3"].isin(clustered).map({True: "yes", False: "no (missing data)"})
    return table


def data_dictionary() -> pd.DataFrame:
    """The 13 indicators: short name, WDI code, description, unit and
    2019-2023 coverage across the 19 economies."""
    return pd.read_csv(DOCS_DIR / "data_dictionary.csv")


def coverage_decisions() -> pd.DataFrame:
    """Every candidate indicator with its coverage, whether it was kept,
    and the economies without a value (T02's 80% rule)."""
    report = pd.read_csv(DOCS_DIR / "coverage_report.csv", keep_default_na=False)
    return report[["short_name", "wdi_code", "coverage_pct", "keep", "missing_countries"]]


def missing_by_economy() -> pd.DataFrame:
    """Missing years (of 24) per economy and indicator in panel_eap.csv,
    economies as rows; the basis of page 2's missing-data summary."""
    panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")
    indicators = list(data_dictionary()["short_name"])
    return panel.groupby("country")[indicators].agg(lambda values: int(values.isna().sum()))


def cleaning_log() -> str:
    """docs/cleaning_log.md without its top-level heading (the page has
    its own title), with its section headings demoted two levels so they
    nest under the page's "Cleaning steps performed" subheader (an h3) instead of
    showing as larger h2 headings that make the section look empty."""
    text = (DOCS_DIR / "cleaning_log.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    # Drop a leading "# ..." title line and the blank line after it
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    # "## Raw Download" -> "#### Raw Download"; other lines unchanged
    lines = ["##" + line if line.startswith("#") else line for line in lines]
    return "\n".join(lines).strip()


def download_files(config: dict) -> list[tuple[str, Path]]:
    """(label, path) for every file offered for download: the configured
    snapshot, its countries file and manifest, and the processed files."""
    raw = [(f"data/raw/{path.name}", path) for path in snapshot_files(config).values()]
    return raw + [(f"data/processed/{name}", PROCESSED_DIR / name) for name in PROCESSED_FILES]


def required_files(config: dict) -> list[Path]:
    """Every file pages 1 and 2 read, for the missing-file guard."""
    files = [CONFIG_PATH, DOCS_DIR / "data_dictionary.csv", DOCS_DIR / "coverage_report.csv",
             DOCS_DIR / "cleaning_log.md", *snapshot_files(config).values()]
    return files + [PROCESSED_DIR / name for name in PROCESSED_FILES]
