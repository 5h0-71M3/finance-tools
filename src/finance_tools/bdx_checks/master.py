"""The Day's files against the month's Cyber Masterfile, split by split.

The Master side is **computed** from the Masterfile's Master sheet (``splits``); the Tie-Out tab is
only read for its row labels and order, so the table can be copied into it row by row.

Two views:

- ``deliverables``: one line per split of the Day: its file(s), file lines and Master lines, and
  what to do (send it; N/A: move the file to ``NA/`` and log it; missing file; …);
- ``tie_rows``: one line per Tie-Out row: AC count / bound premium (the files) against the Master's.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from finance_tools.bdx_checks import splits as S
from finance_tools.bdx_checks.files import NA_FOLDERS

TIE_OUT_SHEETS = ("tie-out", "tie out")
PREMIUM_EXACT = ("Bound Premium", "Gross Premium - Ascot", "Annual Gross Written Premium",
                 "$ GWP written through Lloyd's quota share")

# Step 1 statuses
SEND = "Send"
NA_MOVE = "N/A: no transactions, move to NA/ and log N/A"
NA_NO_FILE = "N/A: no transactions, no file in the folder (log N/A)"
NA_DONE = "N/A: already in NA/"
MISSING = "Missing file: the Master has lines"
IN_NA_WITH_LINES = "In NA/ but the Master has lines"
FILE_NOT_MASTER = "File has lines, the Master has none"
EMPTY_FILE = "File is empty, the Master has lines"
IN_UNSPLIT = "In the unsplit file"
NO_MASTER = "No Masterfile"
NEEDS_MOVE = (NA_MOVE,)
PROBLEMS = (MISSING, IN_NA_WITH_LINES, FILE_NOT_MASTER, EMPTY_FILE)
STATUS_ORDER = (NA_MOVE, NA_NO_FILE, *PROBLEMS, SEND, IN_UNSPLIT, NA_DONE, NO_MASTER)

# Step 2 statuses
TIES, OFF, NO_FILE = "ties", "off", "no file"
TIES_ZERO = "ties: the missing lines are $0"
"""Premium ties and every Master line the files leave out is $0 (Allianz US drops $0
endorsement_replacement rows), with no file line the Master doesn't have."""


def normalise(label: str) -> str:
    """Labels compared without case, spaces or hyphens: 'Allianz - Germany sub1b' ≡ '…Sub1bn'."""
    key = re.sub(r"[^a-z0-9+()]", "", str(label).lower())
    return key.replace("sub1bn", "sub1b").replace("1bn+", "1b+")


def premium_column(df: pd.DataFrame) -> str | None:
    """The carrier's share of premium, as the Tie-Out's 'AC - Bound Premium' sums it: '<Carrier>
    Bound Premium' (never 'Total Bound Premium'), else 'Bound Premium' (Lloyds UK), 'Gross Premium -
    Ascot', 'Annual Gross Written Premium' (the AUS format), '$ GWP written through Lloyd's quota
    share' (Lloyds ER)."""
    names = {str(c).strip(): c for c in df.columns}
    for name, column in names.items():
        if re.fullmatch(r"(?!Total\b)\w+ Bound Premium", name):
            return column
    return next((names[n] for n in PREMIUM_EXACT if n in names), None)


def master_file(account_current: Path, month: str) -> Path | None:
    """The month's Cyber Masterfile (the newest, when there are several)."""
    found = sorted((Path(account_current) / month).glob("Masterfile-Cyber-*.xlsx"), key=lambda p: p.stat().st_mtime)
    return found[-1] if found else None


