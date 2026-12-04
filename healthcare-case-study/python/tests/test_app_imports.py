"""Deployment guard (T17): the dashboard may import only the standard
library, its own modules and the packages app/requirements.txt installs,
because that file is all Streamlit Community Cloud installs.

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import ast
import re
import sys
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2] / "app"
# Distribution name in requirements.txt -> the module name it provides
MODULE_OF = {"pillow": "PIL", "pyyaml": "yaml"}


def required_modules() -> set[str]:
    """Top-level module names provided by app/requirements.txt."""
    modules = set()
    # One requirement per non-comment line, e.g. "pandas>=3.1,<4"
    for line in (APP_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        # Blank and comment-only lines name no package
        if not line:
            continue
        name = re.split(r"[<>=!~\[ ]", line)[0].lower()
        modules.add(MODULE_OF.get(name, name))
    return modules


def imported_modules(path: Path) -> set[str]:
    """Top-level modules a Python file imports (absolute imports only)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    # Both "import x.y" and "from x.y import z" count as x
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


class AppImportTests(unittest.TestCase):
    """Every import in app/ is stdlib, an app module or a listed requirement."""

    def test_imports_are_installed_on_the_cloud(self):
        local = {path.stem for path in APP_DIR.glob("*.py")}
        packages = required_modules() | set(sys.stdlib_module_names)
        # An app module named like a package would hide a missing requirement
        self.assertEqual(local & packages, set(), "app module shadows a package name")
        allowed = packages | local
        # Every app file, pages included
        for path in sorted(APP_DIR.rglob("*.py")):
            with self.subTest(str(path.relative_to(APP_DIR))):
                self.assertEqual(imported_modules(path) - allowed, set())

    def test_requirements_parsed(self):
        self.assertEqual(required_modules(), {"streamlit", "pandas", "PIL", "yaml"})


if __name__ == "__main__":
    unittest.main()
