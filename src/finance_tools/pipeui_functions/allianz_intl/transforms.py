"""Allianz international reports (Day 5: Australia, Germany, Denmark; Day 10: France, Sweden, UK
Branch of GmbH): the transforms that turn each NetSuite Account Current into the "New Allianz"
split files, ported for pipeui.

Ported from otc ``src/carrier/bdx.py`` (``AllianzAUSBDX``, ``AllianzGermanyBDX``,
``AllianzDenmarkBDX``, ``AllianzFranceBDX``, ``AllianzUKBranchBDX``, ``AllianzSwedenBDX``), the
``BaseBDX`` helpers in ``src/carrier/core/bdx_objects.py`` and otc's Master gate
(``MasterFileTab.as_account_current``). otc isn't importable from here, and pipeui only registers
functions DEFINED in the file, so the helpers are copied inline (``_``-prefixed helpers are skipped
by discovery).

Allianz US is not touched by anything here: its report, its functions and the Master report's
``allianz_master_columns`` step stay as they are. These reports join the Master **raw** (its own
column names), so first every Account Current column is prefixed ``AC <name>`` (the AUS UK format
arrives prefixed ``Addr <name>`` from its report's prep) — nothing can collide, and the gate drops
every Master column once it has read the four it needs, then restores the Account Current's names.

Pipeline on each country's AC report (``finance-tools allianz-intl-bdx setup`` wires it):

  step  allianz_intl_prefix     every column → ``AC <name>``
  join  Master                  AC Internal ID = Internal ID                       (raw)
  join  PolicyList              AC Internal ID = PL Internal ID   (transformed: PL Arch Segment)
  join  Germany report for Allianz  AC Internal ID = Looker Netsuite ID  (EU only; transformed: Looker *)
  set   "Allianz <country> BDX" <country>_master_gate → allianz_intl_relabel → [allianz_eu_tax_columns]
                                → allianz_<list>_fill_limits → [allianz_aus_gst_stamp_duty]
                                → [allianz_blank_earned_premium] → allianz_intl_book → formats
  select_columns                the latest send's columns, plus ``Book``

Outputs: one file per ``Book`` (Runoff / Sub1bn / 1bn+), the user's "New Allianz" split (2026-11-06):
Runoff is a policy effective before ``RUNOFF_BEFORE``; after that, ``Arch Segment`` = Large Market
goes on the 1bn+ (LM) file and everything else on Sub1bn (Non-LM). The split is international only.
"""
import datetime

import pandas as pd

# Policies effective before this go on the Runoff file (Sept 2026 "New Allianz" split: every Runoff
# row is effective on or before 2026-08-31, every Sub1bn / 1bn+ row on or after 2026-09-01).
RUNOFF_BEFORE = pd.Timestamp(2026, 9, 1)
LARGE_MARKET = "Large Market"
BOOK_RUNOFF, BOOK_SUB1BN, BOOK_1BN = "Runoff", "Sub1bn", "1bn+"

# otc Subsidiaries (src/carrier/core/enums.py), matched exactly: Germany GmbH must not pick up its
# Denmark / France / Sweden / UK Branch children.
_PARENT = "ProForma : GAAP : MGA Consolidation : Coalition, Inc"
AUS_SUBSIDIARY = f"{_PARENT} : Coalition AUS"
DEU_SUBSIDIARY = f"{_PARENT} : Germany GmbH"
DNK_SUBSIDIARY = f"{_PARENT} : Germany GmbH : Denmark"
FRA_SUBSIDIARY = f"{_PARENT} : Germany GmbH : France"
SWE_SUBSIDIARY = f"{_PARENT} : Germany GmbH : Sweden"
UKBRANCH_SUBSIDIARY = f"{_PARENT} : Germany GmbH : UK Branch of GmbH"
"""otc gates the UK Branch on Coalition Risk Solutions Ltd. (its agency subsidiary), but its policies
carry this Policy Subsidiary, and the Master gate uses Policy Subsidiary first (2026-11-05)."""

