"""Shared helpers for the World Bank WDI scripts (T02 coverage check,
T07 fetch): project paths, the indicator config, World Bank API calls and
CSV writing. Keeping them here means every script reads the same
indicator list and talks to the API the same way.

The wbgapi imports sit inside the functions so unit tests can import this
module without network access.
"""

import csv
from pathlib import Path

import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_DIR / "config" / "indicators.yaml"
POPULATION_CODE = "SP.POP.TOTL"
LONG_COLUMNS = ["economy", "series", "year", "value"]


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read the indicator config and check the keys the scripts rely on."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    required = {"years", "latest_window", "coverage_threshold_pct",
                "population_threshold", "focus_country", "indicators",
                "region_name", "raw_snapshot", "log10_columns"}
    missing_keys = required - config.keys()
    # Fail early with a clear message instead of a KeyError later
    if missing_keys:
        raise ValueError(f"{path.name} is missing keys: {sorted(missing_keys)}")
    validate_indicators(config["indicators"])
    return config


def validate_indicators(indicators: list[dict]) -> None:
    """Each indicator must have exactly the expected fields. An unquoted
    comma in a YAML flow mapping ("per 1,000") silently splits a value
    into an extra key, so extra keys are an error, not ignored."""
    required = {"group", "short_name", "wdi_code", "unit"}
    optional = {"dropped"}  # reason the indicator left the frozen list
    # Report the first malformed entry with what is wrong with it
    for indicator in indicators:
        keys = set(indicator)
        if not required <= keys or keys - required - optional:
            raise ValueError(f"Indicator entry has keys {sorted(keys)}, expected "
                             f"{sorted(required)} plus optional {sorted(optional)}: {indicator}")


def active_indicators(config: dict) -> list[dict]:
    """Indicators in the frozen list, i.e. not marked as dropped."""
    return [indicator for indicator in config["indicators"] if not indicator.get("dropped")]


def study_years(config: dict) -> list[int]:
    """Every year of the study period, first and last included."""
    first_year, last_year = config["years"]
    return list(range(first_year, last_year + 1))


def fetch_long(codes: list[str], economies, years: list[int]) -> pd.DataFrame:
    """Download series as a long economy/series/year/value frame."""
    import wbgapi as wb

    rows = [(row["economy"], row["series"], row["time"], row["value"])
            for row in wb.data.fetch(codes, economies, time=years, numericTimeKeys=True)]
    return pd.DataFrame(rows, columns=LONG_COLUMNS)


def fetch_series_names(codes: list[str]) -> dict:
    """Official WDI series names, used as descriptions."""
    import wbgapi as wb

    return {code: wb.series.get(code)["value"] for code in codes}


def fetch_economies() -> list[dict]:
    """All WDI economies with their region, income level and aggregate flag."""
    import wbgapi as wb

    return list(wb.economy.list())


def fetch_region_names() -> dict:
    """Map World Bank region codes (e.g. EAS) to their names."""
    import wbgapi as wb

    return {region["code"]: region["name"] for region in wb.region.list()}


def fetch_income_names() -> dict:
    """Map World Bank income level codes (e.g. UMC) to their names."""
    import wbgapi as wb

    return {income["id"]: income["value"] for income in wb.income.list()}


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    """Write rows under a header, creating the folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        # LF line endings, like every other text file in the repo
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