def tie_out_labels(path: Path) -> list[str]:
    """The Tie-Out tab's Carrier column, top to bottom, up to the first blank (the TBP
    Reconciliation block sits below one). Its values aren't read: they're what this fills in."""
    import openpyxl

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = next((workbook[n] for n in workbook.sheetnames if n.strip().lower() in TIE_OUT_SHEETS), None)
        if sheet is None:
            return []
        rows = sheet.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows, ())]
        if "Carrier" not in header:
            return []
        at = header.index("Carrier")
        out = []
        for row in rows:
            name = row[at] if at < len(row) else None
            if name is None or str(name).strip() in ("", "TBP Reconciliation"):
                break
            out.append(str(name).strip())
        return out
    finally:
        workbook.close()


@dataclass
class SentFile:
    name: str
    """the path under the Day folder"""
    count: int
    premium: float | None
    premium_column: str | None = None
    note: str = ""
    ids: frozenset[str] = frozenset()
    """the file's Internal IDs (empty when it has none)"""

    @property
    def in_na(self) -> bool:
        return any(part.lower() in NA_FOLDERS for part in Path(self.name).parts[:-1])


@dataclass
class Deliverable:
    """Step 1: one split of the Day."""
    split: S.Split
    files: list[SentFile]
    master_count: int | None
    master_premium: float | None
    status: str
    unsplit_file: str | None = None

    @property
    def file_count(self) -> int:
        return sum(f.count for f in self.files)


@dataclass
class TieRow:
    """Step 2: one Tie-Out row (one or more splits)."""
    label: str
    files: list[str]
    ac_count: int
    ac_premium: float
    master_count: int | None
    master_premium: float | None
    status: str
    on_tie_out: bool = True
    note: str = ""

    @property
    def variance(self) -> float | None:
        """Master − AC bound premium, as the Tie-Out's Variance column (=G−E)."""
        return None if self.master_premium is None else round(self.master_premium - self.ac_premium, 2)

    @property
    def count_variance(self) -> int | None:
        return None if self.master_count is None else self.master_count - self.ac_count


@dataclass
class MasterTie:
    path: Path | None
    deliverables: list[Deliverable] = field(default_factory=list)
    tie_rows: list[TieRow] = field(default_factory=list)
    other_files: list[SentFile] = field(default_factory=list)
    """files that aren't a computed split (Zurich, Swiss Re, Lloyds Syndicates / RenRe)"""
    note: str | None = None

    @property
    def to_move(self) -> list[Deliverable]:
        return [d for d in self.deliverables if d.status in NEEDS_MOVE]

    @property
    def problems(self) -> list[Deliverable]:
        return [d for d in self.deliverables if d.status in PROBLEMS]

    @property
    def off(self) -> int:
        return sum(r.status in (OFF, NO_FILE) for r in self.tie_rows)


def _status(files: list[SentFile], master_count: int | None) -> str:
    if master_count is None:
        return NO_MASTER
    sent = [f for f in files if not f.in_na]
    lines = sum(f.count for f in sent)
    if master_count == 0:
        if not files:
            return NA_NO_FILE
        if not sent:
            return NA_DONE
        return FILE_NOT_MASTER if lines else NA_MOVE
    if not files:
        return MISSING
    if not sent:
        return IN_NA_WITH_LINES
    return SEND if lines else EMPTY_FILE


def _explain(splits: list[S.Split], sent: list[SentFile], master: pd.DataFrame, premium_ties: bool) -> tuple[str, str]:
    """For a row that's off: which Master lines the files leave out (and how many are $0), and which
    file lines the Master doesn't have, by Internal ID. ``TIES_ZERO`` when the premium ties and the
    only difference is $0 Master lines."""
    file_ids = frozenset().union(*(f.ids for f in sent)) if sent else frozenset()
    if not file_ids:
        return OFF, ""
    lines = pd.concat([S.master_lines(master, s) for s in splits])
    missing = lines[~lines.index.isin(file_ids)]
    extra = sorted(file_ids - set(lines.index))
    zero = int((missing == 0).sum())
    parts = []
    if len(missing):
        parts.append(f"{len(missing)} Master line{'s' if len(missing) != 1 else ''} not in the files"
                     + (f" ({zero} of them $0)" if zero else "")
                     + (f", e.g. {', '.join(missing.index[:3])}" if zero < len(missing) else ""))
    if extra:
        parts.append(f"{len(extra)} file line{'s' if len(extra) != 1 else ''} not on the Master, e.g. {', '.join(extra[:3])}")
    status = TIES_ZERO if premium_ties and len(missing) and zero == len(missing) and not extra else OFF
    return status, "; ".join(parts)