# Limit columns otc cleans to whole numbers carrying TBP's sign (simple_fill_limit), per otc class.
_BASE_LIMITS = (
    "Aggregate Total Limit", "Total Limit", "Allianz Limit of Liability", "SIR / Attachment Point",
    "Network and Information Security", "Regulatory Fines and Penalties", "Multimedia Content",
    "PCI Fines and Assessments", "Breach Response", "Breach Response Costs Sublimit",
    "Crisis Management and Public", "Cyber Extortion", "Business Interruption And Extra",
    "Digital Asset Restoration", "Funds Transfer Fraud", "Reputation Repair", "BI/PD - Third Party",
    "BI/PD - First Party", "Pollution", "Systems Integrity Restoration", "Computer Replacement",
    "Technology E&O", "Service Fraud", "Proof of Loss Preparation Expenses Sublimit",
    "Court Attendance Sublimit", "Criminal Reward Sublimit", "Funds Transfer Liability Sublimit",
    "Phishing Sublimit", "Invoice Manipulation Sublimit", "Reputational Harm Loss", "Breach Response Costs",
    "Crisis Management and Public Relationship", "Business Interruption And Extra Expense", "MPL Sublimit",
    "System Integrity Restoration",
)
_SUBLIMITS = ("Business Interruption Sublimit", "System Improvement Sublimit")
EU_LIMITS = _BASE_LIMITS + ("Proof of Loss Preparation Expenses", "Phising Sublimit", "Breach Response Cost") + _SUBLIMITS
"""AllianzGermanyBDX / AllianzDenmarkBDX. Australia (UK format) uses it too: the AUS sends fill
Proof of Loss, Phising and Breach Response Cost, which otc's shorter AUS list leaves blank."""
FRANCE_LIMITS = _BASE_LIMITS + ("Proof of Loss Preparation Expenses",) + _SUBLIMITS
"""AllianzFranceBDX (and the UK Branch of GmbH, which formats like France)."""
SWEDEN_LIMITS = _BASE_LIMITS + (
    "Proof of Loss Preparation Expenses", "Phishing/Impersonation Repair", "Breach Response Cost",
) + _SUBLIMITS
"""AllianzSwedenBDX: no Phising Sublimit, so the send keeps NetSuite's blanks there."""

# Germany report for Allianz (Looker 4440), as the right-hand report's prep renames it: "Looker <name>".
LOOKER_PREFIX = "Looker"
LOOKER_TAX_COLUMNS = {
    "At Tax Amount (Local)": "AT Tax Amount", "Be Tax Amount (Local)": "BE Tax Amount",
    "Bg Tax Amount (Local)": "BG Tax Amount", "Cy Tax Amount (Local)": "CY Tax Amount",
    "De Tax Amount (Local)": "DE Tax Amount", "Dk Tax Amount (Local)": "DK Tax Amount",
    "Es Tax Amount (Local)": "ES Tax Amount", "Fi Tax Amount (Local)": "FI Tax Amount",
    "Fr Tax Amount (Local)": "FR Tax Amount", "Gr Tax Amount (Local)": "GR Tax Amount",
    "Hu Tax Amount (Local)": "HU Tax Amount", "Ie Tax Amount (Local)": "IE Tax Amount",
    "It Tax Amount (Local)": "IT Tax Amount", "Lu Tax Amount (Local)": "LU Tax Amount",
    "Mt Tax Amount (Local)": "MT Tax Amount", "Nl Tax Amount (Local)": "NL Tax Amount",
    "Pt Tax Amount (Local)": "PT Tax Amount", "Sk Tax Amount (Local)": "SK Tax Amount",
}
"""otc's looker_columns_need. Every one is filled (0 when the Looker has nothing for the row)."""
LOOKER_SLOVENIA = ("Si Tax Amount (Local)", "SL Tax Amount")
"""Slovenia, added by hand to the Oct 2026 Germany send as 'SL Tax Amount'; blank unless the Looker has it."""
LOOKER_SUBLIMITS = {
    "System Improvement Sublimit (Local)": "System Improvement Sublimit",
    "Business Interruption Sublimit (Local)": "Business Interruption Sublimit",
}
LOOKER_KEY = "Netsuite ID"
DANISH_TAX_RATE = 0.011
"""Denmark's tax on a Danish policy (1.1% of premium); the Looker leaves it out (see allianz_dnk_danish_tax)."""
FRENCH_TAX_RATE = 0.09
"""France's tax on a French policy (9% of premium); the Looker leaves it out (see allianz_fra_french_tax)."""

