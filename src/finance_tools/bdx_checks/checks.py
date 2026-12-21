"""The checks run on every file of a Day. Each one is ``fn(df, name, tolerance) -> list[CheckResult]``
and is listed in ``CHECKS``; add a new check the same way."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from finance_tools.pipeui_functions.allianz_intl.transforms import _num

PASS, FAIL, NA = "pass", "fail", "n/a"
DEFAULT_TOLERANCE = 0.03
"""How far a total may be from its parts: each state's stamp duty is rounded on its own, so AUS
totals are often 2–3 cents off their parts."""
ID_COLUMNS = ("Internal ID", "Netsuite ID", "Transaction ID", "Policy Number")
PREMIUM_COLUMNS = ("Total Bound Premium", "Annual Gross Written Premium", "Total Gross Written Premium (GWP)",
                   "Gross Premium Amount", "Gross Premium")
TAX_LIKE = re.compile(r"tax amount|\btax\b|\bgst\b|stamp duty|\bSD$|surcharge|\bIPT\b|surplus lines|state fee|"
                      r"levies|admin fee|kentucky|^FL\d{3}$", re.I)
"""Columns that hold a tax, levy or fee (``Insured GST Status`` is text and drops out as all-blank numbers)."""


@dataclass
class CheckResult:
    check: str
    status: str
    """pass / fail / n/a"""
    summary: str
    rows: pd.DataFrame = field(default_factory=pd.DataFrame)
    """the rows that fail, as shown in the report"""
    checked: int = 0
    off: int = 0
    difference: float = 0.0


@dataclass(frozen=True)
class TieRule:
    """``total`` should equal the sum of ``parts`` (column names, or one regex over the columns)."""
    total: str
    parts: tuple[str, ...] | str
    label: str

    def part_columns(self, columns) -> list[str]:
        if isinstance(self.parts, str):
            return [c for c in columns if c != self.total and re.search(self.parts, str(c))]
        return [c for c in self.parts if c in columns]


TAX_TIES = (
    TieRule("Allianz Total Taxes & Levies", r"^[A-Z]{2} Tax Amount$",
            "Allianz Total Taxes & Levies = the country tax amounts"),
    TieRule("Stamp Duty Total", r"^Australia .+ SD$", "Stamp Duty Total = the state stamp duties"),
    TieRule("Surcharge Total", ("Admin Fee", "Kentucky Insurance Surcharge", "Kentucky Municipal Tax",
                                "Kentucky Collection Fee", "Prop Liab Ins Guaranty Assn Surcharge (PLIGA)",
                                "Virgina Birth-Related Neurological Injury Surcharge",
                                "Washington Regulatory Surcharge", "West Virgina Surcharge", "FL482", "FL582"),
            "Surcharge Total = the state surcharges and fees"),
    TieRule("Gross Premium Amount", ("Base Premium Amount", "Premium GST", "Stamp Duty Total"),
            "Gross Premium Amount = Base Premium + GST + Stamp Duty"),
)


def _ids(df: pd.DataFrame) -> pd.Series:
    column = next((c for c in ID_COLUMNS if c in df.columns), None)
    return df[column] if column else pd.Series(df.index + 2, index=df.index, name="Row")  # spreadsheet row


def _numbers(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame({c: _num(df[c]).fillna(0) for c in columns}, index=df.index)


def tax_ties_to_total(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE) -> list[CheckResult]:
    """Each total-tax column the file has equals its parts, row by row. A file with tax columns but
    no total gets one n/a result with its tax and premium sums; a file with neither, n/a."""
    check = "Tax fields tie to the total"
    results = []
    for rule in TAX_TIES:
        if rule.total not in df.columns:
            continue
        parts = rule.part_columns(df.columns)
        if not parts:
            results.append(CheckResult(check, NA, f"{rule.label}: none of the parts are in the file"))
            continue
        total = _num(df[rule.total]).fillna(0)
        values = _numbers(df, parts)
        summed = values.sum(axis=1)
        diff = (total - summed).round(2)
        bad = diff.abs() > tolerance + 1e-9
        rows = pd.DataFrame({_ids(df).name or "ID": _ids(df), rule.total: total, "Sum of parts": summed.round(2),
                             "Difference": diff})[bad]
        rows["Non-zero parts"] = [", ".join(f"{c} {v:,.2f}" for c, v in values.loc[i].items() if v)
                                  for i in rows.index]
        off = int(bad.sum())
        summary = (f"{rule.label}: {off} of {len(df)} rows off; file total {total.sum():,.2f} vs parts "
                   f"{summed.sum():,.2f} ({len(parts)} parts)")
        results.append(CheckResult(check, FAIL if off else PASS, summary, rows.reset_index(drop=True),
                                   checked=len(df), off=off, difference=round(float(diff.sum()), 2)))
    if results:
        return results
    taxes = [c for c in df.columns if TAX_LIKE.search(str(c)) and _num(df[c]).notna().any()]
    if not taxes:
        return [CheckResult(check, NA, "no tax fields")]
    premium = next((c for c in PREMIUM_COLUMNS if c in df.columns), None)
    tax_sum = _numbers(df, taxes).sum(axis=1).sum()
    premium_text = f"; {premium} {_num(df[premium]).fillna(0).sum():,.2f}" if premium else ""
    return [CheckResult(check, NA, f"no total column to tie to: {len(taxes)} tax fields sum to "
                                   f"{tax_sum:,.2f}{premium_text}", checked=len(df))]


MASTER_PASSTHROUGH = "Surcharges Remitted to Carrier (Passthrough)"
"""The Masterfile's tax column the intl Allianz files' tax fields tie to, row by row (by Internal ID)."""
EU_TAX = re.compile(r"^[A-Z]{2} Tax Amount$")
EU_TAX_EXCLUDED = ("SL Tax Amount",)
"""Surplus lines: reported blank, not part of the Master's passthrough."""
INTL_ALLIANZ_FILE = re.compile(r"^(?:.*/)?Allianz(?:_|Account_)", re.I)
"""International Allianz files (``Allianz_Germany_…``, ``AllianzAccount_Australia_…``); US is ``AllianzAccountCurrent…``."""