def tie_out(files: list[SentFile], master: pd.DataFrame | None, day: int, tolerance: float,
            path: Path | None = None, labels: list[str] | None = None) -> MasterTie:
    """Steps 1 and 2 for the Day's ``files`` against the prepared Master sheet (``splits.prepare``;
    None when there's no Masterfile). ``labels``: the Tie-Out tab's rows, for the table's order."""
    own: dict[str, list[SentFile]] = {}
    unsplit: dict[str, list[tuple[SentFile, list[S.Split]]]] = {}
    other = []
    for sent in files:
        found, is_unsplit = S.splits_for(sent.name)
        if not found:
            other.append(sent)
        elif is_unsplit:
            unsplit.setdefault(found[0].group, []).append((sent, found))
        else:
            own.setdefault(found[0].key, []).append(sent)
    keys = {s.key for s in S.SPLITS if s.day == day} | set(own) | \
        {s.key for entries in unsplit.values() for _, found in entries for s in found}
    day_splits = [s for s in S.SPLITS if s.key in keys]
    totals = S.master_totals(master, day_splits) if master is not None else {}

    deliverables = []
    for split in day_splits:
        count, premium = totals.get(split.key, (None, None))
        covering = unsplit.get(split.group)
        if covering and split.key not in own:
            deliverables.append(Deliverable(split, [], count, premium, IN_UNSPLIT, covering[0][0].name))
        else:
            deliverables.append(Deliverable(split, own.get(split.key, []), count, premium,
                                            _status(own.get(split.key, []), count)))
    deliverables.sort(key=lambda d: STATUS_ORDER.index(d.status))

    # Step 2: splits roll up to their Tie-Out row; an unsplit file covering several rows is one row
    rows: dict[str, dict] = {}
    for split in day_splits:
        covering = unsplit.get(split.group) if split.key not in own else None
        label = split.tie_label
        if covering and len({s.tie_label for s in covering[0][1]}) > 1:
            label = f"{split.group} (all books: unsplit file)"
        row = rows.setdefault(label, {"splits": [], "files": []})
        row["splits"].append(split)
        for sent in [c[0] for c in covering or []] + own.get(split.key, []):
            if not any(sent is f for f in row["files"]):
                row["files"].append(sent)

    order = {normalise(label): i for i, label in enumerate(labels or [])}
    tie_rows = []
    for label, row in rows.items():
        sent = row["files"]
        ac_count = sum(f.count for f in sent)
        ac_premium = round(sum(f.premium or 0 for f in sent), 2)
        if master is None:
            m_count = m_premium = None
            status = NO_MASTER
        else:
            m_count = sum(totals[s.key][0] for s in row["splits"])
            m_premium = round(sum(totals[s.key][1] for s in row["splits"]), 2)
            premium_ties = abs(m_premium - ac_premium) <= tolerance + 1e-9
            if not sent and m_count:
                status = NO_FILE
            else:
                status = TIES if m_count == ac_count and premium_ties else OFF
        note = ""
        if master is not None and status == OFF:
            status, note = _explain(row["splits"], sent, master, premium_ties)
        tie_rows.append(TieRow(label, [f.name + (f" ({f.note})" if f.note else "") for f in sent], ac_count, ac_premium,
                               m_count, m_premium, status, normalise(label) in order, note))
    tie_rows.sort(key=lambda r: (not r.on_tie_out, order.get(normalise(r.label), 0)))
    return MasterTie(path, deliverables, tie_rows, other)
