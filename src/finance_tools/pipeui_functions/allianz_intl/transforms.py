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
  join  PolicyList              AC Internal ID = PL Internal ID   (transformed: PL Insurance Program,
                                                                    PL Multi-National Policy)
  join  Policy Query            AC Coalition Policy Number = PQ Coalition Policy Number
                                (EU only; transformed: PQ *; the gate picks one row per transaction)
  set   "Allianz <country> BDX" <country>_master_gate → allianz_intl_relabel → [allianz_eu_tax_columns]
                                → allianz_<list>_fill_limits → [allianz_aus_gst_stamp_duty]
                                → [allianz_blank_earned_premium] → allianz_intl_book → formats
  select_columns                the latest send's columns, plus ``Book``
  check allianz_sublimits_within_aggregate_limit (validations.py; EU only)

Outputs: one file per ``Book``, the user's "New Allianz" split (2026-11-06; Insurance Program and
Multi-National since 2026-12-03, checked against every split file sent for Oct 2026), first match wins:
a Multi-National policy goes on the IIP1bn+ file; else a policy effective before ``RUNOFF_BEFORE``
on Runoff; else Insurance Program = Large Market on 1bn+; everything else on Sub1bn (Australia too).
Arch Segment isn't used. The split is international only (Allianz US starts its new paper 7/13/2026).
"""
import datetime
import math

import pandas as pd

# Policies effective before this go on the Runoff file (Sept 2026 "New Allianz" split: every Runoff
# row is effective on or before 2026-08-31, every Sub1bn / 1bn+ row on or after 2026-09-01).
RUNOFF_BEFORE = pd.Timestamp(2026, 9, 1)
LARGE_MARKET = "Large Market"
BOOK_RUNOFF, BOOK_SUB1BN, BOOK_1BN = "Runoff", "Sub1bn", "1bn+"
BOOK_MN = "IIP1bn+"
"""Multi-National policies (the Oct 2026 UK Branch send's file name); ahead of every other book."""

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
UK_SUBSIDIARY = f"{_PARENT} : Coalition Risk Solutions Ltd."
"""Allianz UK (Day 5, search 6548): otc AllianzUKBDX's subsidiary; also Hartford UK's."""
US_SUBSIDIARY = _PARENT
"""Coalition, Inc itself: Chaucer, Fortegra, MSIG US (otc Subsidiaries.us)."""
CANADA_SUBSIDIARY = f"{_PARENT} : Coalition Insurance Solutions Canada Inc."
"""HDI Canada (otc Subsidiaries.canada)."""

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

# Allianz UK: the STM Limits report (prepped to "Lim <name>") and the Customer Type list
# (``finance-tools allianz-intl-bdx customer-type``, columns "CT <name>") are joined for it.
UK_LIMITS_PREFIX = "Lim"
UK_CUSTOMER_PREFIX = "CT"
UK_STM_FIELDS = (
    "Surplus 3.0", "Breach Response Separate Limit", "DBI Security Failure", "DBI Voluntary Shutdown",
    "DBI Systems Failure", "Contingent Business Interruption (CBI)", "CBI Security Failure", "CBI System Failure",
    "CBI Voluntary Shutdown", "CBI Non IT Security Failure", "CBI Non IT System Failure", "Missed Bid",
    "Corrective Action Plan", "Enhanced Privacy", "Per Event Limit", "Non-IT Vendor CBI",
    "Anyone Claim (Unlimited Reinstatements)", "Run-Off", "Run-Off Start Date", "Run-Off End Date",
    "Data Recovery and Computer Replacement Costs",
)
"""The STM Limits columns otc AllianzUKBDX adds (``SURPLUS_3_0_UK_FIELDS``), in the send's order."""
UK_LIMITS = EU_LIMITS + (
    "Breach Response Separate Limit", "DBI Security Failure", "DBI Voluntary Shutdown", "DBI Systems Failure",
    "Contingent Business Interruption (CBI)", "CBI Security Failure", "CBI System Failure", "CBI Voluntary Shutdown",
    "CBI Non IT Security Failure", "CBI Non IT System Failure", "Missed Bid", "Corrective Action Plan",
    "Enhanced Privacy", "Per Event Limit", "Non-IT Vendor CBI", "Data Recovery and Computer Replacement Costs",
)
"""AllianzUKBDX's limit list: the Account Current's limits plus the STM Surplus 3.0 ones, no quota
share. Non-IT Vendor CBI and Data Recovery aren't on otc's list, but every Oct 2026 row went out 0."""
UK_CLASSIFICATION = "Uk Company Classification"
UK_CLASSIFICATION_DEFAULT = "Other"
"""A transaction the Customer Type look doesn't classify (Oct 2026 send: 844 of 1,249)."""
UK_PRIMARY, UK_EXCESS = "Primary", "Excess"
UK_PER_EVENT = "Per Event Limit"
UK_QUOTA_SHARE = "Allianz Quota Share %"

# Policy Query (Snowflake carrier premium BDX), as the right-hand report's prep renames it: "PQ <name>".
PQ_PREFIX = "PQ"
EU_TAX_COLUMNS = (
    "AT Tax Amount", "BE Tax Amount", "BG Tax Amount", "CY Tax Amount", "DE Tax Amount", "DK Tax Amount",
    "ES Tax Amount", "FI Tax Amount", "FR Tax Amount", "GR Tax Amount", "HU Tax Amount", "IE Tax Amount",
    "IT Tax Amount", "LU Tax Amount", "MT Tax Amount", "NL Tax Amount", "PT Tax Amount", "SK Tax Amount",
)
"""otc's looker_columns_need. Every one is filled (0 when Policy Query has nothing for the row)."""
PQ_TAX_COLUMNS = {f"{t[:2]}_TAX_AMOUNT": t for t in EU_TAX_COLUMNS}
"""Policy Query column → send column ('DE_TAX_AMOUNT' → 'DE Tax Amount')."""
SLOVENIA_TAX = "SL Tax Amount"
"""Slovenia, added by hand to the Oct 2026 sends. Neither Snowflake query has it: sent blank (user, 2026-12-03)."""
PQ_SUBLIMITS = {
    "SYSTEM_IMPROVEMENT_SUBLIMIT": "System Improvement Sublimit",
    "BUSINESS_INTERRUPTION_SUBLIMIT": "Business Interruption Sublimit",
}
PQ_FIELDS = {
    "NETSUITE_TRANSACTION_ID": "Netsuite Transaction ID",
    "COALITION_POLICY_NUMBER": "Coalition Policy Number",
    "POLICY_TRANSACTION_AT": "Transaction At",
    "PREMIUM": "Premium",
}
"""What the EU reports read from Policy Query, besides the taxes and sublimits."""
PQ_MATCH = "PQ Match"
"""The gate's note on the Policy Query row a transaction got: 'transaction' (its own row, by External
ID = NETSUITE_TRANSACTION_ID), 'policy' (the policy's latest row), or blank (the policy isn't in it)."""
PREMIUM_TIE_TOLERANCE = 1.0
"""How far |Policy Query PREMIUM| may be from |Total Bound Premium| and still count as the transaction's own."""
DANISH_TAX_RATE = 0.011
"""Denmark's tax on a Danish policy (1.1% of premium); Policy Query leaves it out (see allianz_dnk_danish_tax)."""
FRENCH_TAX_RATE = 0.09
"""France's tax on a French policy (9% of premium); Policy Query leaves it out (see allianz_fra_french_tax)."""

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


def _yes(values: pd.Series) -> pd.Series:
    """Yes / True / T / Y (any case, or a real boolean) → True; anything else, blank included → False."""
    text = values.astype("string").str.strip().str.lower()
    return text.isin(["yes", "true", "t", "y"]).fillna(False).astype(bool)


def _first_present(*candidates):
    """Per row, the first non-blank value among the candidate columns (None candidates skipped),
    blank → NA; None when there are no candidates."""
    out = None
    for candidate in candidates:
        if candidate is None:
            continue
        text = candidate.astype("string").str.strip()
        out = text if out is None else out.mask(out.isna() | (out == ""), text)
    return None if out is None else out.mask(out == "")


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


PREMIUM_COLUMNS = ("Total Bound Premium", "Annual Gross Written Premium", "Total Gross Written Premium (GWP)")
"""What otc signs a report's limits by, the first one the report has: Total Bound Premium; Annual
GWP on the AUS format; Total GWP on Chaucer's search (neither of those has a TBP)."""


def _tbp(df: pd.DataFrame) -> pd.Series:
    """The premium otc signs everything by (``PREMIUM_COLUMNS``, the first the report has)."""
    column = next((c for c in PREMIUM_COLUMNS if c in df.columns), PREMIUM_COLUMNS[0])
    return _num(df[column]).fillna(0)


HARTFORD_LIMITS = (
    "Aggregate Total Limit", "Total Limit", "HDI Limit of Liability", "SIR / Attachment Point",
    "Network and Information Security", "Regulatory Fines and Penalties", "Multimedia Content",
    "PCI Fines and Assessments", "Breach Response", "Breach Response Costs Sublimit", "Crisis Management and Public",
    "Cyber Extortion", "Business Interruption And Extra", "Digital Asset Restoration", "Funds Transfer Fraud",
    "Reputation Repair", "BI/PD - Third Party", "BI/PD - First Party", "Pollution", "Systems Integrity Restoration",
    "Computer Replacement", "Technology E&O", "Service Fraud", "Proof of Loss Preparation Expenses Sublimit",
    "Court Attendance Sublimit", "Criminal Reward Sublimit", "Funds Transfer Liability Sublimit", "Phishing Sublimit",
    "Invoice Manipulation Sublimit", "Reputational Harm Loss", "Breach Response Costs",
    "Crisis Management and Public Relationship", "Business Interruption And Extra Expense",
    "Proof of Loss Preparation Expenses", "MPL Sublimit",
)
"""otc HartfordUKBDX's list, exactly (its 'HDI Limit of Liability' included): only these are filled,
so any other limit column keeps NetSuite's value (blank stays blank)."""
HDI_CANADA_LIMITS = HARTFORD_LIMITS + (
    "Phising Sublimit",
    # [otc 2026.11.09] Surplus 3.0 coverages in HDICanadaResults that were going out blank
    "Data Recovery and Computer Replacement Costs", "Breach Response Separate Limit", "DBI Security Failure",
    "DBI Voluntary Shutdown", "DBI Systems Failure", "Contingent Business Interruption (CBI)", "CBI Security Failure",
    "CBI System Failure", "CBI Voluntary Shutdown", "CBI Non IT Security Failure", "CBI Non IT System Failure",
    "Missed Bid", "Enhanced Privacy",
)
"""otc HDICanadaBDX's list, exactly: Hartford's plus its 'Phising' spelling and the Surplus 3.0 coverages."""

AC_PREFIX = "AC"
"""What ``allianz_intl_prefix`` puts before every Account Current column."""
UK_FORMAT_PREFIX = "Addr"
"""The AUS UK-format report's prep prefix (shared with the MSIG address join)."""
JOINED_PREFIXES = ("PL ", "PQ ", f"{UK_LIMITS_PREFIX} ", f"{UK_CUSTOMER_PREFIX} ")
"""The prepped right-hand reports' columns, which the gate keeps for later steps."""
MASTER_PROGRAM = "Master Insurance Program"
MASTER_MULTINATIONAL = "Master Multi-National Policy"
MASTER_KEPT = {"Insurance Program": MASTER_PROGRAM, "Multi-National Policy": MASTER_MULTINATIONAL}
"""The Master columns the gate keeps (renamed) for the split."""


def _id_text(values: pd.Series) -> pd.Series:
    """IDs compared as text: 12345, 12345.0 and ' 12345' all → '12345'."""
    return values.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)


