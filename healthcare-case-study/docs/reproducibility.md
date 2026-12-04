# Reproducibility Check (T24)

T24 is done when all figures regenerate from the scripts. This check reruns the whole pipeline in a fresh clone and compares every output with the committed copy.

## How it was run

1. Clone the repository into an empty folder and set it up:

   ```
   git clone https://github.com/MirkoLouis/ITD112.git
   cd ITD112/healthcare-case-study
   python run.py setup
   ```

2. Rerun every step, in pipeline order, with the project's Python (`.venv/bin/python`, or `.venv\Scripts\python` on Windows):

   ```
   python python/clean.py
   Rscript R/02_clean.R
   python python/check_clean_match.py
   Rscript R/00_spec_test.R
   Rscript R/10_scatter.R
   Rscript R/11_line.R
   Rscript R/12_heatmap.R
   Rscript R/13_clustermap.R
   python python/viz/spec_test.py
   python python/viz/scatter.py
   python python/viz/line.py
   python python/viz/heatmap.py
   python python/viz/clustermap.py
   python python/eda.py
   python model/prepare.py
   python model/train.py
   python model/explain.py
   python -m unittest discover -s python/tests
   ```

3. `git status` must list no changed files: every output then came back byte for byte.

The raw download (`python/fetch.py`, `R/01_fetch.R`) is not rerun. The snapshot `data/raw/wdi_2026-12-03.csv` is frozen on purpose, because the World Bank revises WDI values, so a new download is expected to differ.

## Result, 2026-12-04

Fresh clone of `main` at commit `54ea1fd`, set up with `python run.py setup` (38 seconds, R packages from the renv cache), on Linux with Python 3.14.4 and R 4.5.2.

| Step | Result | Time |
|---|---|---|
| Cleaning (Python, R) and `check_clean_match.py` | the 4 processed files identical in R, Python and the committed copy | 4 s |
| 8 charts (R, Python) and EDA tables | identical | 15 s |
| Model data, training, explanation | identical results and model figures | 4 min 42 s |
| Test suite | 138 of 139 passed | 21 s |

Two issues were found and fixed in the same pull request as this report:

- **Stale spec test plots.** `figures/r/00_spec_test.png` and `figures/py/00_spec_test.png` were committed at T03, before later plot spec changes. The fresh clone and the working copy regenerate the same new images, so they are deterministic, just out of date. The regenerated images are now committed.
- **Unpinned Python packages.** `python/requirements.txt` listed packages without versions, so the fresh setup installed pandas 3.1.2 instead of the tested 3.1.1. The outputs still matched, but the software-version test failed, and future releases could change results. The analysis packages are now pinned to the tested versions; `app/requirements.txt` keeps its ranges for Streamlit Community Cloud.

After both fixes, a second fresh clone of the fixed branch set up with the pinned versions, reran every step with no changed file, and passed all tests.