# Australia (AUS format): otc AllianzAUSBDX (Emily's GST rule, 2024-09-06).
AUS_TAX_RATE = 0.1
AUS_STATE_COLUMNS = (
    "Australia NSW SD", "Australia QLD SD", "Australia ACT SD", "Australia VIC SD", "Australia NT SD",
    "Australia SA SD", "Australia WA SD", "Australia TAS SD", "Australia Overseas SD",
    "GWP ACT Premium", "GWP NSW Premium", "GWP NT Premium", "GWP Overseas Premium", "GWP QLD Premium",
    "GWP SA Premium", "GWP TAS Premium", "GWP VIC Premium", "GWP WA Premium",
)

EU_DATE_FORMAT = "%m-%d-%y"
"""How NetSuite (and every EU send) writes dates: 10-01-26."""
LONG_DATE_COLUMNS = ("Retroactive Short Date",)
"""Written m/d/yyyy (1/1/1970) in the EU sends, m/d/yy (1/1/70) in the AUS ones."""
AUS_PERCENT_COLUMNS = ("Allianz Quota Share %", "HDI Quota Share %", "Coalition Commission %")
AUS_TEXT_DATE_COLUMNS = ("Retroactive Short Date", "ERP Tail Date")
"""NetSuite writes these m/d/yyyy text, which pipeui keeps as text; the AUS sends show them m/d/yy."""
"""Two decimals in the AUS sends (75.00%); the EU sends keep NetSuite's one decimal (100.0%)."""


# ── helpers (copied: pipeui registers only functions defined in this file) ─────────────────────

def _num(values: pd.Series) -> pd.Series:
    """Numbers from a column that may hold '$1,234', '12.5%', '(100)' or real numbers. Blank → NaN."""
    if pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values):
        return values.astype(float)
    text = values.astype("string").str.strip()
    negative = text.str.startswith("(") & text.str.endswith(")")
    text = text.str.replace(r"[$,%()\s]", "", regex=True)
    out = pd.to_numeric(text, errors="coerce")
    return out.where(~negative.fillna(False), -out)


def _dates(values: pd.Series) -> pd.Series:
    """Dates from NetSuite's 'mm-dd-yy' text, Excel's 'm/d/yy', or real dates. Unparseable → NaT."""
    if pd.api.types.is_datetime64_any_dtype(values):
        return values
    return pd.to_datetime(values.astype("string"), errors="coerce", format="mixed")


def _signed_like(values: pd.Series, tbp: pd.Series) -> pd.Series:
    """``values`` made positive, then negative wherever the premium is negative (otc
    parse_numeric_values / parse_premium_sign)."""
    return values.abs().where(~(tbp < 0), -values.abs())


def _fill_limit(limit: pd.Series, tbp: pd.Series) -> pd.Series:
    """otc BaseBDX.simple_fill_limit: blank / '-' / 'none' / 'no' → 0, '$1,000' → 1000, as a whole
    number carrying the sign of TBP."""
    text = limit.astype("string").fillna("0").str.lower().str.replace("nan", "0").str.strip("$ ")
    text = text.str.replace(",", "").str.replace("-", "0").str.replace("none", "0").str.replace("no", "0")
    whole = pd.to_numeric(text, errors="raise").astype(float).astype(int)
    return _signed_like(whole, tbp)