def _pick_policy_query_row(df: pd.DataFrame, lead: str) -> pd.DataFrame:
    """Orders the joined rows so each transaction's best Policy Query row comes first: its own row
    (``<lead>External ID`` = ``PQ Netsuite Transaction ID``), then the policy's rows with a premium,
    newest ``PQ Transaction At`` first. Policy Query also has a row per later change of the policy
    with PREMIUM 0 (and no transaction ID), which can't price a transaction (Oct 2026: 9 Germany
    cancellations). Adds ``PQ_MATCH``. Unchanged when Policy Query isn't joined."""
    pq_id, pq_at = f"{PQ_PREFIX} Netsuite Transaction ID", f"{PQ_PREFIX} Transaction At"
    if pq_id not in df.columns:
        return df
    df = df.copy()
    own = (_id_text(df[pq_id]) == _id_text(df[f"{lead}External ID"])).fillna(False)
    pq_policy = f"{PQ_PREFIX} Coalition Policy Number"
    has_row = df[pq_policy].notna() if pq_policy in df.columns else df[pq_id].notna()
    df[PQ_MATCH] = pd.Series(pd.NA, index=df.index, dtype="object")
    df.loc[has_row, PQ_MATCH] = "policy"
    df.loc[own, PQ_MATCH] = "transaction"
    at = pd.to_datetime(df[pq_at].astype("string"), errors="coerce", format="mixed", utc=True) \
        if pq_at in df.columns else pd.Series(pd.NaT, index=df.index)  # Snowflake's '… 09:39:33.062 Z
    priced = (_num(df[f"{PQ_PREFIX} Premium"]).abs() > 0).fillna(False) if f"{PQ_PREFIX} Premium" in df.columns \
        else pd.Series(False, index=df.index)
    order = pd.DataFrame({"own": own.astype(int), "priced": priced.astype(int), "at": at}, index=df.index)
    order = order.sort_values(["own", "priced", "at"], ascending=[False, False, False], na_position="last",
                              kind="stable")
    return df.loc[order.index]


