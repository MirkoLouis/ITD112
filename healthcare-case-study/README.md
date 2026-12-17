# Visualization of Healthcare System Indicators and Health Outcomes: The Philippines in Comparison with East Asia and Pacific Economies, 2000 to 2023

[![Live app](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://itd112-healthcare-case-study.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![R](https://img.shields.io/badge/R-4.5-276DC3?logo=r&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.67%2B-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-3.1-150458?logo=pandas&logoColor=white)
![seaborn](https://img.shields.io/badge/seaborn-0.13-4C72B0)
![ggplot2](https://img.shields.io/badge/ggplot2-4.0-276DC3)
![pheatmap](https://img.shields.io/badge/pheatmap-1.0-276DC3)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9-F7931E?logo=scikitlearn&logoColor=white)
![SHAP](https://img.shields.io/badge/SHAP-0.54-1E88E5)
![Data](https://img.shields.io/badge/data-World%20Bank%20WDI%20%28CC%20BY%204.0%29-009FDA)

**Group 2: Healthcare and Public Health Data.** ITD112 Final Project, also submitted as the ITD105 final requirement ([MirkoLouis/ITD105](https://github.com/MirkoLouis/ITD105)).

> **Status:** the data, the four charts in R and Python, the predictive model, the dashboard and the paper are complete. The dashboard is live at **[https://itd112-healthcare-case-study.streamlit.app/](https://itd112-healthcare-case-study.streamlit.app/)**, and it also runs locally with the two commands below. The paper is in [`paper/`](paper/ITD112_IT4D_CaseStudy_Group02_HealthcareIndicatorsAndOutcomes.pdf) (PDF, 41 pages).

## Screenshots

Four pages of the dashboard. All 20 page screenshots are in [`docs/screenshots/`](docs/screenshots/).

### Overview

![Overview page](docs/screenshots/00_overview.png)

### Scatterplot (R)

![Scatterplot page, R version](docs/screenshots/04_scatterplot_a.png)

### Cluster map (R)

![Cluster map page, R version](docs/screenshots/07_clustermap_a.png)

### Predictive model: the Philippines explained

![Predictive model page, the Philippines' prediction](docs/screenshots/09_model_c.png)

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
├── paper/                  final case study paper (PDF)
└── docs/                   data dictionary, cleaning and contribution logs
```

## Quick Start

**Online:** open the deployed dashboard at [https://itd112-healthcare-case-study.streamlit.app/](https://itd112-healthcare-case-study.streamlit.app/). Nothing to install.

**Locally:** the same dashboard, plus every R and Python script, runs on your own machine.

**Prerequisites:** [Python](https://www.python.org/downloads/) 3.11 or newer (the app's packages need it), and [R](https://cran.r-project.org/) if you will run the R scripts. On Windows, tick "Add python.exe to PATH" when installing Python. R does not need to be on PATH.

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
4. **Model** (ITD105) in `model/`, settings in `config/model.yaml`:

   ```
   python model/prepare.py    # model data, splits, mean baseline
   python model/train.py      # nested cross-validation of 3 models   (about 1 minute)
   python model/explain.py    # SHAP and permutation importance       (about 5 minutes)
   ```

   Results go to `model/results/` and figures to `figures/model/`. Timings are from a 12-core machine. Seeds are fixed, so rerunning with the same library versions reproduces the committed files exactly (checked with SHA-256 for `train.py` and `explain.py`); other versions may differ slightly.
5. **Streamlit**:

   ```
   python run.py start
   ```

   The dashboard reads only committed files (figures, processed data, `docs/`, `model/results/`, `app/content/`), so it never reruns R, cleaning or the model.

## Deployment

The dashboard is deployed on Streamlit Community Cloud:

**Live app: [https://itd112-healthcare-case-study.streamlit.app/](https://itd112-healthcare-case-study.streamlit.app/)**

It runs from this repository with these settings:

| Setting | Value |
|---|---|
| Repository | `MirkoLouis/ITD112` |
| Branch | `main` |
| Main file path | `healthcare-case-study/app/Home.py` |
| Dependencies | `healthcare-case-study/app/requirements.txt` (next to the main file) |
| Theme | `healthcare-case-study/app/.streamlit/config.toml` |

**Updates.** Community Cloud watches the `main` branch, so every merged pull request appears in the live app within moments. A change to `app/requirements.txt` triggers a full reinstall, which takes a few minutes longer. The Python version was chosen when the app was deployed and can only be changed by deleting and redeploying the app with the same settings.

**Before merging.** Run `python -m unittest discover -s python/tests` (with `.venv` active) and merge only if it passes; it includes a check that the app imports only what `app/requirements.txt` installs. GitHub does not enforce this: the repository has no CI workflow, and the `main` ruleset requires a pull request but no status checks.

**Local and online run the same code.** `python run.py start` serves the dashboard at http://localhost:8501 from your working copy instead of `main`; package versions can differ slightly, because the Cloud installs the newest versions within the bounds in `app/requirements.txt`.
