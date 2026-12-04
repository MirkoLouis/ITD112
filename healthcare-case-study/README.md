# Visualization of Healthcare System Indicators and Health Outcomes: The Philippines in Comparison with East Asia and Pacific Economies, 2000 to 2023

ITD112 Final Project, also submitted as the ITD105 final requirement ([MirkoLouis/ITD105](https://github.com/MirkoLouis/ITD105)).

> **Status:** the raw WDI snapshot (`data/raw/wdi_2026-12-03.csv`) and the four cleaned files in `data/processed/` (`panel_all.csv`, `panel_eap.csv`, `xsec_eap.csv`, `cluster_matrix.csv`) contain real data. The charts, model and dashboard content are still to come.

## Data Source

World Bank, **World Development Indicators (WDI)**, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Indicator codes and coverage are listed in [`docs/data_dictionary.csv`](docs/data_dictionary.csv).

## Layout

```
healthcare-case-study/
├── run.py                  one-command setup and start (python run.py setup | start)
├── config/plot_spec.yaml   shared palettes, figure size, chart labels, clustering
├── data/raw/               raw WDI pulls (tracked)
├── data/processed/         analysis-ready CSVs (T08 cleaning output)
├── R/                      R scripts (ggplot2, pheatmap)
├── python/                 Python scripts; python/viz/ for Seaborn figures
├── model/                  predictive model (scikit-learn, SHAP)
├── figures/r, figures/py   NN_name.png per chart (01_scatter, 02_line, 03_heatmap, 04_clustermap)
├── figures/model           model and SHAP figures
├── app/                    Streamlit app: Home.py router, navigation.py (page list), pages/, content/
├── paper/                  final paper
└── docs/                   data dictionary, cleaning and contribution logs
```

## Quick Start

**Prerequisites:** [Python](https://www.python.org/downloads/) 3.10 or newer, and [R](https://cran.r-project.org/) if you will run the R scripts. On Windows, tick "Add python.exe to PATH" when installing Python. R does not need to be on PATH.

From this folder (`healthcare-case-study/`), on Windows, macOS or Linux:

```
python run.py setup
python run.py start
```

On macOS/Linux, use `python3` if `python` is not found. On Windows, `py` also works.

- **`setup`** creates `.venv/` and installs `python/requirements.txt` and `app/requirements.txt` into it. It then restores the R packages pinned in `renv.lock` (WDI, dplyr, tidyr, readr, ggplot2, pheatmap, yaml) with `renv::restore()`. Without R it prints a warning and sets up Python only. You can rerun it safely, for example after a requirements file changes.
- **`start`** runs the Streamlit app at http://localhost:8501. Stop it with Ctrl+C. Any extra arguments go to Streamlit, e.g. `python run.py start --server.port 8600`.

You don't need to activate `.venv` to use these two commands. Activate it only to run the Python scripts by hand (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS/Linux).

## Run Order

1. **Raw snapshot** (already done; repeat only if the group agrees on a new download). With `.venv` active:

   ```
   python python/fetch.py
   Rscript R/01_fetch.R
   ```

   `fetch.py` downloads the frozen indicator list from `config/indicators.yaml` for all 217 WDI economies, 2000 to 2023, and writes `data/raw/wdi_<date>.csv`, `data/raw/wdi_countries_<date>.csv` and a manifest with checksums. It never overwrites an existing snapshot. `01_fetch.R` downloads the same data with the WDI package and exits with an error unless it matches the snapshot. Both languages clean from this one snapshot.
2. **Cleaning** (done; rerun after changing either cleaning script):

   ```
   python python/clean.py
   Rscript R/02_clean.R
   python python/check_clean_match.py
   ```

   Both scripts read the snapshot named by `raw_snapshot` in `config/indicators.yaml` and write the same four files to `data/processed/`. `check_clean_match.py` runs both into temporary folders and exits with an error unless R, Python and the committed files are byte-identical. `docs/cleaning_log.md` lists every step.
3. **Charts:** R scripts in `R/` draw `figures/r/`, and Python scripts in `python/` draw the same charts into `figures/py/`, both from the processed files and `config/plot_spec.yaml`.
4. **Model** in `model/`: train, evaluate and explain, writing to `figures/model/`.
5. **Streamlit**:

   ```
   python run.py start
   ```

   Pages 4 to 7 show `figures/r/NN_name.png` and `figures/py/NN_name.png` side by side, with a placeholder for any figure not generated yet.

## Deployment

Streamlit Community Cloud, main file path `healthcare-case-study/app/Home.py` (dependencies from `app/requirements.txt`).