def _gate(df: pd.DataFrame, subsidiary: str, prefix: str, quota_share: str = "Allianz Quota Share",
          row_key: str | None = None) -> pd.DataFrame:
    """otc MasterFileTab.as_account_current: the Account Current rows whose Internal ID is on the
    month's Master with ``quota_share`` (the carrier's: Allianz, or HDI) > 0 and the country's subsidiary. The subsidiary is
    ``Policy Subsidiary``, or the agency's ``Subsidiary [Agency Customer]`` where that's blank (or 0).

    The Account Current comes in prefixed (``<prefix> <name>``) and the Master raw, under its own
    names. A raw join repeats an Account Current row once per Master row with its Internal ID; a row
    passes when any of them does (otc's ``isin``) and goes out once, in Internal ID order (NetSuite's),
    with the Master's columns dropped (its Insurance Program / Multi-National Policy kept under the
    ``MASTER_KEPT`` names, when the Master has them) and the Account Current's names restored.

    With Policy Query joined (by policy number, so every row of the policy comes along) the row kept
    is the transaction's own (External ID = PQ Netsuite Transaction ID), else the policy's latest
    (``_pick_policy_query_row``).

    ``row_key`` (an Account Current column, unprefixed) is for a file with several rows per Internal ID
    (Zurich's Looker reports): each row goes out once, in ``row_key`` order. otc's resolver also works
    with only one of the two subsidiary columns (the MPL Master has no agency subsidiary).
    """
    lead = f"{prefix} "
    key = f"{lead}Internal ID"
    has_agency = "Subsidiary [Agency Customer]" in df.columns
    if quota_share not in df.columns or not (has_agency or "Policy Subsidiary" in df.columns):
        raise KeyError(f"The Master isn't joined raw: no '{quota_share}' / 'Subsidiary [Agency Customer]' column")
    agency = (df["Subsidiary [Agency Customer]"].astype("string").str.strip() if has_agency
              else pd.Series(pd.NA, index=df.index, dtype="string"))
    if "Policy Subsidiary" in df.columns:
        policy = df["Policy Subsidiary"].astype("string").str.strip()
        # An empty lookup in the Masterfile comes through as 0 (the Sept 2026 Master: 8 Germany rows).
        blank = policy.isna() | policy.isin(["", "0", "0.0"])
        chosen = policy.mask(blank, agency)
    else:
        chosen = agency
    passes = ((_num(df[quota_share]) > 0) & (chosen == subsidiary)).fillna(False).astype(bool)
    ids = set(df.loc[passes, key].dropna())
    out = df[df[key].isin(ids)]
    out = _pick_policy_query_row(out, lead).drop_duplicates(f"{lead}{row_key}" if row_key else key)
    kept = {name: out[column] for column, name in MASTER_KEPT.items() if column in out.columns}
    keep = [c for c in out.columns if c.startswith(lead) or c.startswith(JOINED_PREFIXES)]
    out = out[keep].rename(columns={c: c[len(lead):] for c in keep if c.startswith(lead)})
    for name, values in kept.items():
        out[name] = values
    return out.sort_values(row_key or "Internal ID", kind="stable").reset_index(drop=True)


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


def allianz_uk_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Allianz UK rows: on the Master with Allianz Quota Share > 0 and Policy
    Subsidiary Coalition Risk Solutions Ltd. (falling back to the agency subsidiary)."""
    return _gate(df, UK_SUBSIDIARY, AC_PREFIX)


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
    """The EU tax columns and the System Improvement / Business Interruption sublimits from the
    joined Policy Query row the gate picked (``PQ <name>``), as otc's Germany / Denmark / France /
    Sweden classes merged them from the Looker: 'AT Tax Amount' … 'SK Tax Amount', numeric and
    carrying TBP's sign (0 where Policy Query has nothing), plus a blank 'SL Tax Amount' (Slovenia,
    which Policy Query doesn't have). A column the Account Current already has (Denmark's
    sublimits) keeps the Account Current's values, as in otc's merge.

    Taxes tie to the premium. A transaction's own Policy Query row whose PREMIUM is its Total Bound
    Premium (±``PREMIUM_TIE_TOLERANCE``) gives its taxes as they are; any other row (endorsements and
    cancellations aren't in Policy Query, so they get the policy's latest row) is scaled by |TBP| ÷
    |PREMIUM|. That reproduces every Oct 2026 EU send (flat cancels, reinstatements, and the
    Germany 10879461 endorsement worked by hand: 2,214.07 × 639 / 11,653 = 121.41).

    A $0 transaction carries no tax: every EU send (Aug–Oct 2026) has 0 there."""
    df = df.copy()
    tbp = _tbp(df)

    def pq(name: str) -> pd.Series:
        column = f"{PQ_PREFIX} {name}"
        return df[column] if column in df.columns else pd.Series(pd.NA, index=df.index, dtype="object")

    premium = _num(pq("Premium")).abs()
    own = pq(PQ_MATCH[len(PQ_PREFIX) + 1:]) == "transaction"
    ties = own.fillna(False) & ((premium - tbp.abs()).abs() <= PREMIUM_TIE_TOLERANCE).fillna(False)
    scale = (tbp.abs() / premium.where(premium != 0)).fillna(0.0)
    scale = scale.mask(ties, 1.0)
    for target in EU_TAX_COLUMNS:
        if target not in df.columns:
            tax = (_num(pq(target)).fillna(0) * scale).round(2)
            df[target] = _signed_like(tax, tbp).where(tbp != 0, 0.0)
    if SLOVENIA_TAX not in df.columns:
        df[SLOVENIA_TAX] = pd.Series(pd.NA, index=df.index, dtype="object")
    for target in PQ_SUBLIMITS.values():
        if target not in df.columns:
            df[target] = pq(target)
    return df


def _domestic_tax(df: pd.DataFrame, column: str, rate: float) -> pd.DataFrame:
    """A row with no tax in any column (and a premium) gets ``column`` = ``rate`` × TBP, cents rounded half up."""
    df = df.copy()
    tbp = _tbp(df)
    taxes = [t for t in EU_TAX_COLUMNS if t in df.columns]
    untaxed = (df[taxes].apply(_num).fillna(0).abs().sum(axis=1) == 0) & (tbp != 0)
    # Excel's ROUND, as the sends were worked: half a cent rounds away from zero (3275.5 × 1.1% → 36.03)
    tax = tbp * rate
    cents = (tax.abs() * 100 + 0.5 + 1e-9).apply(math.floor) / 100
    df[column] = _num(df[column]).fillna(0).mask(untaxed, cents.where(tax >= 0, -cents))
    return df


def allianz_dnk_danish_tax(df: pd.DataFrame) -> pd.DataFrame:
    """Denmark's own 1.1% tax, which Policy Query (like the Looker before it) never carries for a
    Danish policy: a row with no tax in any column gets 'DK Tax Amount' = 1.1% of TBP. Every Denmark send
    fills it by hand that way (Aug and Sept 2026 in DK Tax Amount; Oct 2026 put it under DE Tax Amount)."""
    return _domestic_tax(df, "DK Tax Amount", DANISH_TAX_RATE)


def allianz_fra_french_tax(df: pd.DataFrame) -> pd.DataFrame:
    """France's own 9% tax, which Policy Query (like the Looker before it) never carries for a French policy:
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