def _tbp(df: pd.DataFrame) -> pd.Series:
    """The premium otc signs everything by: Total Bound Premium, or Annual Gross Written Premium on
    the AUS format (which has no TBP)."""
    column = "Total Bound Premium" if "Total Bound Premium" in df.columns else "Annual Gross Written Premium"
    return _num(df[column]).fillna(0)


HDI_CANADA_LIMITS = _BASE_LIMITS + ("HDI Limit of Liability",
    "Proof of Loss Preparation Expenses", "Invoice Manipulation Sublimit", "Phising Sublimit", "Phishing Sublimit",
    "Funds Transfer Liability Sublimit", "Criminal Reward Sublimit", "Court Attendance Sublimit", "MPL Sublimit",
)
"""otc HDICanadaBDX's list (its 'Phising' spelling, and the sends' 'Phishing')."""

AC_PREFIX = "AC"
"""What ``allianz_intl_prefix`` puts before every Account Current column."""
UK_FORMAT_PREFIX = "Addr"
"""The AUS UK-format report's prep prefix (shared with the MSIG address join)."""
JOINED_PREFIXES = ("PL ", "Looker ")
"""The prepped right-hand reports' columns, which the gate keeps for later steps."""
MASTER_SEGMENT = "Master Arch Segment"


def _gate(df: pd.DataFrame, subsidiary: str, prefix: str, quota_share: str = "Allianz Quota Share") -> pd.DataFrame:
    """otc MasterFileTab.as_account_current: the Account Current rows whose Internal ID is on the
    month's Master with ``quota_share`` (the carrier's: Allianz, or HDI) > 0 and the country's subsidiary. The subsidiary is
    ``Policy Subsidiary``, or the agency's ``Subsidiary [Agency Customer]`` where that's blank (or 0).

    The Account Current comes in prefixed (``<prefix> <name>``) and the Master raw, under its own
    names. A raw join repeats an Account Current row once per Master row with its Internal ID; a row
    passes when any of them does (otc's ``isin``) and goes out once, in Internal ID order (NetSuite's),
    with the Master's columns dropped (its Arch Segment kept as ``Master Arch Segment``, when the Master
    has one) and the Account Current's names restored.
    """
    lead = f"{prefix} "
    key = f"{lead}Internal ID"
    if quota_share not in df.columns or "Subsidiary [Agency Customer]" not in df.columns:
        raise KeyError(f"The Master isn't joined raw: no '{quota_share}' / 'Subsidiary [Agency Customer]' column")
    agency = df["Subsidiary [Agency Customer]"].astype("string").str.strip()
    if "Policy Subsidiary" in df.columns:
        policy = df["Policy Subsidiary"].astype("string").str.strip()
        # An empty lookup in the Masterfile comes through as 0 (the Sept 2026 Master: 8 Germany rows).
        blank = policy.isna() | policy.isin(["", "0", "0.0"])
        chosen = policy.mask(blank, agency)
    else:
        chosen = agency
    passes = ((_num(df[quota_share]) > 0) & (chosen == subsidiary)).fillna(False).astype(bool)
    ids = set(df.loc[passes, key].dropna())
    out = df[df[key].isin(ids)].drop_duplicates(key)
    segment = out["Arch Segment"] if "Arch Segment" in out.columns else None
    keep = [c for c in out.columns if c.startswith(lead) or c.startswith(JOINED_PREFIXES)]
    out = out[keep].rename(columns={c: c[len(lead):] for c in keep if c.startswith(lead)})
    if segment is not None:
        out[MASTER_SEGMENT] = segment
    return out.sort_values("Internal ID", kind="stable").reset_index(drop=True)