MASTER_STAMP_DUTY = "Stamp Duty Total"
MASTER_ALLIANZ_SHARE = "Allianz Quota Share"


def master_lookup(master: pd.DataFrame | None) -> pd.DataFrame | None:
    """The Master's tax columns by Internal ID text (passthrough, stamp duty, Allianz share as a fraction),
    for the checks that tie a file to the Master."""
    if master is None or "Internal ID" not in master.columns:
        return None
    out = pd.DataFrame(index=master["Internal ID"].map(_id_text).to_numpy())
    for column in (MASTER_PASSTHROUGH, MASTER_STAMP_DUTY, MASTER_ALLIANZ_SHARE):
        out[column] = _num(master[column]).to_numpy() if column in master.columns else float("nan")
    share = out[MASTER_ALLIANZ_SHARE]
    out[MASTER_ALLIANZ_SHARE] = share.where(share <= 1, share / 100)
    return out[~out.index.duplicated()]


def _id_text(value) -> str:
    return re.sub(r"\.0+$", "", str(value).strip())


def tax_ties_to_master(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE,
                       lookup: pd.DataFrame | None = None) -> list[CheckResult]:
    """International Allianz files, row by row against the Masterfile (by Internal ID):
    - EU layouts: the ``XX Tax Amount`` columns (without surplus lines) sum to the Master's
      ``Surcharges Remitted to Carrier (Passthrough)``;
    - Australia: ``Stamp Duty Total`` = the Master's ``Stamp Duty Total`` × Allianz Quota Share (the
      passthrough also carries Australia's other taxes, so stamp duty is the part that lines up);
    - layouts with neither (UK, AUS UK Format) get an n/a line with the Master's total."""
    if not INTL_ALLIANZ_FILE.search(name) or "Internal ID" not in df.columns:
        return []
    check = "Taxes tie to the Master"
    data = df[df["Internal ID"].notna()]
    if lookup is None:
        return [CheckResult(check, NA, "no Masterfile to tie to")]
    found = data["Internal ID"].map(_id_text)
    master_of = lambda column: found.map(lookup[column]).fillna(0).astype(float)
    parts = [c for c in df.columns if EU_TAX.search(str(c)) and c not in EU_TAX_EXCLUDED]
    if parts:
        values = _numbers(data, parts)
        file_values, master = values.sum(axis=1), master_of(MASTER_PASSTHROUGH)
        label, file_label, master_label = (f"tax columns = Master {MASTER_PASSTHROUGH}", "File taxes",
                                           "Master passthrough")
        detail = f" ({len(parts)} tax columns, SL excluded)"
    elif "Stamp Duty Total" in df.columns:
        values = _numbers(data, ["Stamp Duty Total"])
        share = master_of(MASTER_ALLIANZ_SHARE)
        file_values, master = values.sum(axis=1), (master_of(MASTER_STAMP_DUTY) * share).round(2)
        label, file_label, master_label = ("Stamp Duty Total = Master Stamp Duty Total × Allianz share",
                                           "File stamp duty", "Master stamp duty × share")
        detail = ""
    else:
        return [CheckResult(check, NA, f"no tax columns in this layout: Master {MASTER_PASSTHROUGH} "
                                       f"{master_of(MASTER_PASSTHROUGH).sum():,.2f}", checked=len(data))]
    diff = (file_values - master).round(2)
    bad = diff.abs() > tolerance + 1e-9
    ids = _ids(data)
    rows = pd.DataFrame({ids.name or "ID": ids, file_label: file_values.round(2), master_label: master,
                         "Difference": diff})[bad]
    if "Coalition Policy Number" in data.columns:
        rows.insert(1, "Coalition Policy Number", data.loc[rows.index, "Coalition Policy Number"])
    if parts:
        rows["Non-zero parts"] = [", ".join(f"{c} {v:,.2f}" for c, v in values.loc[i].items() if v) for i in rows.index]
    off = int(bad.sum())
    summary = (f"{label}: {off} of {len(data)} rows off; file {file_values.sum():,.2f} vs Master "
               f"{master.sum():,.2f}{detail}")
    return [CheckResult(check, FAIL if off else PASS, summary, rows.reset_index(drop=True),
                        checked=len(data), off=off, difference=round(float(diff.sum()), 2))]