def allianz_uk_joined_columns(df: pd.DataFrame) -> pd.DataFrame:
    """otc AllianzUKBDX's two lookups, from the joined reports: the 21 STM Surplus 3.0 columns
    (``Lim <name>``, on Internal ID; blank where the policy has no limits row) and
    'Uk Company Classification' from the Customer Type list (``CT <name>``, on External ID =
    Transaction ID). The Oct 2026 send has no blank classification: anything unclassified, matched
    or not, goes out 'Other'."""
    df = df.copy()
    for name in UK_STM_FIELDS:
        joined = f"{UK_LIMITS_PREFIX} {name}"
        df[name] = df[joined] if joined in df.columns else pd.Series(pd.NA, index=df.index, dtype="object")
    joined = f"{UK_CUSTOMER_PREFIX} {UK_CLASSIFICATION}"
    values = df[joined] if joined in df.columns else pd.Series(pd.NA, index=df.index, dtype="object")
    text = values.astype("string").str.strip()
    df[UK_CLASSIFICATION] = text.mask(text.isna() | (text == ""), UK_CLASSIFICATION_DEFAULT).astype("object")
    return df


def allianz_uk_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc simple_fill_limit over Allianz UK's limits (the Account Current's and the STM Surplus 3.0
    ones): blank → 0, whole numbers, TBP's sign, with no quota share — except 'Per Event Limit',
    which goes out at Allianz's share (× Allianz Quota Share %). otc writes it at 100%; the Aug, Sept
    and Oct 2026 sends were all edited to the share by hand (1,000,000 → 500,000 at 50%)."""
    df = _limits(df, UK_LIMITS)
    if UK_PER_EVENT in df.columns and UK_QUOTA_SHARE in df.columns:
        share = _num(df[UK_QUOTA_SHARE]).fillna(0) / 100
        df[UK_PER_EVENT] = (df[UK_PER_EVENT] * share).round().astype(int)
    return df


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


# ── Day 10 carriers otc builds outside Allianz: Hartford UK, HDI Canada, Chaucer, MSIG US, Fortegra ──
# Ported from otc src/carrier/bdx.py (HartfordUKBDX, HDICanadaBDX, ChaucerBDX, MSIGUSBDX, FortegraBDX).
# They ride on the same wiring as the Allianz international reports (prefix → raw Master join → gate),
# with their own quota share and subsidiary; Chaucer / Fortegra / MSIG US also join the STM Limits
# report prepped to "Lim <name>" (Allianz UK's prep), which otc merges on Internal ID.

CHAUCER_LIMITS = (
    'Aggregate Total Limit', 'Total Limit', 'Chaucer Limit of Liability', 'SIR', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Breach Response Costs Sublimit', 'Crisis Management and Public', 'Business Interruption And Extra',
    'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party',
    'BI/PD - First Party', 'Pollution', 'Systems Integrity Restoration', 'Computer Replacement', 'Technology E&O',
    'Service Fraud', 'Proof of Loss Preparation Expenses Sublimit', 'Court Attendance Sublimit',
    'Criminal Reward Sublimit', 'Funds Transfer Liability Sublimit', 'Invoice Manipulation Sublimit',
    'Reputational Harm Loss', 'Breach Response Costs', 'Crisis Management and Public Relationship',
    'Ransomware and Cyber Extortion', 'Business Interruption And Extra Expense',
    'Proof of Loss Preparation Expenses', 'Phishing/Impersonation Repair', 'MPL Sublimit',
    'System Integrity Restoration', 'Breach Response Cost', 'Breach Response Separate Limit',
    'DBI Security Failure', 'DBI Voluntary Shutdown', 'DBI Systems Failure',
    'Contingent Business Interruption (CBI)', 'CBI Security Failure', 'CBI System Failure',
    'CBI Voluntary Shutdown', 'CBI Non IT Security Failure', 'CBI Non IT System Failure', 'Missed Bid',
    'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit', 'Data Recovery and Computer Replacement Costs',
)
"""otc ChaucerBDX: filled, then × Chaucer % (once: otc applied five of them twice until 2026-11-20)."""
MSIG_US_STM_FIELDS = ("CBI Non IT System Failure", "Data Recovery and Computer Replacement Costs")
"""The only STM Limits columns otc MSIGUSBDX merges (its search carries the other Surplus 3.0 limits)."""
MSIG_US_NEW_LIMITS = (
    'Breach Response Separate Limit', 'DBI Security Failure', 'DBI Voluntary Shutdown', 'DBI Systems Failure',
    'Contingent Business Interruption (CBI)', 'CBI Security Failure', 'CBI System Failure',
    'CBI Voluntary Shutdown', 'CBI Non IT Security Failure', 'CBI Non IT System Failure', 'Missed Bid',
    'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit', 'Data Recovery and Computer Replacement Costs',
)
"""otc MSIGUSBDX's Surplus 3.0 limits: filled, then × MSIG Quota Share %."""
FORTEGRA_LIMITS = (
    'Network and Information Security', 'Regulatory Fines and Penalties', 'Multimedia Content',
    'PCI Fines and Assessments', 'Breach Response', 'Breach Response Costs',
    'Crisis Management and Public Relationship', 'Ransomware and Cyber Extortion',
    'Business Interruption And Extra Expense', 'Digital Asset Restoration', 'Funds Transfer Fraud',
    'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution', 'Systems Integrity Restoration',
    'Computer Replacement', 'Technology E&O', 'Service Fraud', 'Court Attendance Sublimit',
    'Criminal Reward Sublimit', 'Funds Transfer Liability Sublimit', 'Invoice Manipulation Sublimit',
    'Phishing/Impersonation Repair', 'Proof of Loss Preparation Expenses Sublimit', 'Reputational Harm Loss',
    'Total Limit', 'Fortegra Limit of Liability', 'SIR', 'Breach Response Separate Limit', 'DBI Security Failure',
    'DBI Voluntary Shutdown', 'DBI Systems Failure', 'Contingent Business Interruption (CBI)',
    'CBI Security Failure', 'CBI System Failure', 'CBI Voluntary Shutdown', 'CBI Non IT Security Failure',
    'CBI Non IT System Failure', 'Missed Bid', 'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit',
    'Data Recovery and Computer Replacement Costs',
)
"""otc FortegraBDX: each filled, plus a 'Fortegra <limit>' copy × Fortegra %."""
FORTEGRA_LOB_PROGRAMS = {
    "large market": "Large Market", "middle market program": "Middle Market", "smb program": "SME",
    "us cyber mpl sme": "Cyber Liability", "us cyber mpl excess sme": "Cyber Liability",
    "us cyber mpl excess mm": "Middle Market",
}
"""Fortegra's requested LOB mapping (otc _lob_code_generation); any other program → 'ERROR'."""
MPL_PREFIX = "MPL"
"""MPL - Premium Breakdown as Allianz US's ``mpl_premium_by_policy`` shapes it: MPL Policy Number / MPL Premium."""
CHAUCER_SPLIT_FROM = pd.Timestamp(2025, 10, 1)
CHAUCER_POST_JULY_2024, CHAUCER_POST_OCT_2025 = "Post July 2024", "Post October 2025"
HARTFORD_PRIMARY, HARTFORD_EXCESS = "Primary", "Excess"
HDI_BOOK, HDI_GLOBAL_SE_BOOK = "HDI", "Global SE"
MSIG_US_MAIN, MSIG_US_NY = "Main", "NY"
JOINED_PREFIXES = JOINED_PREFIXES + (f"{MPL_PREFIX} ",)


