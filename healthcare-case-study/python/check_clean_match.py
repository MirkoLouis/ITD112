"""T08 check (cleaning rule 5): the R and Python cleaning outputs match.

Runs python/clean.py and R/02_clean.R into two temporary folders and
compares the SHA-256 of each processed file between them and with the
committed copy in data/processed. Exits 1 on any difference, so it can be
rerun after every change to either cleaning script.

Run from healthcare-case-study/ with .venv active (Rscript on PATH):
    python python/check_clean_match.py
"""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import clean

FILES = ["panel_all.csv", "panel_eap.csv", "xsec_eap.csv", "cluster_matrix.csv"]
R_SCRIPT = clean.PROJECT_DIR / "R" / "02_clean.R"


def sha256(path: Path) -> str:
    """SHA-256 checksum of a file, or "missing" if it does not exist."""
    # A file the other side did not write counts as a difference
    if not path.is_file():
        return "missing"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_r(out_dir: Path) -> None:
    """Run the R cleaning into out_dir (argument list, no shell)."""
    rscript = shutil.which("Rscript")
    # Without R the comparison cannot be made
    if rscript is None:
        raise RuntimeError("Rscript not found on PATH; install R to run this check")
    subprocess.run([rscript, str(R_SCRIPT), "--out", str(out_dir)], check=True,
                   stdout=subprocess.DEVNULL)


def main() -> int:
    """Compare Python, R and committed outputs file by file."""
    with tempfile.TemporaryDirectory() as python_dir, tempfile.TemporaryDirectory() as r_dir:
        clean.run(Path(python_dir))
        run_r(Path(r_dir))
        failures = 0
        # One line per file: same checksum in all three places, or not
        for name in FILES:
            sums = {"python": sha256(Path(python_dir) / name), "r": sha256(Path(r_dir) / name),
                    "committed": sha256(clean.PROCESSED_DIR / name)}
            same = len(set(sums.values())) == 1
            failures += not same
            detail = sums["python"][:16] if same else ", ".join(f"{k}={v[:16]}" for k, v in sums.items())
            print(f"  {name:<20} {'match' if same else 'DIFFERENT'}  {detail}")
    # Non-zero exit so a mismatch cannot go unnoticed
    if failures:
        print(f"FAILED: {failures} of {len(FILES)} files differ")
        return 1
    print("OK: R, Python and committed outputs are byte-identical")
    return 0


if __name__ == "__main__":
    sys.exit(main())
