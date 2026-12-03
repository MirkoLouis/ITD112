"""T02: check World Bank WDI coverage for the candidate indicators.

Selects East Asia and Pacific economies with a population above the
threshold (plus the focus country), downloads the indicators listed in
config/indicators.yaml for the study years, and writes:

    docs/data_dictionary.csv  one row per indicator, coverage_pct included
    docs/coverage_report.csv  window coverage, keep flag, missing
                              countries and coverage for every year

coverage_pct is the share of selected countries with at least one value
in the latest window (cleaning rule 2); an indicator is kept when it
reaches the coverage threshold. No raw values are saved: freezing the
raw snapshot is task T07.

Run from healthcare-case-study/:
    .venv/bin/python python/check_coverage.py
"""

import csv
import sys
from pathlib import Path

import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_DIR / "config" / "indicators.yaml"
DICTIONARY_PATH = PROJECT_DIR / "docs" / "data_dictionary.csv"
REPORT_PATH = PROJECT_DIR / "docs" / "coverage_report.csv"
POPULATION_CODE = "SP.POP.TOTL"
REGION_CODE = "EAS"  # World Bank region code for East Asia and Pacific
LONG_COLUMNS = ["economy", "series", "year", "value"]


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read the indicator config and check the keys the script relies on."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    required = {"years", "latest_window", "coverage_threshold_pct",
                "population_threshold", "focus_country", "indicators"}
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


def present_values(frame: pd.DataFrame) -> pd.DataFrame:
    """Rows of the long frame that hold an actual value."""
    return frame[frame["value"].notna()]


def latest_population(frame: pd.DataFrame) -> dict:
    """Map each economy to its population in the newest year with a value."""
    values = present_values(frame).sort_values("year")
    newest = values.groupby("economy").tail(1)
    return dict(zip(newest["economy"], newest["value"]))


def select_countries(economies: list[dict], population: dict,
                     threshold: float, focus: str) -> list[str]:
    """Non-aggregate economies in the region above the population
    threshold, plus the focus country, sorted by ISO3 code."""
    selected = set()
    # Keep regional members whose population is known and above the bar
    for economy in economies:
        if economy["aggregate"] or economy["region"] != REGION_CODE:
            continue
        if population.get(economy["id"], 0) > threshold:
            selected.add(economy["id"])
    selected.add(focus)
    return sorted(selected)


def window_coverage(frame: pd.DataFrame, countries: list[str], codes: list[str],
                    start: int, end: int) -> dict:
    """For each code: how many selected countries have any value in
    [start, end], that share in %, and which countries have none."""
    in_window = present_values(frame)
    in_window = in_window[in_window["year"].between(start, end)
                          & in_window["economy"].isin(countries)]
    result = {}
    # Coverage per indicator; a code with no rows counts as fully missing
    for code in codes:
        have = set(in_window.loc[in_window["series"] == code, "economy"])
        result[code] = {
            "countries_with_value": len(have),
            "coverage_pct": percent(len(have), len(countries)),
            "missing": sorted(set(countries) - have),
        }
    return result


def yearly_coverage(frame: pd.DataFrame, countries: list[str], codes: list[str],
                    years: list[int]) -> dict:
    """For each code and year: % of selected countries with a value."""
    values = present_values(frame)
    values = values[values["economy"].isin(countries)]
    counts = values.groupby(["series", "year"])["economy"].nunique()
    result = {}
    # Fill every requested year, using 0 where no country has a value
    for code in codes:
        result[code] = {year: percent(int(counts.get((code, year), 0)), len(countries))
                        for year in years}
    return result


def percent(part: int, whole: int) -> float:
    """part / whole as a percentage rounded to one decimal."""
    return round(100 * part / whole, 1) if whole else 0.0


def is_kept(countries_with_value: int, countries_total: int, threshold_pct: float) -> bool:
    """Cleaning rule 2: keep an indicator that reaches the threshold.
    Compares the exact ratio, not the rounded percentage, so 79.98%
    is not rounded up into the threshold."""
    # No countries selected means nothing can be covered
    if countries_total == 0:
        return False
    return countries_with_value * 100 >= threshold_pct * countries_total


