"""The Master side of the tie-out: each deliverable split's line count and bound premium, computed
from the month's Cyber Masterfile **Master** sheet (not read from its Tie-Out tab, which is what
these numbers get typed into).

The rules are otc-dq's (``otc_dq/masterfile/base/tie_out.py``, which builds the Masterfile's
Calculation tab), split down to the files sent:

- a Master row belongs to a carrier when its ``<carrier> Quota Share`` is > 0 and its ``Policy
  Subsidiary`` (``Subsidiary [Agency Customer]`` when blank or 0) is the carrier's;
- its bound premium is ``Total Bound Premium × Quota Share``, rounded to cents;
- the splits: Primary / Excess on ``Excess Layer``; Lloyds by ``UMR`` (any subsidiary); Chaucer by
  ``Policy Effective Date``; MSIG US by ``Insured State`` (NY → Transverse); the Allianz
  international books (Allianz UK's too) by pipeui's ``allianz_intl_book``; Allianz US by pipeui's
  ``allianz_us_book``; Allianz UK = Primary / Excess × the international books (Runoff before 9/1/2026).

Checked against every Day 3 / 5 / 10 row of the reviewed Oct 2026 Tie-Out tab, and the Lloyds ER
2025 row (2026-12-03).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from finance_tools.pipeui_functions.allianz_intl import transforms as INTL
from finance_tools.pipeui_functions.allianz_us import transforms as US_T

US = "ProForma : GAAP : MGA Consolidation : Coalition, Inc"
CANADA = f"{US} : Coalition Insurance Solutions Canada Inc."
UK = INTL.UK_SUBSIDIARY
AUS = INTL.AUS_SUBSIDIARY
ALLIANZ, LLOYDS, MSIG, HDI = "Allianz Quota Share", "Lloyds Quota Share", "MSIG Quota Share", "HDI Quota Share"
CHAUCER_JULY_2024, CHAUCER_OCTOBER_2025 = pd.Timestamp(2024, 7, 1), pd.Timestamp(2025, 10, 1)

Where = Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class Split:
    """One deliverable: a file per month (or an ``NA/`` file when it has no transactions)."""
    key: str
    """the deliverable as the report names it (``Allianz - Germany Sub1bn``)"""
    tie_label: str
    """the Tie-Out tab row it rolls up into (matched without case / spaces / hyphens)"""
    day: int
    quota_share: str
    subsidiary: str | None
    """None: any subsidiary (Lloyds, split by UMR)"""
    where: Where | None
    files: str
    """regex on the file name"""
    group: str
    """the carrier; an unsplit file (otc's, before the split) covers every split of its group"""


def _book(book: str) -> Where:
    return lambda m: m["_intl_book"] == book


def _ends(token: str) -> str:
    """the file name ends ``<sep><token>[_NA].xlsx``; the separator keeps '1bn+' off 'IIP1bn+'."""
    return rf".*[\s_-]{token}(?:_NA)?\.(?:xlsx|csv)$"


INTL_BOOKS = ((INTL.BOOK_RUNOFF, r"run-?off", "run-off"), (INTL.BOOK_SUB1BN, r"sub1bn?", "sub1b"),
              (INTL.BOOK_1BN, r"1bn?\+", "1b+"), (INTL.BOOK_MN, r"IIP ?1bn?\+", "IIP 1bn+"))
AUS_BOOKS = ((INTL.BOOK_RUNOFF, ("Runoff",)), (INTL.BOOK_SUB1BN, ("Sub1bn", "Non-LM")), (INTL.BOOK_1BN, ("1bn+", "LM")),
             (INTL.BOOK_MN, ("IIP1bn+",)))
"""Australia's file names; the Sept 2026 send and the first Nov build used Non-LM / LM, still read."""
US_BOOKS = (("Runoff", "Run-Off", "Runoff"), ("Admitted", "Admitted", "Admitted"),
            ("Non-Admitted", "Non-Admitted", "Non-Admitted"), ("Multi-National", "MN", "Multi-National"))
LLOYDS_UMRS = {
    "UK": {"2023": ("B133823COA0004",), "2024": ("B174010161SS24",), "2025": ("B174010161SS25", "B174010161SS24S")},
    "CAN": {"2023": ("B133823COA0003",), "2024": ("B174010160SS24",), "2025": ("B174010160SS25", "B174010160SS24S")},
}
LLOYDS_FILES = {"UK": "LloydsUKAccountCurrent", "CAN": "LloydsCanadaAccountCurrent"}
LLOYDS_ER_2025 = ("B174010140TR25", "B174010141SS24S", "B174010140SS24S")


def _splits() -> tuple[Split, ...]:
    out: list[Split] = [Split("Vantage", "Vantage", 3, "Vantage Quota Share", US, None,
                              r"^VantageAccountCurrentResults", "Vantage")]
    # ── Day 5 ──
    for region, years in LLOYDS_UMRS.items():
        for year, umrs in years.items():
            label = f"Lloyds - {region} ({year})"
            out.append(Split(label, label, 5, LLOYDS, None, (lambda u: lambda m: m["_umr"].isin(u))(umrs),
                             rf"^{LLOYDS_FILES[region]} - .*\({year}\)", f"Lloyds - {region}"))
    for book, label, token in US_BOOKS:
        out.append(Split(f"Allianz - US ({label})", f"Allianz - US ({label})", 5, ALLIANZ, US,
                         (lambda b: lambda m: m["_us_book"] == b)(book),
                         rf"^AllianzAccountCurrentResults - {token} - ", "Allianz - US"))
    for part, excess in (("Primary", False), ("Excess", True)):
        for book, token, tie in INTL_BOOKS:
            out.append(Split(
                f"Allianz - UK - {part} {book}", f"Allianz - UK - {part.lower()} {tie}", 5, ALLIANZ, UK,
                (lambda x, b: lambda m: ((m["_layer"] > 0) == x) & (m["_intl_book"] == b))(excess, book),
                rf"^Allianz_?UK_?AccountCurrentResults - .*\b{part}\b" + _ends(token), f"Allianz - UK - {part}"))
    for fmt, label in (("UK Format", "Allianz - AUSTRALIA UK"), ("All", "Allianz - AUSTRALIA")):
        for book, tokens in AUS_BOOKS:
            names = "|".join(re.escape(t) for t in tokens)
            out.append(Split(f"{label} {tokens[0]}", label, 5, ALLIANZ, AUS, _book(book),
                             rf"^AllianzAccount_?Australia_?CurrentResults - .* - {fmt} - (?:{names})(?:_NA)?\.(?:xlsx|csv)$",
                             label))
    out.append(Split("Ascot - US", "Ascot - US", 5, "Ascot Quota Share", US, None, r"^AscotMonthlyAccountCurrent", "Ascot - US"))
    # the Allianz EU countries: Germany / Denmark on Day 5, the rest on Day 10
    for country, file, subsidiary, day in (
        ("Germany", "Germany", INTL.DEU_SUBSIDIARY, 5), ("Denmark", "Denmark", INTL.DNK_SUBSIDIARY, 5),
        ("Sweden", "Sweden", INTL.SWE_SUBSIDIARY, 10), ("France", "France", INTL.FRA_SUBSIDIARY, 10),
        ("UK Branch of Germany", "UKBranchofGmbH", INTL.UKBRANCH_SUBSIDIARY, 10),
    ):
        for book, token, tie in INTL_BOOKS:
            out.append(Split(f"Allianz - {country} {book}", f"Allianz - {country} {tie}", day, ALLIANZ, subsidiary,
                             _book(book), rf"^Allianz_?{file}_?AccountCurrentResults" + _ends(token), f"Allianz - {country}"))
    # ── Day 10 ──
    out += [
        Split("MSIG-US - Transverse", "MSIG-US - Transverse", 10, MSIG, US, lambda m: m["_state"] == "NY",
              r"^Coalition - MSIG US - Transverse", "MSIG-US"),
        Split("MSIG-US - Specialty", "MSIG-US - Specialty", 10, MSIG, US, lambda m: m["_state"] != "NY",
              r"^Coalition - MSIG US - (?!Transverse)", "MSIG-US"),
        Split("MSIG_AUS", "MSIG_AUS", 10, MSIG, AUS, None, r"^MSIGAccountCurrentResults|^MSIG_?AUS", "MSIG_AUS"),
        Split("HDI - CAN", "HDI - CAN", 10, HDI, CANADA, None, r"^HDICanadaAccountCurrent", "HDI - CAN"),
        Split("HDI - AUS", "HDI - AUS", 10, HDI, AUS, None, r"^Coalition - HDI Australia - ", "HDI - AUS"),
        Split("HDI - AUS CAN format", "HDI - AUS CAN format", 10, HDI, AUS, None,
              r"^Coalition - HDI Australia \(?Canada Format\)?", "HDI - AUS CAN format"),
        Split("Hartford - UK - Primary", "Hartford - UK - Primary", 10, "Hartford Quota Share", UK,
              lambda m: m["_layer"] == 0, r"^HartFordUKAccountCurrentResults.*[ (]Primary\b", "Hartford - UK"),
        Split("Hartford - UK - Excess", "Hartford - UK - Excess", 10, "Hartford Quota Share", UK,
              lambda m: m["_layer"] > 0, r"^HartFordUKAccountCurrentResults.*[ (]Excess\b", "Hartford - UK"),
        Split("Fortegra - US", "Fortegra - US", 10, "Fortegra Quota Share", US, None, r"^FortegraAccountCurrent", "Fortegra - US"),
        Split("Chaucer (Pre July 2024)", "Chaucer (Pre July 2024)", 10, "Chaucer Quota Share", US,
              lambda m: m["_eff"] < CHAUCER_JULY_2024, r"^ChaucerAccountCurrent.*\(Pre July 2024\)", "Chaucer"),
        Split("Chaucer (Post July 2024)", "Chaucer (Post July 2024)", 10, "Chaucer Quota Share", US,
              lambda m: (m["_eff"] >= CHAUCER_JULY_2024) & (m["_eff"] < CHAUCER_OCTOBER_2025),
              r"^ChaucerAccountCurrent.*\(Post July 2024\)", "Chaucer"),
        Split("Chaucer (Post October 2025)", "Chaucer (Post October 2025)", 10, "Chaucer Quota Share", US,
              lambda m: m["_eff"] >= CHAUCER_OCTOBER_2025, r"^ChaucerAccountCurrent.*\(Post October 2025\)", "Chaucer"),
        Split("Aspen - US", "Aspen - US", 10, "Aspen Quota Share", US, None, r"^AspenAccountCurrent - ", "Aspen - US"),
        # ── Day 15 ──
        Split("Lloyds - ER 2025", "Lloyds - ER 2025", 15, LLOYDS, None, lambda m: m["_umr"].isin(LLOYDS_ER_2025),
              r"^LloydsExecRisk - B174010140TR25", "Lloyds - ER 2025"),
    ]
    return tuple(out)


SPLITS: tuple[Split, ...] = _splits()

UNSPLIT_FILES: tuple[tuple[str, str], ...] = (
    (r"^AllianzDEAccountCurrentResults", "Allianz - Germany"),
    (r"^AllianzDenmarkAccountCurrentResults", "Allianz - Denmark"),
    (r"^AllianzFRAccountCurrentResults", "Allianz - France"),
    (r"^AllianzSEAccountCurrentResults", "Allianz - Sweden"),
    (r"^AllianzUKBranchofGmbHAccountCurrentResults", "Allianz - UK Branch of Germany"),
    (r"^AllianzAccountUKCurrentResults - .*\bPrimary\b", "Allianz - UK - Primary"),
    (r"^AllianzAccountUKCurrentResults - .*\bExcess\b", "Allianz - UK - Excess"),
    (r"^AllianzAUSAccountCurrentResults - .*\(AUS Format\)", "Allianz - AUSTRALIA"),
    (r"^AllianzAUSAccountCurrentResults - .*\(UK Format\)", "Allianz - AUSTRALIA UK"),
)
"""otc's single files from before the split: each covers every split of its carrier."""

NOT_COMPUTED = ("Lloyds - Syndicate", "Lloyds - RenRe", "Lloyds - 2023", "SwissRe - Surplus", "SwissRe - Admitted",
                "SwissRe - Canada")
"""Tie-Out rows not computed yet (Day 15: the ×0.75 / ×0.25 Lloyds formulas, Swiss Re's currency split)."""


def splits_for(file_name: str) -> tuple[list[Split], bool]:
    """The splits a sent file is for, and whether it's an unsplit file (covering its whole carrier)."""
    name = Path(file_name).name
    found = [s for s in SPLITS if re.search(s.files, name, re.I)]
    if found:
        return found[:1], False
    for pattern, group in UNSPLIT_FILES:
        if re.search(pattern, name, re.I):
            return [s for s in SPLITS if s.group == group], True
    return [], False


def read_master(path: Path) -> pd.DataFrame:
    """The Masterfile's Master sheet, with the columns the splits read (``prepare``)."""
    return prepare(pd.read_excel(path, sheet_name="Master"))


def prepare(m: pd.DataFrame) -> pd.DataFrame:
    """Adds ``_sub`` (Policy Subsidiary, else the agency's), ``_eff``, ``_layer``, ``_umr``,
    ``_state``, ``_tbp``, ``_intl_book`` and ``_us_book``."""
    m = m.copy()

    def text(column: str) -> pd.Series:
        values = m[column] if column in m.columns else pd.Series(pd.NA, index=m.index)
        return values.astype("string").str.strip()

    policy = text("Policy Subsidiary")
    m["_sub"] = policy.mask(policy.isna() | policy.isin(["", "0", "0.0"]), text("Subsidiary [Agency Customer]"))
    m["_eff"] = INTL._dates(m["Policy Effective Date"])
    m["_layer"] = INTL._num(m["Excess Layer"]).fillna(0) if "Excess Layer" in m.columns else 0.0
    m["_umr"] = text("UMR")
    m["_state"] = text("Insured State").str.upper().fillna("")
    m["_tbp"] = INTL._num(m["Total Bound Premium"]).fillna(0)
    multinational = text("Multi-National Policy")
    m["_intl_book"] = INTL.allianz_intl_book(pd.DataFrame({
        "Policy Effective Date": m["_eff"], INTL.MASTER_PROGRAM: text("Insurance Program"),
        INTL.MASTER_MULTINATIONAL: multinational,
    }))["Book"].to_numpy()
    m["_us_book"] = US_T.allianz_us_book(pd.DataFrame({
        "Policy Effective Date": m["_eff"], "Market": text("Market"), "Master Multi-National": multinational,
    }))["Book"].to_numpy()
    return m


def master_lines(master: pd.DataFrame, split: Split) -> pd.Series:
    """The split's Master lines: their bound premium (Total Bound Premium × the carrier's share),
    indexed by Internal ID as text."""
    if split.quota_share not in master.columns:
        return pd.Series(dtype=float)
    share = INTL._num(master[split.quota_share]).fillna(0)
    keep = share > 0
    if split.subsidiary is not None:
        keep &= (master["_sub"] == split.subsidiary).fillna(False)
    if split.where is not None:
        keep &= split.where(master).fillna(False).astype(bool)
    premium = (master["_tbp"] * share).round(2)[keep]
    ids = master.loc[keep, "Internal ID"] if "Internal ID" in master.columns else premium.index.to_series()
    return pd.Series(premium.to_numpy(), index=ids.map(id_text).to_numpy())


def id_text(value) -> str:
    """An Internal ID as text: 12345, 12345.0 and ' 12345' → '12345'."""
    return re.sub(r"\.0+$", "", str(value).strip())


def master_totals(master: pd.DataFrame, splits=SPLITS) -> dict[str, tuple[int, float]]:
    """``split key → (lines, bound premium)``; bound premium = Total Bound Premium × the carrier's share."""
    out = {}
    for split in splits:
        if split.quota_share not in master.columns:
            out[split.key] = (0, 0.0)
            continue
        share = INTL._num(master[split.quota_share]).fillna(0)
        keep = share > 0
        if split.subsidiary is not None:
            keep &= (master["_sub"] == split.subsidiary).fillna(False)
        if split.where is not None:
            keep &= split.where(master).fillna(False).astype(bool)
        premium = (master["_tbp"] * share).round(2)[keep].sum()
        out[split.key] = (int(keep.sum()), round(float(premium), 2))
    return out