def _pct(values: pd.Series) -> pd.Series:
    """otc _quota_converter / format_percentage_to_float: '35.0%' (or 35) → 0.35; blank → NaN."""
    return _num(values) / 100


def _stm_columns(df: pd.DataFrame, fields: tuple[str, ...]) -> pd.DataFrame:
    """otc's ``merge(pull_limit_saved_search(only_surplus_3=True), on='Internal ID', how='left')``:
    the joined STM Limits columns (``Lim <name>``) under their own names, blank where the policy has
    no limits row."""
    df = df.copy()
    for name in fields:
        joined = f"{UK_LIMITS_PREFIX} {name}"
        df[name] = df[joined] if joined in df.columns else pd.Series(pd.NA, index=df.index, dtype="object")
    return df


def _relabel_soft_delete(description: pd.Series, premium: pd.Series, cancel_mod: bool = True) -> pd.Series:
    """otc format_transaction_description: 'soft delete' → 'Cancellation - Flat' when the premium is
    negative (unless ``cancel_mod`` is off), else 'Endorsement'."""
    text = description.astype("string")
    soft = (text == "soft delete").fillna(False)
    if cancel_mod:
        text = text.mask(soft & (premium < 0), "Cancellation - Flat")
    return text.mask(soft & ~((premium < 0) & cancel_mod), "Endorsement").astype("object")


def hartford_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Hartford UK rows: on the Master with Hartford Quota Share > 0 and Policy
    Subsidiary Coalition Risk Solutions Ltd. (falling back to the agency subsidiary), as otc's
    HartfordUKBDX gates them."""
    return _gate(df, UK_SUBSIDIARY, AC_PREFIX, "Hartford Quota Share")


def hartford_fill_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc HartfordUKBDX: fill_numeric_values + simple_fill_limit over its list (blank → 0, whole
    numbers, TBP's sign). No quota share: the search already gives Hartford's figures."""
    return _limits(df, HARTFORD_LIMITS)


def hartford_layer_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for the two files Hartford is sent: Excess when Excess Layer > 0, else Primary (the
    Oct 2026 send's Primary / Excess files, split by hand from otc's one file)."""
    df = df.copy()
    excess = (_num(df["Excess Layer"]).fillna(0) > 0) if "Excess Layer" in df.columns \
        else pd.Series(False, index=df.index)
    df["Book"] = pd.Series(HARTFORD_PRIMARY, index=df.index).mask(excess, HARTFORD_EXCESS)
    return df


def hdi_can_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's HDI Canada rows: Market isn't AUSTRALIA (otc splits HDICanadaResults on
    Market; the Australia rows are HDI AUS's), on the Master with HDI Quota Share > 0 and Policy
    Subsidiary Coalition Insurance Solutions Canada Inc. (falling back to the agency subsidiary)."""
    market = f"{AC_PREFIX} Market"
    if market in df.columns:
        df = df[~(df[market].astype("string").str.strip() == "AUSTRALIA").fillna(False)]
    return _gate(df, CANADA_SUBSIDIARY, AC_PREFIX, "HDI Quota Share")