def _limits(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    df = df.copy()
    tbp = _tbp(df)
    for column in dict.fromkeys(columns):
        if column in df.columns:
            df[column] = _fill_limit(df[column], tbp)
    return df


def _is_dates(values: pd.Series) -> bool:
    if pd.api.types.is_datetime64_any_dtype(values):
        return True
    present = values.dropna()
    return values.dtype == object and len(present) > 0 and present.map(
        lambda v: isinstance(v, (datetime.date, pd.Timestamp))).all()


def _is_bools(values: pd.Series) -> bool:
    if pd.api.types.is_bool_dtype(values):
        return True
    present = values.dropna()
    return values.dtype == object and len(present) > 0 and present.map(type).eq(bool).all()


def _date_text(values: pd.Series, long_year: bool, fmt: str | None) -> pd.Series:
    """Dates written back as text: ``fmt`` (strftime), or m/d/yy (m/d/yyyy with ``long_year``)."""
    parsed = pd.to_datetime(values, errors="coerce")

    def one(d):
        if pd.isna(d):
            return None
        if fmt and not long_year:
            return d.strftime(fmt)
        return f"{d.month}/{d.day}/{d:%Y}" if long_year else f"{d.month}/{d.day}/{d:%y}"

    return parsed.map(one).astype("object")


# ── Master gates, one per country (pipeui transforms take only the frame) ─────────────────────

def allianz_intl_prefix(df: pd.DataFrame) -> pd.DataFrame:
    """Every Account Current column renamed 'AC <name>', before the raw Master join, so no Master
    column can collide with (or stand in for) one of the Account Current's. The gate restores the names."""
    return df.rename(columns={c: f"{AC_PREFIX} {c}" for c in df.columns})


def allianz_aus_uk_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """The Australia gate on the UK-format report, whose columns arrive as 'Addr <name>' (its prep,
    shared with the MSIG address join): the month's Master rows with Allianz Quota Share > 0 and
    Policy Subsidiary Coalition AUS, under the UK format's own column names."""
    return _gate(df, AUS_SUBSIDIARY, UK_FORMAT_PREFIX)


def allianz_aus_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz Australia rows: on the Master with Allianz Quota Share > 0 and
    Policy Subsidiary Coalition AUS (falling back to the agency subsidiary)."""
    return _gate(df, AUS_SUBSIDIARY, AC_PREFIX)


def allianz_deu_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz Germany rows: on the Master with Allianz Quota Share > 0 and
    Policy Subsidiary exactly Germany GmbH (not its Denmark / France / Sweden / UK Branch children)."""
    return _gate(df, DEU_SUBSIDIARY, AC_PREFIX)


def allianz_dnk_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz Denmark rows: on the Master with Allianz Quota Share > 0 and
    Policy Subsidiary Germany GmbH : Denmark."""
    return _gate(df, DNK_SUBSIDIARY, AC_PREFIX)


def allianz_fra_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz France rows: on the Master with Allianz Quota Share > 0 and
    Policy Subsidiary Germany GmbH : France."""
    return _gate(df, FRA_SUBSIDIARY, AC_PREFIX)


def allianz_swe_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz Sweden rows: on the Master with Allianz Quota Share > 0 and
    Policy Subsidiary Germany GmbH : Sweden."""
    return _gate(df, SWE_SUBSIDIARY, AC_PREFIX)


def allianz_ukbranch_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz UK Branch of GmbH rows: on the Master with Allianz Quota Share > 0
    and Policy Subsidiary Germany GmbH : UK Branch of GmbH."""
    return _gate(df, UKBRANCH_SUBSIDIARY, AC_PREFIX)


def hdi_aus_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's HDI Australia rows (both the AUS-format and the Canada-format files): on the
    Master with HDI Quota Share > 0 and Policy Subsidiary Coalition AUS (falling back to the agency
    subsidiary), as otc's HDIAUSBDX / HDIAUSCanadaFormatBDX gate them."""
    return _gate(df, AUS_SUBSIDIARY, AC_PREFIX, "HDI Quota Share")


# ── the formatting otc does per country ───────────────────────────────────────────────────────

def allianz_intl_relabel(df: pd.DataFrame) -> pd.DataFrame:
    """otc format_transaction_description: a 'soft delete' goes out as 'Cancellation - Flat' when the
    premium is negative, else 'Endorsement'. On Transaction Description, or on Transaction Type for
    the AUS format (whose Transaction Type holds the description)."""
    df = df.copy()
    column = "Transaction Description" if "Transaction Description" in df.columns else "Transaction Type"
    tbp = _tbp(df)
    description = df[column].astype("string")
    soft = (description == "soft delete").fillna(False)
    description = description.mask(soft & (tbp < 0), "Cancellation - Flat")
    df[column] = description.mask(soft & ~(tbp < 0), "Endorsement").astype("object")
    return df


def allianz_eu_tax_columns(df: pd.DataFrame) -> pd.DataFrame:
    """The EU tax columns from the joined Germany report for Allianz (Looker 4440), as otc's
    Germany / Denmark / France / Sweden classes merge it: 'At Tax Amount (Local)' → 'AT Tax Amount'
    etc., numeric and carrying TBP's sign (0 where the Looker has nothing), plus 'SL Tax Amount'
    (Slovenia) and the System Improvement / Business Interruption sublimits. A column the Account
    Current already has (Denmark's sublimits) keeps the Account Current's values, as in otc's merge.

    A $0 transaction carries no tax: every EU send (Aug–Oct 2026) has 0 there, though the Looker
    sometimes repeats the policy's tax on it (4 Germany rows in Oct 2026)."""
    df = df.copy()
    tbp = _tbp(df)

    def looker(name: str) -> pd.Series:
        column = f"{LOOKER_PREFIX} {name}"
        return df[column] if column in df.columns else pd.Series(pd.NA, index=df.index, dtype="object")

    for source, target in LOOKER_TAX_COLUMNS.items():
        if target not in df.columns:
            df[target] = _signed_like(_num(looker(target)).fillna(0), tbp).where(tbp != 0, 0.0)
    source, target = LOOKER_SLOVENIA
    if target not in df.columns:  # sent blank unless there is a Slovenian tax (Oct 2026 Germany)
        slovenia = _signed_like(_num(looker(target)), tbp)
        df[target] = slovenia.where((slovenia != 0) & (tbp != 0)).astype("object")
    for source, target in LOOKER_SUBLIMITS.items():
        if target not in df.columns:
            df[target] = looker(target)
    return df


def _domestic_tax(df: pd.DataFrame, column: str, rate: float) -> pd.DataFrame:
    """A row with no tax in any column (and a premium) gets ``column`` = ``rate`` × TBP, cents rounded."""
    df = df.copy()
    tbp = _tbp(df)
    taxes = [t for t in LOOKER_TAX_COLUMNS.values() if t in df.columns]
    untaxed = (df[taxes].apply(_num).fillna(0).abs().sum(axis=1) == 0) & (tbp != 0)
    df[column] = _num(df[column]).fillna(0).mask(untaxed, (tbp * rate).round(2))
    return df


def allianz_dnk_danish_tax(df: pd.DataFrame) -> pd.DataFrame:
    """Denmark's own 1.1% tax, which the Germany report for Allianz never carries for a Danish
    policy: a row with no tax in any column gets 'DK Tax Amount' = 1.1% of TBP. Every Denmark send
    fills it by hand that way (Aug and Sept 2026 in DK Tax Amount; Oct 2026 put it under DE Tax Amount)."""
    return _domestic_tax(df, "DK Tax Amount", DANISH_TAX_RATE)


def allianz_fra_french_tax(df: pd.DataFrame) -> pd.DataFrame:
    """France's own 9% tax, which the Germany report for Allianz never carries for a French policy:
    a row with no tax in any column gets 'FR Tax Amount' = 9% of TBP, as the France sends fill it by
    hand (all 7 Sept 2026 rows, 2 of 3 Aug 2026 rows)."""
    return _domestic_tax(df, "FR Tax Amount", FRENCH_TAX_RATE)


def allianz_eu_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc simple_fill_limit over Germany / Denmark's limit list (also used for Australia's UK
    format): blank → 0, whole numbers, TBP's sign."""
    return _limits(df, EU_LIMITS)