REVIEW = "review"
"""Lines someone fills by hand (package keys, NYFTZ) or has to look at: listed, not a failure."""
PACKAGE_KEY_COLUMNS = ("Package Keys", "Package Key")
ENDORSEMENT_COLUMNS = ("Endorsement Number", "Endorsement Index", "External ID")
POLICY_COLUMNS = ("Coalition Policy Number", "Policy Number")
NEW_PAPER_FROM = pd.Timestamp("2026-09-01")
"""Allianz intl's cutoff: policies effective before it are Runoff (``allianz_intl_book``)."""


def _first(df: pd.DataFrame, names) -> str | None:
    return next((c for c in names if c in df.columns), None)


def _lines(data: pd.DataFrame, extra: dict[str, pd.Series] | None = None) -> pd.DataFrame:
    """The listed lines: Internal ID, policy number, endorsement #, transaction description."""
    out = pd.DataFrame(index=data.index)
    for label, names in (("Internal ID", ("Internal ID",)), ("Policy Number", POLICY_COLUMNS),
                         ("Endorsement #", ENDORSEMENT_COLUMNS),
                         ("Transaction", ("Transaction Description", "Transaction Type"))):
        column = _first(data, names)
        if column:
            out[label] = data[column].map(lambda v: _id_text(v) if pd.notna(v) else v) \
                if label in ("Internal ID", "Endorsement #") else data[column]
    for label, values in (extra or {}).items():
        out[label] = values
    return out.reset_index(drop=True)


def _blank(values: pd.Series) -> pd.Series:
    return values.isna() | values.astype("string").str.strip().isin(["", "nan", "None"])


KEYED_TRANSACTIONS = ("Endorsement", "Cancellation - Flat", "Cancellation - Pro-Rated")
"""The lines a package key describes (as ``package_key_missing_on_expected_transactions``): not
issuances or reinstatements, soft deletes, or binder edits (External ID ending ``-BE<n>``)."""


def package_key_filled(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE) -> list[CheckResult]:
    """The package key is typed in by hand: list every non-zero endorsement / cancellation line
    without one, with its policy number and endorsement # (ES's reviews, Oct/Nov 2026: Vantage,
    Aspen, Allianz US)."""
    key, premium = _first(df, PACKAGE_KEY_COLUMNS), _first(df, PREMIUM_COLUMNS)
    if key is None or premium is None:
        return []
    check = "Package key on endorsements"
    nonzero = (_num(df[premium]).fillna(0).abs() > 0) & df.get("Internal ID", pd.Series(1, index=df.index)).notna()
    kind = _first(df, ("Transaction Description", "Transaction Type"))
    if kind:
        nonzero &= df[kind].astype("string").str.strip().isin(KEYED_TRANSACTIONS).fillna(False)
    if "Soft Delete" in df.columns:
        nonzero &= ~df["Soft Delete"].astype("string").str.strip().eq("Yes").fillna(False)
    if "External ID" in df.columns:
        nonzero &= ~df["External ID"].astype("string").str.contains(r"-BE\d*$", case=False, regex=True).fillna(False)
    missing = df[nonzero & _blank(df[key])]
    if missing.empty:
        return [CheckResult(check, PASS, f"every non-zero endorsement / cancellation has a {key} ({int(nonzero.sum())} lines)",
                            checked=int(nonzero.sum()))]
    by_type = ""
    column = _first(missing, ("Transaction Description", "Transaction Type"))
    if column:
        by_type = " (" + ", ".join(f"{k} {v}" for k, v in missing[column].fillna("(blank)").value_counts().items()) + ")"
    return [CheckResult(check, REVIEW, f"fill by hand: {len(missing)} of {int(nonzero.sum())} non-zero endorsements / cancellations have no "
                                       f"{key}{by_type}", _lines(missing), checked=int(nonzero.sum()), off=len(missing))]


