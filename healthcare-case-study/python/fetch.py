"""T07: download the World Bank WDI data and freeze it as the raw snapshot.

Downloads every indicator in the frozen list (config/indicators.yaml,
dropped entries skipped) plus population, for all non-aggregate WDI
economies over the study years, and writes:

    data/raw/wdi_<date>.csv                one row per country-year (wide)
    data/raw/wdi_countries_<date>.csv      region and income group per country
    data/raw/wdi_<date>.manifest.json      source, retrieval time, checksums

This snapshot is the only raw input of the T08 cleaning scripts in both
R and Python. It is never edited; an existing snapshot for the same date
is not overwritten unless --force is given. R/01_fetch.R re-downloads the
same data with the WDI package and verifies it against this snapshot.

Run from healthcare-case-study/:
    .venv/bin/python python/fetch.py [--force]
"""

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path

import pandas as pd

from wdi_common import (POPULATION_CODE, PROJECT_DIR, active_indicators, fetch_economies,
                        fetch_income_names, fetch_long, fetch_region_names,
                        load_config, study_years)

RAW_DIR = PROJECT_DIR / "data" / "raw"
RENV_LOCK = PROJECT_DIR / "renv.lock"
SOURCE = "World Bank, World Development Indicators (CC BY 4.0), via wbgapi"


def renv_package_version(lock_path: Path, package: str) -> str | None:
    """Version of an R package pinned in renv.lock, or None if the lock
    file or the package is missing. Recorded so the manifest names the
    WDI package version R/01_fetch.R verifies with."""
    # No lock file: the R side is not set up in this checkout
    if not lock_path.is_file():
        return None
    packages = json.loads(lock_path.read_text(encoding="utf-8")).get("Packages", {})
    return packages.get(package, {}).get("Version")


def countries_frame(economies: list[dict], region_names: dict, income_names: dict) -> pd.DataFrame:
    """iso3, country, region and income group for every real economy
    (regional and income aggregates removed), sorted by iso3."""
    rows = []
    # Keep only economies; aggregates such as "East Asia & Pacific" are not countries
    for economy in economies:
        if economy["aggregate"]:
            continue
        # The API pads some names with spaces ("Latin America & Caribbean ")
        rows.append([economy["id"], economy["value"].strip(),
                     region_names.get(economy["region"], economy["region"]).strip(),
                     income_names.get(economy["incomeLevel"], economy["incomeLevel"]).strip()])
    frame = pd.DataFrame(rows, columns=["iso3", "country", "region", "income_group"])
    return frame.sort_values("iso3", ignore_index=True)


def to_wide(long: pd.DataFrame, countries: pd.DataFrame, years: list[int],
            codes: list[str]) -> pd.DataFrame:
    """One row per country-year for every listed country and year (a full
    grid, so missing data stays visible as empty cells), one column per
    code in the given order."""
    listed = long[long["economy"].isin(countries["iso3"])]
    values = listed.pivot_table(index=["economy", "year"], columns="series",
                                values="value", aggfunc="first")
    grid = pd.MultiIndex.from_product([countries["iso3"], years], names=["economy", "year"])
    values = values.reindex(index=grid, columns=codes)
    wide = values.reset_index().rename(columns={"economy": "iso3"})
    wide = wide.merge(countries[["iso3", "country"]], on="iso3", how="left")
    wide.columns.name = None
    return wide[["iso3", "country", "year"] + codes]


def snapshot_paths(raw_dir: Path, date: str) -> dict:
    """Paths of the three snapshot files for a download date (YYYY-MM-DD)."""
    return {
        "data": raw_dir / f"wdi_{date}.csv",
        "countries": raw_dir / f"wdi_countries_{date}.csv",
        "manifest": raw_dir / f"wdi_{date}.manifest.json",
    }


def ensure_new(paths: dict, force: bool) -> None:
    """Refuse to overwrite a snapshot: raw data is never edited."""
    existing = [path.name for path in paths.values() if path.exists()]
    # Overwriting is allowed only when explicitly forced
    if existing and not force:
        raise FileExistsError(f"Snapshot already exists: {', '.join(existing)}. "
                              "Raw data is never edited; use --force only to redo today's download.")


def sha256(path: Path) -> str:
    """SHA-256 checksum of a file, recorded in the manifest."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_frame(frame: pd.DataFrame, path: Path) -> None:
    """Write a CSV with LF endings; missing values become empty cells."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, lineterminator="\n")


def main() -> int:
    """Download, reshape and freeze the WDI snapshot."""
    parser = argparse.ArgumentParser(description="Freeze the raw WDI snapshot (T07).")
    parser.add_argument("--force", action="store_true", help="overwrite today's snapshot")
    arguments = parser.parse_args()

    config = load_config()
    retrieved = dt.datetime.now(dt.timezone.utc)
    paths = snapshot_paths(RAW_DIR, retrieved.date().isoformat())
    try:
        ensure_new(paths, arguments.force)
    except FileExistsError as error:
        # Clear message instead of a traceback; exit code 1 for scripts
        print(error)
        return 1

    indicator_codes = [indicator["wdi_code"] for indicator in active_indicators(config)]
    codes = indicator_codes + [POPULATION_CODE]
    years = study_years(config)

    countries = countries_frame(fetch_economies(), fetch_region_names(), fetch_income_names())
    long = fetch_long(codes, countries["iso3"].tolist(), years)
    wide = to_wide(long, countries, years, codes)

    write_frame(wide, paths["data"])
    write_frame(countries, paths["countries"])
    manifest = {
        "source": SOURCE,
        "retrieved_utc": retrieved.isoformat(timespec="seconds"),
        "wbgapi_version": importlib.metadata.version("wbgapi"),
        "r_wdi_version_pinned": renv_package_version(RENV_LOCK, "WDI"),
        "years": [years[0], years[-1]],
        "indicator_codes": indicator_codes,
        "auxiliary_codes": [POPULATION_CODE],
        "economies": len(countries),
        "rows": len(wide),
        "files": {path.name: sha256(path) for key, path in paths.items() if key != "manifest"},
    }
    paths["manifest"].write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    missing = int(wide[codes].isna().sum().sum())
    print(f"Wrote {paths['data'].relative_to(PROJECT_DIR)}: {len(wide)} rows "
          f"({len(countries)} economies x {len(years)} years), {len(codes)} series, "
          f"{missing} empty cells")
    print(f"Wrote {paths['countries'].relative_to(PROJECT_DIR)} and "
          f"{paths['manifest'].relative_to(PROJECT_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