def hdi_can_global_se_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for the two files HDI Canada is sent: 'Global SE' where the search's HDI Global SE is
    Yes, else 'HDI' (the Oct 2026 send's (Global SE) / (HDI) files: 1,495 / 82, split on exactly that)."""
    df = df.copy()
    global_se = _yes(df["HDI Global SE"]) if "HDI Global SE" in df.columns else pd.Series(False, index=df.index)
    df["Book"] = pd.Series(HDI_BOOK, index=df.index).mask(global_se, HDI_GLOBAL_SE_BOOK)
    return df


def chaucer_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Chaucer rows: on the Master with Chaucer Quota Share > 0 and Policy
    Subsidiary Coalition, Inc (falling back to the agency subsidiary)."""
    return _gate(df, US_SUBSIDIARY, AC_PREFIX, "Chaucer Quota Share")


def chaucer_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc ChaucerBDX: the STM Surplus 3.0 columns merged on Internal ID; each limit on its list filled
    (blank → 0, whole numbers, signed by Total GWP) and then × Chaucer % once; a 'soft delete' relabelled
    by GWP's sign; NetSuite's repeated 'Reputational Harm Loss' dropped."""
    df = _stm_columns(df, UK_STM_FIELDS)
    gwp = _tbp(df)
    share = _pct(df["Chaucer %"]).fillna(0) if "Chaucer %" in df.columns else pd.Series(0.0, index=df.index)
    for column in dict.fromkeys(CHAUCER_LIMITS):
        if column in df.columns:
            df[column] = _fill_limit(df[column], gwp) * share
    df["Transaction Description"] = _relabel_soft_delete(df["Transaction Description"], gwp)
    return df.drop(columns=["Reputational Harm Loss.1", "Reputational Harm Loss_1"], errors="ignore")


def chaucer_date_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for Chaucer's two files: 'Post October 2025' for policies effective on or after
    2025-10-01, else 'Post July 2024' (the Oct 2026 send: 165 / 6, split by hand from otc's file)."""
    df = df.copy()
    later = (_dates(df["Policy Effective Date"]) >= CHAUCER_SPLIT_FROM).fillna(False)
    df["Book"] = pd.Series(CHAUCER_POST_JULY_2024, index=df.index).mask(later, CHAUCER_POST_OCT_2025)
    return df


def msig_us_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's MSIG US rows: on the Master with MSIG Quota Share > 0 and Policy Subsidiary
    Coalition, Inc (falling back to the agency subsidiary)."""
    return _gate(df, US_SUBSIDIARY, AC_PREFIX, "MSIG Quota Share")


def msig_us_limits(df: pd.DataFrame) -> pd.DataFrame:
    """otc MSIGUSBDX: CBI Non IT System Failure and Data Recovery from the STM Limits report; a 'soft
    delete' relabelled by TBP's sign; System Integrity Restoration filled; the Surplus 3.0 limits
    filled and × MSIG Quota Share %."""
    df = _stm_columns(df, MSIG_US_STM_FIELDS)
    tbp = _tbp(df)
    df["Transaction Description"] = _relabel_soft_delete(df["Transaction Description"], tbp)
    if "System Integrity Restoration" in df.columns:
        df["System Integrity Restoration"] = _fill_limit(df["System Integrity Restoration"], tbp)
    share = _num(df["MSIG Quota Share %"])
    for column in MSIG_US_NEW_LIMITS:
        if column in df.columns:
            df[column] = _fill_limit(df[column], tbp) * share
    return df


def msig_us_ny_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for MSIG US's two files: 'NY' (the Transverse file) where Insured State is NY, else
    'Main' (the Oct 2026 send: 3 / 1, split by hand from otc's file)."""
    df = df.copy()
    ny = (df["Insured State"].astype("string").str.strip() == "NY").fillna(False)
    df["Book"] = pd.Series(MSIG_US_MAIN, index=df.index).mask(ny, MSIG_US_NY)
    return df


MASTER_COLUMNS_PREFIX = "Master "
"""The Master report's transformed output (Allianz US's ``allianz_master_columns``): Master Internal ID,
Master Subsidiary (Policy Subsidiary, else the agency's), Master <carrier> Quota Share, …"""


def _master_columns_gate(df: pd.DataFrame, quota_share: str, subsidiary: str) -> pd.DataFrame:
    """otc's Master gate for a report too big to prefix in Python (pipeui's worker time limit): the
    Account Current joined, under its own names, to the Master report's transformed output (one row per
    Internal ID, so the join adds no rows), and already cut in SQL to rows with a quota share. Keeps the
    rows with ``Master <quota_share>`` > 0 and Master Subsidiary = ``subsidiary``, drops the Master
    columns, in Internal ID order."""
    share = _num(df[f"{MASTER_COLUMNS_PREFIX}{quota_share}"])
    chosen = df[f"{MASTER_COLUMNS_PREFIX}Subsidiary"].astype("string").str.strip()
    passes = ((share > 0) & (chosen == subsidiary)).fillna(False).astype(bool)
    out = df[passes].drop_duplicates("Internal ID")
    out = out[[c for c in out.columns if not c.startswith(MASTER_COLUMNS_PREFIX)]]
    return out.sort_values("Internal ID", kind="stable").reset_index(drop=True)


def fortegra_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Fortegra rows: on the Master with Fortegra Quota Share > 0 and Policy
    Subsidiary Coalition, Inc (falling back to the agency subsidiary). Fortegra's search is full
    history (288k rows), so it joins the Master's transformed output and a SQL filter cuts it to the
    month first (``_master_columns_gate``)."""
    return _master_columns_gate(df, "Fortegra Quota Share", US_SUBSIDIARY)


def _parse_deleted_transaction_id(values: pd.Series) -> pd.Series:
    """otc parse_transaction_id_deleted: a 'DELETED' ID loses its UUID, the five pieces after 'DELETED'
    ('CCP1190725-00-DELETED-<uuid>-NH-1000-N' → 'CCP1190725-00-DELETED-NH-1000-N'). otc cuts pieces 3–7
    by position, which is the UUID only for a two-piece policy number (CCP…-00); a 'C-…-CEPSME-2026'
    policy number lost its own pieces instead (Nov 2026: 11049092, sent by hand without the UUID)."""
    def one(tid):
        parts = str(tid).split("-")
        if "DELETED" in parts:
            at = parts.index("DELETED")
            del parts[at + 1:at + 6]
        return "-".join(parts)
    return values.map(one).astype("object")


def fortegra_premiums(df: pd.DataFrame) -> pd.DataFrame:
    """otc FortegraBDX, after the STM Surplus 3.0 merge:

    - Fortegra Bound Premium Less TRIA = Fortegra Bound Premium − Fortegra TRIA Premium;
    - Transaction Description: a binder edit (ID ending BE1/BE3/BE5, not an Endorsement) → 'Cancellation
      - Flat' on a negative TBP / 'Reinstatement' on a positive one, then any 'soft delete' → 'Endorsement';
      a DELETED Transaction ID loses its UUID;
    - MPL: 'MPL Sublimit' → 'MPL Total Limit 100%' (blank 0); Fortegra MPL % = Fortegra %; Fortegra MPL
      Limit = share × limit; Total MPL Premium = the policy's MPL - Premium Breakdown premium, signed by the
      limit (0 where the limit is 0 or the policy isn't listed); Fortegra Bound / Net MPL Premium;
    - Cyber: Total Cyber Premium = TBP − Total MPL Premium; Fortegra Bound Cyber Premium Less TRIA =
      cyber × share − TRIA; Fortegra Net Cyber Premium = bound − commission × (bound + TRIA) + TRIA;
    - LOB Code from Insurance Program and Excess Layer (Fortegra's mapping);
    - each limit filled (TBP's sign) plus a 'Fortegra <limit>' copy × Fortegra %.

    The MPL premium comes from the report Allianz US also joins, one row per policy: a policy the
    breakdown lists twice is left out there, where otc takes its last row (Oct 2026: two such policies,
    neither on Fortegra's file)."""
    df = _stm_columns(df, UK_STM_FIELDS)
    tbp_raw = _num(df["Total Bound Premium"])
    tbp = tbp_raw.fillna(0)
    tria = _num(df["Fortegra TRIA Premium"])
    df["Fortegra Bound Premium Less TRIA"] = _num(df["Fortegra Bound Premium"]) - tria

    description = df["Transaction Description"].astype("string").fillna("")
    last = df["Transaction ID"].astype("string").fillna("").str.split("-").str[-1]
    binder = last.isin(["BE1", "BE3", "BE5"]) & (description != "Endorsement")
    description = description.mask(binder & (tbp < 0), "Cancellation - Flat").mask(binder & (tbp > 0), "Reinstatement")
    df["Transaction Description"] = _relabel_soft_delete(description, tbp, cancel_mod=False)
    df["Transaction ID"] = _parse_deleted_transaction_id(df["Transaction ID"])

    df["MPL Sublimit"] = df["MPL Sublimit"].fillna(0)
    df = df.rename(columns={"MPL Sublimit": "MPL Total Limit 100%"})
    share = _pct(df["Fortegra %"])
    df["Fortegra MPL %"] = df["Fortegra %"]
    df["Fortegra MPL Limit"] = share * _num(df["MPL Total Limit 100%"])
    limit = df["Fortegra MPL Limit"]
    mpl_premium = f"{MPL_PREFIX} Premium"
    listed = _num(df[mpl_premium]).round(2) if mpl_premium in df.columns else pd.Series(float("nan"), index=df.index)
    total_mpl = listed.where(limit > 0, -listed)
    df["Total MPL Premium"] = total_mpl.mask((limit == 0) | listed.isna(), 0.0)
    df["Fortegra Bound MPL Premium"] = df["Total MPL Premium"] * share
    commission = _pct(df["Coalition Commission%"])
    bound_mpl = df["Fortegra Bound MPL Premium"]
    df["Fortegra Net MPL Premium"] = (bound_mpl - bound_mpl * commission).round(2)
    df["Fortegra Cyber %"] = df["Fortegra %"]
    df["Total Cyber Premium"] = tbp_raw - df["Total MPL Premium"]
    bound_cyber = df["Total Cyber Premium"] * share - tria
    df["Fortegra Bound Cyber Premium Less TRIA"] = bound_cyber
    df["Fortegra Net Cyber Premium"] = (bound_cyber - commission * (bound_cyber + tria) + tria).round(2)

    program = df["Insurance Program"].astype("string").str.lower().map(FORTEGRA_LOB_PROGRAMS)
    layer = pd.Series("Excess", index=df.index).mask(_num(df["Excess Layer"]).fillna(0) == 0, "Primary")
    df["LOB Code"] = ("Coalition-" + program + " " + layer).fillna("ERROR").astype("object")

    for column in FORTEGRA_LIMITS:
        filled = _fill_limit(df[column], tbp)
        df[column] = filled
        df[f"Fortegra {column}"] = share * filled
    return df.drop(columns=["Fortegra Fortegra Limit of Liability", mpl_premium, f"{MPL_PREFIX} Policy Number"],
                   errors="ignore")


# ── Zurich (otc ZurichBDX / ZurichBDXPremiumFile / ZurichBDXCrimeFile; the MPL Master's Zurich Quota Share) ──

ZURICH_QUOTA_SHARE = "Zurich Quota Share"
TXN_PREFIX = "Txn"
"""The STM Transaction Report's columns after its SQL prep (``Txn Internal ID``, ``Txn Transaction ID``)."""
ZURICH_LOOKER_RENAMES = {"Netsuite Transaction Id": "Netsuite Transaction ID", "Transaction Id": "Transaction ID"}
"""otc's names for the Looker headers (reporting.py ``_ZURICH_LOOKER_RENAMES``)."""
CRIME_ROW = "Crime Row"
"""Looker's row number on the Crime report, its key in pipeui (``allianz-intl-bdx zurich-crime``)."""
ZURICH_AC_COLUMNS = (
    "Internal ID", "Transaction ID", "DMS Number", "Producer Code", "Policy Symbol", "Policy Number", "Module",
    "Transaction Effective Date", "Month Reported", "Insured Name [Customer Name]", "Transaction Type",
    "Gross Premium", "Coalition Commission %", "Coalition Commission $", "Net Premium Amount",
)
ZURICH_AC_DATES = ("Transaction Effective Date", "Month Reported")
"""NetSuite's m/d/yyyy text, as otc wrote it."""
BINDER_EDIT_SUFFIXES = ("BE1", "BE3", "BE5")


def zurich_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """Keeps the month's Zurich Account Current rows: on the MPL Master with Zurich Quota Share > 0 and
    Policy Subsidiary Coalition, Inc (otc ZurichBDX via as_account_current)."""
    return _gate(df, US_SUBSIDIARY, AC_PREFIX, ZURICH_QUOTA_SHARE)


def _zurich_looker_gate(df: pd.DataFrame, row_key: str) -> pd.DataFrame:
    """A Zurich Looker report (prefixed ``AC *``) with the STM Transaction Report joined on its NetSuite
    transaction ID (``Txn Internal ID``) and the MPL Master joined raw on that Internal ID: otc's inner
    merge with the transaction report, then as_account_current. Rows the transaction report doesn't
    know have no Internal ID, so they aren't on the Master and drop out, as in otc's merge."""
    renames = {f"{AC_PREFIX} {a}": f"{AC_PREFIX} {b}" for a, b in ZURICH_LOOKER_RENAMES.items()}
    df = df.rename(columns={**renames, f"{TXN_PREFIX} Internal ID": f"{AC_PREFIX} Internal ID"})
    df = df.drop(columns=[c for c in df.columns if c.startswith(f"{TXN_PREFIX} ")])
    return _gate(df, US_SUBSIDIARY, AC_PREFIX, ZURICH_QUOTA_SHARE, row_key=row_key)


def zurich_premium_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """The month's rows of the Exec Risks Zurich Premium Report (Looker 3064), one per NetSuite
    transaction, with their Internal ID (``_zurich_looker_gate``)."""
    return _zurich_looker_gate(df, "Netsuite Transaction ID")


def zurich_crime_master_gate(df: pd.DataFrame) -> pd.DataFrame:
    """The month's rows of the Zurich Crime report (Looker 3063, one row per coverage line, keyed on
    Looker's row number), with their Internal ID (``_zurich_looker_gate``), in Looker's order."""
    return _zurich_looker_gate(df, CRIME_ROW)


def _parse_policyholder(values: pd.Series) -> pd.Series:
    """otc parse_policyholder: the name without its appended UUID ('-' split: up to two parts → the
    first; more → all but the last). Blank → 'Missing'."""
    def one(name: str) -> str:
        parts = name.split("-")
        return parts[0] if len(parts) <= 2 else "-".join(parts[:-1])

    return values.fillna("Missing").astype(str).map(one).astype("object")


def zurich_premium_columns(df: pd.DataFrame) -> pd.DataFrame:
    """otc ZurichBDXPremiumFile: Direct Commission 0.30; the insured's name without its UUID; Transaction
    Description's soft deletes → 'Endorsement' (cancel_mod off), then a binder edit (Netsuite Transaction
    ID ending BE1/BE3/BE5, a non-zero Total Price, not already an Endorsement) → 'Endorsement' too
    (Zurich-style); a blank description goes out blank."""
    df = df.copy()
    df["Direct Commission"] = 0.30
    df["Insured Name [Customer Name]"] = _parse_policyholder(df["Insured Name [Customer Name]"])
    price = _num(df["Total Price"])
    description = _relabel_soft_delete(df["Transaction Description"], price, cancel_mod=False)
    description = pd.Series(description, index=df.index).astype("string").fillna("")
    last = df["Netsuite Transaction ID"].astype("string").fillna("").str.split("-").str[-1]
    binder = last.isin(BINDER_EDIT_SUFFIXES) & (price.fillna(0) != 0) & (description != "Endorsement")
    df["Transaction Description"] = description.mask(binder, "Endorsement").astype("object")
    return df


def zurich_ac_surcharge(df: pd.DataFrame) -> pd.DataFrame:
    """otc ZurichBDX: the Account Current's columns plus a 'Surcharge' row for each transaction with a
    Surcharge Total (Transaction ID '<id>-surcharge', Gross / Net Premium = the surcharge, commission $0),
    in Policy Number order; a soft delete's Transaction Type → 'Cancellation - Flat' on a negative Gross
    Premium, else 'Endorsement'. Dates as NetSuite's m/d/yyyy text."""
    base = df.loc[:, list(ZURICH_AC_COLUMNS)].copy()
    surcharge = _num(df["Surcharge Total"])
    extra = base[~(surcharge == 0).fillna(False)].copy()
    extra["Transaction ID"] = extra["Transaction ID"].astype("string") + "-surcharge"
    extra["Transaction Type"] = "Surcharge"
    extra["Gross Premium"] = surcharge[extra.index]
    extra["Coalition Commission $"] = 0
    extra["Net Premium Amount"] = surcharge[extra.index]
    out = pd.concat([base, extra], ignore_index=True).sort_values("Policy Number", kind="stable")
    out["Transaction Type"] = _relabel_soft_delete(out["Transaction Type"], _num(out["Gross Premium"]))
    for column in ZURICH_AC_DATES:
        out[column] = _date_text(out[column], True, None)
    return out.reset_index(drop=True)


CARRIER_LONG_DATE_COLUMNS = ("Retroactive Short Date", "ERP Tail Date")
"""NetSuite's m/d/yyyy columns (1/1/1970, 12/1/2030); every other date is mm-dd-yy."""


def carrier_ac_formats(df: pd.DataFrame) -> pd.DataFrame:
    """Columns pipeui typed on load written back as the NetSuite export has them (otc reads the CSV as
    text and writes it out unchanged): dates mm-dd-yy (m/d/yyyy for ``CARRIER_LONG_DATE_COLUMNS``),
    yes/no columns 'Yes' / 'No', TCPA a real TRUE/FALSE (pandas reads NetSuite's T/F as booleans). A header the export repeats goes out under otc's (pandas') name:
    DuckDB loads the second 'Internal ID' as 'Internal ID_1', otc writes 'Internal ID.1'."""
    df = df.copy()
    for column in df.columns:
        values = df[column]
        if _is_bools(values):
            if column != "TCPA":
                df[column] = values.map({True: "Yes", False: "No"}).astype("object")
        elif _is_dates(values):
            df[column] = _date_text(values, column in CARRIER_LONG_DATE_COLUMNS, EU_DATE_FORMAT)
    repeated = {c: f"{c[:-2]}.1" for c in df.columns if c.endswith("_1") and c[:-2] in df.columns}
    return df.rename(columns=repeated)


def allianz_deu_notes(df: pd.DataFrame) -> pd.DataFrame:
    """The blank 'Notes' column the Germany send leads with (filled by hand when a row needs one)."""
    df = df.copy()
    if "Notes" not in df.columns:
        df["Notes"] = None
    return df


def allianz_intl_book(df: pd.DataFrame) -> pd.DataFrame:
    """``Book`` for the New Allianz split, first match wins:

      1. Multi-National Policy = Yes               → IIP1bn+
      2. Policy Effective Date before 2026-09-01   → Runoff
      3. Insurance Program = Large Market          → 1bn+
      4. everything else                           → Sub1bn

    Insurance Program comes from the Master, else the Account Current's own column (every search but
    Australia's AUS format has one), else the joined PolicyList; Multi-National from the Master, else
    the PolicyList. Arch Segment isn't read. ``Insurance Program (split)`` / ``Multi-National (split)``
    show what was used (``allianz-intl-bdx transactions`` lists new-paper rows with no Insurance Program)."""
    df = df.copy()
    program = _first_present(df.get(MASTER_PROGRAM), df.get("Insurance Program"), df.get("PL Insurance Program"))
    if program is None:
        program = pd.Series(pd.NA, index=df.index, dtype="string")
    multinational = _first_present(df.get(MASTER_MULTINATIONAL), df.get("PL Multi-National Policy"))
    is_mn = _yes(multinational) if multinational is not None else pd.Series(False, index=df.index)
    runoff = (_dates(df["Policy Effective Date"]) < RUNOFF_BEFORE).fillna(False)
    large = (program == LARGE_MARKET).fillna(False)
    df["Insurance Program (split)"] = program.astype("object")
    df["Multi-National (split)"] = is_mn
    df["Book"] = BOOK_SUB1BN
    df.loc[large, "Book"] = BOOK_1BN
    df.loc[runoff, "Book"] = BOOK_RUNOFF
    df.loc[is_mn, "Book"] = BOOK_MN
    return df


def allianz_uk_layer_book(df: pd.DataFrame) -> pd.DataFrame:
    """Allianz UK's files split twice: Primary / Excess, then the New Allianz book (after
    ``allianz_intl_book``). ``Book`` becomes 'Primary - Runoff' … 'Excess - IIP1bn+'. Excess means
    Excess Layer > 0: every Oct 2026 row's Market is UNITED KINGDOM, so otc's Market = EXCESS split
    sends nothing to Excess; the Oct send's Excess files are exactly the Excess Layer 1 / 2 rows."""
    df = df.copy()
    excess = (_num(df["Excess Layer"]).fillna(0) > 0) if "Excess Layer" in df.columns \
        else pd.Series(False, index=df.index)
    layer = pd.Series(UK_PRIMARY, index=df.index).mask(excess, UK_EXCESS)
    df["Book"] = layer + " - " + df["Book"].astype(str)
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


def allianz_uk_formats(df: pd.DataFrame) -> pd.DataFrame:
    """The EU write-back (dates mm-dd-yy text, TCPA a real TRUE/FALSE, other yes/no 'Yes' / 'No'),
    except Policy Effective Date, which otc AllianzUKBDX parses and the Oct 2026 send has as a real
    date; and Total Bound / Allianz premiums as numbers (pipeui may have kept NetSuite's '.00' text)."""
    effective = _dates(df["Policy Effective Date"]) if "Policy Effective Date" in df.columns else None
    df = allianz_eu_formats(df)
    if effective is not None:
        df["Policy Effective Date"] = effective
    for column in ("Total Bound Premium", "Allianz Bound Premium", "Allianz Commission to Coalition",
                   "Allianz Net Premium"):
        if column in df.columns:
            df[column] = _num(df[column])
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