def fetch_long(codes: list[str], economies, years: list[int]) -> pd.DataFrame:
    """Download series as a long economy/series/year/value frame."""
    import wbgapi as wb  # imported here so the tests run without it

    rows = [(row["economy"], row["series"], row["time"], row["value"])
            for row in wb.data.fetch(codes, economies, time=years, numericTimeKeys=True)]
    return pd.DataFrame(rows, columns=LONG_COLUMNS)


def fetch_series_names(codes: list[str]) -> dict:
    """Official WDI series names, used as the dictionary description."""
    import wbgapi as wb

    return {code: wb.series.get(code)["value"] for code in codes}


def fetch_economies() -> list[dict]:
    """All WDI economies with their region and aggregate flag."""
    import wbgapi as wb

    return list(wb.economy.list())


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    """Write rows under a header, creating the folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        # LF line endings, like every other text file in the repo
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def build_outputs(config: dict, names: dict, coverage: dict, by_year: dict,
                  countries: list[str], years: list[int]) -> tuple[list, list]:
    """Rows for the data dictionary and the coverage report. Every
    candidate goes in the report; dropped ones stay out of the
    dictionary, which describes the frozen indicator list."""
    threshold = config["coverage_threshold_pct"]
    dictionary_rows, report_rows = [], []
    # One report row per candidate indicator, in config order
    for indicator in config["indicators"]:
        code = indicator["wdi_code"]
        window = coverage[code]
        kept = is_kept(window["countries_with_value"], len(countries), threshold)
        report_rows.append([indicator["short_name"], code, window["countries_with_value"],
                            len(countries), window["coverage_pct"],
                            "yes" if kept else "no", " ".join(window["missing"])]
                           + [by_year[code][year] for year in years])
        # Dropped indicators are reported but not part of the dictionary
        if indicator.get("dropped"):
            continue
        dictionary_rows.append([indicator["short_name"], code, names[code],
                                indicator["unit"], window["coverage_pct"]])
    return dictionary_rows, report_rows


def main() -> int:
    """Run the coverage check end to end and print a summary."""
    config = load_config()
    first_year, last_year = config["years"]
    window_start, window_end = config["latest_window"]
    years = list(range(first_year, last_year + 1))
    codes = [indicator["wdi_code"] for indicator in config["indicators"]]

    economies = fetch_economies()
    regional = [e["id"] for e in economies
                if e["region"] == REGION_CODE and not e["aggregate"]]
    population = latest_population(fetch_long([POPULATION_CODE], regional, years))
    countries = select_countries(economies, population,
                                 config["population_threshold"], config["focus_country"])
    frame = fetch_long(codes, countries, years)

    coverage = window_coverage(frame, countries, codes, window_start, window_end)
    by_year = yearly_coverage(frame, countries, codes, years)
    dictionary_rows, report_rows = build_outputs(
        config, fetch_series_names(codes), coverage, by_year, countries, years)

    write_csv(DICTIONARY_PATH,
              ["short_name", "wdi_code", "description", "unit", "coverage_pct"],
              dictionary_rows)
    write_csv(REPORT_PATH,
              ["short_name", "wdi_code", "countries_with_value", "countries_total",
               "coverage_pct", "keep", "missing_countries"] + [f"y{year}" for year in years],
              report_rows)

    print(f"Countries ({len(countries)}): {' '.join(countries)}")
    print(f"Coverage {window_start}-{window_end}, keep at "
          f">= {config['coverage_threshold_pct']}%:")
    # One summary line per indicator, flagging the ones under the threshold
    for row in report_rows:
        flag = "" if row[5] == "yes" else "   <-- below threshold"
        print(f"  {row[0]:<12} {row[4]:>5}%  ({row[2]}/{row[3]}){flag}")
    print(f"Wrote {DICTIONARY_PATH.relative_to(PROJECT_DIR)} and "
          f"{REPORT_PATH.relative_to(PROJECT_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
