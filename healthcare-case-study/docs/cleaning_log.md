# Cleaning Log

## Raw Download

- 2026-12-03 (T07): `python/fetch.py` downloaded the 13 frozen indicators
  and population (`SP.POP.TOTL`) from the World Bank WDI API with wbgapi
  1.0.14 for all 217 non-aggregate economies, 2000 to 2023. Saved as
  `data/raw/wdi_2026-12-03.csv` (5,208 country-year rows, one column per
  WDI code, missing values left empty) and
  `data/raw/wdi_2026-12-03.manifest.json` (retrieval time and SHA-256
  checksums). Country names, regions and income groups are in
  `data/raw/wdi_countries_2026-12-03.csv`, with surrounding spaces in
  the API's names removed. No values were changed.
- 2026-12-03 (T07): `R/01_fetch.R` downloaded the same series with the
  WDI R package 2.8.0 and found all 5,208 country-years and all 14
  series identical to the snapshot.

## Filtering

## Missing Values

## Transformations

## Outputs