def nyftz_filled(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE) -> list[CheckResult]:
    """NYFTZ is typed in by hand on New York rows (ES, Oct 2026: "please complete the missing ones")."""
    if "NYFTZ" not in df.columns or "Insured State" not in df.columns:
        return []
    check = "NYFTZ on NY rows"
    ny = df["Insured State"].astype("string").str.strip().str.upper().eq("NY").fillna(False)
    missing = df[ny & _blank(df["NYFTZ"])]
    if missing.empty:
        return [CheckResult(check, PASS, f"every NY row has NYFTZ ({int(ny.sum())} rows)", checked=int(ny.sum()))]
    return [CheckResult(check, REVIEW, f"fill by hand: {len(missing)} of {int(ny.sum())} NY rows have no NYFTZ",
                        _lines(missing), checked=int(ny.sum()), off=len(missing))]


FEE_STATES = ("FL", "NJ", "WV", "KY")
"""Allianz US states with a carrier passthrough fee (``STATE_FEE_STATES`` in the Allianz US build)."""


def state_fee_filled(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE) -> list[CheckResult]:
    """Allianz US: ``State Fee`` on FL / NJ / WV / KY rows is filled. The build leaves it blank when the
    Master has no fee; the Oct 2026 send had 0 there (ES: "please populate FL state taxes")."""
    if "State Fee" not in df.columns or "Insured State" not in df.columns:
        return []
    check = "State Fee on FL / NJ / WV / KY rows"
    state = df["Insured State"].astype("string").str.strip().str.upper()
    fee_rows = state.isin(FEE_STATES).fillna(False)
    missing = df[fee_rows & _blank(df["State Fee"])]
    if missing.empty:
        return [CheckResult(check, PASS, f"every fee-state row has a State Fee ({int(fee_rows.sum())} rows)",
                            checked=int(fee_rows.sum()))]
    return [CheckResult(check, REVIEW, f"fill by hand: {len(missing)} of {int(fee_rows.sum())} fee-state rows have "
                                       f"no State Fee (type the fee, or 0 as October was sent)",
                        _lines(missing, {"Insured State": state[missing.index].to_numpy()}),
                        checked=int(fee_rows.sum()), off=len(missing))]


def bound_in_prior_month(df: pd.DataFrame, name: str, tolerance: float = DEFAULT_TOLERANCE) -> list[CheckResult]:
    """International Allianz: policies effective on the new paper (from 9/1/2026) but bound before it
    (ES, Sept–Nov 2026: "policies eff in Sept but bound in PM. Need to fix the carrier payable
    section"). They stay in the effective-date book, as every send has kept them; listed for the
    carrier payable section."""
    bind = "Transaction Effective (Bind) Date"
    if not INTL_ALLIANZ_FILE.search(name) or bind not in df.columns or "Policy Effective Date" not in df.columns:
        return []
    check = "Bound in a prior month"
    effective = _dates(df["Policy Effective Date"])
    bound = _dates(df[bind])
    hit = (effective >= NEW_PAPER_FROM) & (bound < NEW_PAPER_FROM)
    rows = df[hit.fillna(False)]
    if rows.empty:
        return []
    return [CheckResult(check, REVIEW, f"carrier payable section: {len(rows)} line(s) effective from "
                                       f"{NEW_PAPER_FROM:%-m/%-d/%Y} but bound before it",
                        _lines(rows, {"Policy Effective": effective[rows.index].dt.strftime("%Y-%m-%d").to_numpy(),
                                      "Bound": bound[rows.index].dt.strftime("%Y-%m-%d").to_numpy()}),
                        checked=len(df), off=len(rows))]


def _dates(values: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(values):
        return values
    return pd.to_datetime(values.astype("string").str.strip(), errors="coerce", format="mixed")


CHECKS: list[Callable[..., list[CheckResult]]] = [tax_ties_to_total, package_key_filled, nyftz_filled,
                                                  state_fee_filled, bound_in_prior_month]
