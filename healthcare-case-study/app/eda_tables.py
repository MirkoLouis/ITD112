"""EDA tables for dashboard page 3: load the docs/eda_*.csv files written
by python/eda.py and derive short, data-driven observations from them."""

import pandas as pd

from figure_compare import PROJECT_DIR

DOCS_DIR = PROJECT_DIR / "docs"
TABLE_FILES = {"descriptive": "eda_descriptive.csv", "missing": "eda_missing.csv",
               "philippines": "eda_philippines.csv"}


def load_tables() -> dict[str, pd.DataFrame] | None:
    """The three EDA tables keyed by name, or None if any is missing."""
    paths = {name: DOCS_DIR / file_name for name, file_name in TABLE_FILES.items()}
    # Not generated yet: the page shows a placeholder instead
    if not all(path.is_file() for path in paths.values()):
        return None
    return {name: pd.read_csv(path, keep_default_na=False, na_values=[""]) for name, path in paths.items()}


def panel_size(descriptive: pd.DataFrame, missing: pd.DataFrame) -> tuple[int, int, int]:
    """Economies, years and cells per indicator behind the tables
    (n + missing is the same for every indicator)."""
    economies = int((descriptive["n"] + descriptive["missing"]).iloc[0])
    cells = int(missing["total_cells"].iloc[0])
    return economies, cells // economies, cells


def widest_spread(descriptive: pd.DataFrame, count: int = 2) -> list[str]:
    """Observations on the indicators with the largest coefficient of
    variation (sd / mean) across economies."""
    ranked = descriptive.assign(cv=descriptive["sd"] / descriptive["mean"]).nlargest(count, "cv")
    return [f"{row.description}: values range from {row.min:,.2f} ({row.min_economy}) to {row.max:,.2f} "
            f"({row.max_economy}); the standard deviation is {row.cv:.0%} of the mean."
            for row in ranked.itertuples()]


def least_complete(missing: pd.DataFrame, descriptive: pd.DataFrame) -> str:
    """Observation on the indicator with the most missing country-years."""
    row = missing.loc[missing["missing_pct"].idxmax()]
    description = descriptive.set_index("indicator").loc[row["indicator"], "description"]
    return (f"{description} is the least complete series over time: {int(row['missing_cells'])} of "
            f"{int(row['total_cells'])} country-years ({row['missing_pct']:.1f}%) are missing.")


def ordinal(number: int) -> str:
    """1 -> "1st", 2 -> "2nd", 3 -> "3rd", 11 -> "11th", 22 -> "22nd"."""
    # 11th, 12th and 13th break the last-digit rule
    if 10 <= number % 100 <= 20:
        return f"{number}th"
    return f"{number}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th') }"


def rank_position(rank: int, total: int, places: int, tied_with: int = 0) -> str | None:
    """"highest", "2nd highest", "lowest", "2nd lowest" and so on for the
    top or bottom places (rank 1 = highest, ties share the best rank),
    prefixed "tied for" when other economies share the value; None for
    the middle."""
    prefix = "tied for " if tied_with else ""
    # Top places
    if rank <= places:
        return prefix + ("highest" if rank == 1 else f"{ordinal(rank)} highest")
    # A tied block's bottom place is counted from its last member
    from_bottom = total - (rank + tied_with) + 1
    # Bottom places
    if from_bottom <= places:
        return prefix + ("lowest" if from_bottom == 1 else f"{ordinal(from_bottom)} lowest")
    return None


def focus_extremes(philippines: pd.DataFrame, descriptive: pd.DataFrame, places: int = 2) -> list[str]:
    """Observations on indicators where the Philippines ranks in the top
    or bottom places by value among the economies with data."""
    merged = philippines.merge(descriptive[["indicator", "description"]], on="indicator")
    lines = []
    # One line per indicator with a top or bottom place
    for row in merged.itertuples():
        # No Philippine value: nothing to rank
        if pd.isna(row.rank_highest_first):
            continue
        total = int(row.economies)
        position = rank_position(int(row.rank_highest_first), total, places, int(row.tied_with))
        # Middle ranks are not called out
        if position is None:
            continue
        article = "" if position.startswith("tied") else "the "
        lines.append(f"{row.description}: the Philippines has {article}{position} value of {total} economies "
                     f"({row.value:,.2f} in {int(row.year)}; median of the others {row.others_median:,.2f}).")
    return lines


def study_scope() -> dict:
    """Headline numbers for the overview, computed from the processed
    files and the data dictionary so they can't drift from the data."""
    processed = PROJECT_DIR / "data" / "processed"
    panel = pd.read_csv(processed / "panel_eap.csv")
    return {"economies": panel["iso3"].nunique(),
            "cluster_economies": len(pd.read_csv(processed / "cluster_matrix.csv")),
            "first_year": int(panel["year"].min()), "last_year": int(panel["year"].max()),
            "indicators": len(pd.read_csv(DOCS_DIR / "data_dictionary.csv"))}
