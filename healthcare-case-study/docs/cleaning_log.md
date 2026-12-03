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

- 2026-12-03 (T08): `python/clean.py` and `R/02_clean.R` read the
  snapshot named by `raw_snapshot` in `config/indicators.yaml`
  (2026-12-03) and kept the 13 indicators of the frozen list (`nurses`
  was dropped in T02 for 78.9% coverage). WDI codes were renamed to the
  short names in the config.
- East Asia and Pacific set: economies in the World Bank region "East
  Asia & Pacific" whose latest population in 2000 to 2023 is above
  1,000,000, plus the Philippines. Result: 19 economies (AUS CHN HKG IDN
  JPN KHM KOR LAO MMR MNG MYS NZL PHL PNG PRK SGP THA TLS VNM), the same
  set as the T02 coverage check.
- Cross-sectional file: for each country and indicator, the value of the
  newest year from 2019 to 2023 that has a value, with that year in a
  `<indicator>_year` column. All indicators use 2023 except
  `ncd_mort` (2021 for all 18 countries with a value) and `physicians`
  (2019 to 2023, mostly 2022).
- Duplicate records: none; the snapshot has exactly one row per
  country and year (5,208 rows, 5,208 unique pairs).

## Missing Values

- No values were imputed. Missing values stay empty in every file.
- `panel_eap.csv`: 493 of 5,928 indicator cells (19 countries x 24
  years x 13 indicators) are empty.
- `xsec_eap.csv`: Hong Kong SAR (HKG) has no 2019 to 2023 value for
  under-5 mortality, maternal mortality, NCD mortality, the three health
  financing indicators, physicians and DPT3. North Korea (PRK) has none
  for tuberculosis incidence, the three health financing indicators,
  physicians and GDP per capita.
- `cluster_matrix.csv`: hierarchical clustering cannot use incomplete
  rows, so HKG and PRK were left out; 17 countries remain.

## Transformations

- Log10 copies `che_pc_log10` and `gdp_pc_ppp_log10` were added to
  `panel_all.csv`, `panel_eap.csv` and `xsec_eap.csv` next to the raw
  `che_pc` and `gdp_pc_ppp` columns (cleaning rule 3); missing or
  non-positive values stay empty. `cluster_matrix.csv` uses the log10
  forms in place of the raw columns.
- `cluster_matrix.csv`: each of the 13 features (with health spending
  and GDP per capita in their log10 form) was converted to z-scores,
  (x - mean) / standard deviation, with the sample standard deviation
  (n - 1) over the 17 countries. No other scaling was applied.
- Outliers: none were removed or capped; extreme values stay in the
  data as part of the comparison.

## Outputs

- 2026-12-03 (T08): `data/processed/panel_all.csv` (5,208 rows),
  `panel_eap.csv` (456), `xsec_eap.csv` (19) and `cluster_matrix.csv`
  (17), replacing the scaffold stubs. Numbers are written with six
  decimals, years as integers, missing values empty.
- `python/check_clean_match.py` ran both cleaning scripts into temporary
  folders: all four files have identical SHA-256 checksums in R, Python
  and the committed copy (cleaning rule 5).
