"""Finding and reading the files sent for a month's Day."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

SKIPPED_FOLDERS = {"support", "base", "risk", "allianz master files", "es files"}
"""Sub-folders of a Day folder that hold inputs, controls or notes rather than the files sent."""
NA_FOLDERS = {"na", "n/a", "n:a", "no transactions"}
"""Sub-folders holding the files of splits with no transactions (marked N/A in the log); still read.
A folder named "N/A" in Finder is ``N:A`` on disk."""
CONTROL_FILE = re.compile(r"\bControl - \d{4}-\d{2}", re.I)
"""Control files (``Day 5 Control - 2026-11-04.csv``, ``Allianz Germany Control - 2026-11.csv``) aren't BDX files."""


def day_folder(account_current: Path, month: str, day: int | str) -> Path:
    return Path(account_current) / month / f"Day {day}"


def day_files(account_current: Path, month: str, day: int | str) -> list[Path]:
    """Every .xlsx / .csv sent from ``<month>/Day N``, sub-folders included (``NA/``), except the
    ``SKIPPED_FOLDERS``, control files and Office lock files (``~$*``). Sorted by path."""
    root = day_folder(account_current, month, day)
    if not root.is_dir():
        raise FileNotFoundError(f"No folder {root}")
    found = []
    for path in root.rglob("*"):
        if path.suffix.lower() not in (".xlsx", ".csv") or path.name.startswith(("~$", ".")) \
                or CONTROL_FILE.search(path.name):
            continue
        if any(part.lower() in SKIPPED_FOLDERS for part in path.relative_to(root).parts[:-1]):
            continue
        found.append(path)
    return sorted(found)


def read_file(path: Path) -> pd.DataFrame:
    """A sent file as sent: the first sheet of an .xlsx, or the .csv."""
    if path.suffix.lower() == ".csv":
        try:
            return pd.read_csv(path, low_memory=False)
        except UnicodeDecodeError:
            return pd.read_csv(path, low_memory=False, encoding="latin-1")
    return pd.read_excel(path)