def allianz_france_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc simple_fill_limit over France's limit list (France and the UK Branch of GmbH)."""
    return _limits(df, FRANCE_LIMITS)


def allianz_sweden_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc simple_fill_limit over Sweden's limit list (no Phising Sublimit: it stays as NetSuite has it)."""
    return _limits(df, SWEDEN_LIMITS)


def hdi_can_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc HDICanadaBDX on the Canada-format file: NetSuite's stray 'Internal ID.1' dropped, and
    fill_numeric_values + simple_fill_limit over the Canada limit list (blank → 0, whole numbers,
    TBP's sign)."""
    return _limits(df.drop(columns=["Internal ID.1"], errors="ignore"), HDI_CANADA_LIMITS)


def allianz_blank_earned_premium(df: pd.DataFrame) -> pd.DataFrame:
    """Total Earned / Unearned Premium go out blank (otc Germany / Denmark / France; the AUS sends too)."""
    df = df.copy()
    for column in ("Total Earned Premium", "Total Unearned Premium"):
        if column in df.columns:
            df[column] = None
    return df


def _aus_gst_stamp_duty(df: pd.DataFrame, quota_share: str) -> pd.DataFrame:
    """The AUS-format premium math otc's AllianzAUSBDX and HDIAUSBDX share (see the two functions below)."""
    df = df.copy()
    agwp = _num(df["Annual Gross Written Premium"]).fillna(0)
    base = _num(df["Base Premium Amount"]).fillna(0)
    stamp = _num(df["Stamp Duty Total"]).fillna(0)
    df["Annual GST"] = (agwp * AUS_TAX_RATE).round(2)
    df["Premium GST"] = (base * AUS_TAX_RATE).round(2)
    df["Gross Premium Amount"] = (base + df["Premium GST"] + stamp).round(2)
    df["Stamp Duty Total"] = stamp.round(2)
    quota = _num(df[quota_share]).fillna(0)
    for column in AUS_STATE_COLUMNS:
        df[column] = (_signed_like(_num(df[column]).fillna(0), agwp) * quota).round(2)
    return df.drop(columns=[quota_share])


def allianz_aus_gst_stamp_duty(df: pd.DataFrame) -> pd.DataFrame:
    """otc AllianzAUSBDX on the AUS format: Annual GST = 10% of Annual GWP, Premium GST = 10% of the
    Base Premium, Gross Premium = Base + Premium GST + Stamp Duty (before Stamp Duty is rounded), and
    each state's stamp duty / GWP signed by the premium and taken at Allianz's quota share. The
    Allianz Quota Share column is dropped afterwards."""
    return _aus_gst_stamp_duty(df, "Allianz Quota Share")


def hdi_aus_gst_stamp_duty(df: pd.DataFrame) -> pd.DataFrame:
    """otc HDIAUSBDX on the HDI Australia file: the same math as Allianz's AUS format (Annual GST,
    Premium GST, Gross Premium, state stamp duty / GWP signed by the premium), with the states taken
    at the search's HDI Quota Share, which is then dropped.

    Stops the build when a Stamp Duty Total isn't a number (the 11/6/2026 export had
    'ERROR: Invalid Expression' in every row), as otc does: Gross Premium would be wrong."""
    stamp = df["Stamp Duty Total"]
    bad = stamp.notna() & (stamp.astype("string").str.strip() != "") & _num(stamp).isna()
    if bad.any():
        raise ValueError(
            f"HDI AUS 'Stamp Duty Total' has {int(bad.sum())} non-numeric values (e.g. "
            f"{stamp[bad].iloc[0]!r}). Fix the formula in NetSuite saved search 10442 "
            "(HDIAUSAccountCurrentResults) and re-export."
        )
    return _aus_gst_stamp_duty(df, "HDI Quota Share")


def allianz_deu_notes(df: pd.DataFrame) -> pd.DataFrame:
    """The blank 'Notes' column the Germany send leads with (filled by hand when a row needs one)."""
    df = df.copy()
    if "Notes" not in df.columns:
        df["Notes"] = None
    return df


def allianz_intl_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for the New Allianz split: 'Runoff' when the policy is effective before 2026-09-01;
    otherwise '1bn+' when its Arch Segment is Large Market and 'Sub1bn' when not. Arch Segment comes
    from the Master when the Master has it, else from the joined PolicyList ('PL Arch Segment').
    A new-paper row with no segment anywhere goes on Sub1bn (``allianz-intl-bdx transactions`` lists them)."""
    df = df.copy()
    segment = pd.Series(pd.NA, index=df.index, dtype="string")
    for candidate in (df.get(MASTER_SEGMENT), df.get("PL Arch Segment")):
        if candidate is not None:
            text = candidate.astype("string").str.strip()
            segment = segment.mask(segment.isna() | (segment == ""), text)
    effective = _dates(df["Policy Effective Date"])
    runoff = (effective < RUNOFF_BEFORE).fillna(False)
    large = (segment == LARGE_MARKET).fillna(False)
    df["Arch Segment"] = segment.astype("object")  # what the split used (check lists the blanks)
    df["Book"] = BOOK_SUB1BN
    df.loc[large, "Book"] = BOOK_1BN
    df.loc[runoff, "Book"] = BOOK_RUNOFF
    return df


# ── written back the way each send shows it ──────────────────────────────────────────────────

def allianz_eu_formats(df: pd.DataFrame) -> pd.DataFrame:
    """Columns pipeui typed on load, written back as the EU sends show them: dates as NetSuite's
    mm-dd-yy text (Retroactive Short Date m/d/yyyy); TCPA stays a real TRUE/FALSE; any other yes/no
    column pipeui read as a boolean goes back to 'Yes' / 'No'."""
    df = df.copy()
    for column in df.columns:
        values = df[column]
        if _is_bools(values):
            if column != "TCPA":
                df[column] = values.map({True: "Yes", False: "No"}).astype("object")
        elif _is_dates(values):
            df[column] = _date_text(values, column in LONG_DATE_COLUMNS, EU_DATE_FORMAT)
    return df


def allianz_aus_formats(df: pd.DataFrame) -> pd.DataFrame:
    """Columns written back as the AUS sends show them: dates m/d/yy (1/1/70), TCPA 'TRUE' / 'FALSE',
    Insured GST Status 'T' / 'F', other yes/no booleans 'Yes' / 'No', percents with two decimals
    (75.00%). Numbers stay numbers (the files are xlsx), with -0 written as 0."""
    df = df.copy()
    for column in df.columns:
        values = df[column]
        if _is_bools(values):
            words = {"TCPA": ("TRUE", "FALSE"), "Insured GST Status": ("T", "F")}.get(column, ("Yes", "No"))
            df[column] = values.map({True: words[0], False: words[1]}).astype("object")
        elif _is_dates(values) or column in AUS_TEXT_DATE_COLUMNS:
            df[column] = _date_text(_dates(values), False, None).where(values.notna(), None)
        elif column in AUS_PERCENT_COLUMNS:
            pct = _num(values)
            df[column] = pct.map(lambda p: None if pd.isna(p) else f"{p:.2f}%").astype("object")
        elif pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values):
            df[column] = values + 0  # real numbers in the xlsx; + 0 turns -0.0 into 0
    return df


def allianz_aus_uk_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """NetSuite's 'Phising Sublimit' goes out as 'Phishing Sublimit' on the AUS UK-format file (Oct 2026 send)."""
    return df.rename(columns={"Phising Sublimit": "Phishing Sublimit"})
