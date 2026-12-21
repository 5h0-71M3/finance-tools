"""MSIG Australia Day 10 account current in pipeui: the one-time wiring, and a check of a build
against the file that was sent.

The "MSIG AUS AC" report (NetSuite search 9357, full history) is joined to the STM Limits,
Endorsements, STM Transaction Report, Allianz AUS AC (UK format), Endorsement Query, MSIG Australia
Risk BDX and Master reports. The "MSIG AUS BDX" set (``pipeui_functions/msig_aus/transforms.py``) keeps the month's
Master rows, ports otc's ``MSIGBDX`` premium fixes and builds the layout MSIG agreed on
(``MSIGAccountCurrentResults - September 2026 (Updated).xlsx``); ``select_columns`` puts it in that order, and the report's Output
writes ``MSIGAccountCurrentResults - <YYYY>.<MM>.xlsx`` plus a control file (Data → the report →
Outputs → Build output files). ``setup_pipeline`` creates all of that; ``check`` builds a month
and diffs it against the file sent (the "(Updated)" one when there is one).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from finance_tools.bdx_reports import allianz_us as A
from finance_tools.pipeui_functions.msig_aus import transforms as T

AC_REPORT = "MSIG AUS AC"
AC_SAMPLE = "MSIGAUSAccountCurrentResults101.csv"

FUNCTION_SET = "MSIG AUS BDX"
SET_MEMBERS = (
    "msig_master_gate", "msig_relabel_transactions", "msig_premium_formats", "msig_apply_limits",
    "msig_new_format_fields",
)
TRANSFORMS_FILE = "pipeui_functions/msig_aus/transforms.py"

PREP = "select_columns + rename"
"""A right-hand report trimmed to a few prefixed columns with SQL built-ins, not a Python step (the
STM Transaction Report is too big for pipeui's 30s worker)."""


def _prep(prefix: str, fields: tuple[str, ...], named: dict[str, str] | None = None) -> dict[str, dict]:
    """The rename to ``<prefix> <field>`` (or ``<prefix> <named[field]>``) and the select of those names
    (pipeui orders the rename first, so the select names the renamed columns)."""
    renames = {A.KEY: f"{prefix} {A.KEY}", **{f: f"{prefix} {f}" for f in fields},
               **{f: f"{prefix} {name}" for f, name in (named or {}).items()}}
    return {"rename": {"renames": renames}, "select_columns": {"columns": list(renames.values()), "excluded": []}}


TXN_ID = "-------------Transaction ID-------------"
"""The STM Transaction Report's transaction ID header, as NetSuite exports it."""

PREPS = {
    # its transaction ID is for Zurich's Looker reports, which join on it for their Internal ID
    "STM Transaction Report": _prep("Txn", T.TRANSACTION_REPORT_FIELDS, {TXN_ID: "Transaction ID"}),
    "Allianz AUS AC (UK format)": _prep("Addr", T.ADDRESS_FIELDS),
}


def _prep_for(report_name: str) -> dict[str, dict]:
    """A right-hand report's prep. The UK-format search also makes the Allianz Australia UK-format
    files (``allianz-intl-bdx``), so its prep renames every column to ``Addr *`` — a superset of
    ``ADDRESS_FIELDS``, which is all this report reads from it."""
    if report_name == "Allianz AUS AC (UK format)":
        from finance_tools.bdx_reports.allianz_intl import aus_uk_prep  # imports this module

        return aus_uk_prep()
    return PREPS[report_name]

# (report name, sample export, the report's step or None, left column, right column)
JOINS = (
    ("STM Limits Report", "DataQualityLimitsSTMResults217.csv", None, A.KEY, A.KEY),
    ("Endorsements", "Endorsements 2026-10-01T1601.csv", None, "Endorsement UUID (endts only)", "Endorsement Uuid"),
    ("STM Transaction Report", "DataQualityDailyTransactionCheckAllTransactionsSTMResults570.csv",
     PREP, A.KEY, "Txn Internal ID"),
    ("Allianz AUS AC (UK format)", "AllianzAUSAccountCurrentUKFormatResults846.csv", PREP, A.KEY, "Addr Internal ID"),
    ("Endorsement Query", "Endorsement Query_2026-10-08-1409.csv",
     "msig_endorsement_exemptions", "Coalition Policy Number", "EQ Coalition Policy Number"),
    ("MSIG Australia Risk BDX", "MSIG Australia Risk BDX 2026-10-09T1616.xlsx",
     "msig_risk_columns", "Coalition Policy Number", "Risk Policy Number"),
)
"""Right-hand reports with a step are joined on that step's (prefixed) output, the rest raw. The
Endorsements join only fed Transaction Description, which the Updated layout dropped; it stays wired."""

# MSIG's layout, in their order (MSIGAccountCurrentResults - September 2026 (Updated).xlsx). The first
# 49 are the NetSuite search's columns, then otc's nine REVENUE_AU_* exemptions, then the rest.
EXISTING_COLUMNS: tuple[str, ...] = (
    "Internal ID", "Insured Name", "Trading As", "Client ID", "Coalition Policy Number", "Policy Effective Date",
    "Policy Expiration Date", "Policy Product Type", "Policy Product Class", "Transaction Type",
    "Transaction Effective Date", "Sum Insured / Policy Limits", "Excess", "State of Risk", "Risk Postcode",
    "Annual Gross Written Premium", "Gross Commission", "Annual GST", "Australia NSW SD", "Australia QLD SD",
    "Australia ACT SD", "Australia VIC SD", "Australia NT SD", "Australia SA SD", "Australia WA SD",
    "Australia TAS SD", "Australia Overseas SD", "Distribution Channel", "Payment Terms", "Broker Name",
    "Broker ABN", "Insured ABN", "Insured GST Status", "Policy Type", "Gross Premium Amount", "Base Premium Amount",
    "Premium GST", "Stamp Duty Total", "Broker ID", "Commission / Brokerage Amount", "GWP ACT Premium",
    "GWP NSW Premium", "GWP NT Premium", "GWP Overseas Premium", "GWP QLD Premium", "GWP SA Premium",
    "GWP TAS Premium", "GWP VIC Premium", "GWP WA Premium",
)
NEW_COLUMNS: tuple[str, ...] = (
    *T.SUBLIMITS,
    "N Employees", "Company Revenue", "Enhanced Waiting Period (Y/N)", "ERP Tail Date", "Excess Layer",
    "Extended Reporting Period", "Insured Address Line 1", "Insured Address Line 2", "Insured City",
    "Insured Primary URL", "Insured State", "Insured Zip Code", "Broker Address", "Broker City", "Broker State",
    "Broker Zip Code", "GICS Code", "IBC Code", "Industry",
)
SENT_COLUMNS: tuple[str, ...] = EXISTING_COLUMNS + T.EXEMPT_FIELDS + NEW_COLUMNS

OUTPUT = {
    "name": "MSIG Australia",
    "file_name": "MSIGAccountCurrentResults - {YYYY}.{MM}.xlsx",
    "format": "xlsx",
    "filter_column": None,
    "filter_value": None,
    "columns": list(SENT_COLUMNS),
}
CONTROL_FILE = {
    "file_name": "MSIG Control - {YYYY-MM}.csv", "sum_column": "Base Premium Amount",
    "sum_label": "Base Premium Amount", "label_prefix": "MSIG",
}
SENT_FOLDER = "Day 10"
"""Where the month's sent file lives, under Account Current/<YYYY-MM>."""


def setup_pipeline(client) -> list[str]:
    """Wires the MSIG Australia report in pipeui; safe to re-run (only what's missing or different
    changes). Returns what was done."""
    done = []
    client.scan_functions()
    steps = tuple(join[2] for join in JOINS if join[2] and join[2] != PREP)
    fn = {
        **A._function_ids(client, SET_MEMBERS + steps, TRANSFORMS_FILE),
        **A._function_ids(client, ("allianz_master_columns",)),
    }
    sources = client.sources()
    ac = _report(sources)
    sid = ac["source_id"]
    master = A._report_for(sources, A.MASTER_REPORT, A.MASTER_SAMPLE)
    joins = [
        (A._report_for(sources, name, sample), step, left, right)
        for name, sample, step, left, right in JOINS
    ] + [(master, "allianz_master_columns", A.KEY, "Master Internal ID")]

    joined = {s["builtin_config"]["right_source_id"] for s in client.pipeline(sid) if s.get("builtin_type") == "join"}
    for right, step, left_col, right_col in joins:
        if step == PREP:
            done += _ensure_prep(client, right, _prep_for(right["source_name"]))
        elif step and A._ensure_function_step(client, right["source_id"], fn[step], step):
            done.append(f"attached {step} to {right['source_name']}")
        if right["source_id"] in joined:
            continue
        client.attach_builtin(sid, "join", {
            "right_source_id": right["source_id"], "join_type": "left", "use_transformed": step is not None,
            "on": [{"left_col": left_col, "right_col": right_col}], "keep_columns": "all",
        })
        done.append(f"joined {right['source_name']} on {left_col} = {right_col}")

    set_id = client.save_function_set(
        FUNCTION_SET, [fn[name] for name in SET_MEMBERS],
        "MSIG Australia Day 10 account current: the month's Master rows, otc's MSIGBDX premium fixes, "
        "and MSIG's agreed layout (stamp duty exemptions, sublimits at MSIG's share, size, addresses, "
        "GICS / IBC / industry).",
    )
    if not any(s.get("set_id") == set_id for s in client.pipeline(sid)):
        client.attach_step(sid, set_id=set_id)
        done.append(f"attached set {FUNCTION_SET}")
    if _joins_before_set(client, sid, set_id):
        done.append(f"moved the joins ahead of {FUNCTION_SET}")

    select = {"columns": list(SENT_COLUMNS), "excluded": []}
    existing = next((s for s in client.pipeline(sid) if s.get("builtin_type") == "select_columns"), None)
    if existing is None:
        client.attach_builtin(sid, "select_columns", select)
        done.append("attached select_columns")
    elif existing["builtin_config"].get("columns") != select["columns"]:
        client.patch_builtin(sid, existing["step_id"], select)
        done.append("updated select_columns")

    current = client.outputs(sid)
    as_saved = [{k: o.get(k) for k in OUTPUT} for o in current["outputs"]]
    if as_saved != [OUTPUT] or current.get("summary") != CONTROL_FILE:
        client.save_outputs(sid, [OUTPUT], CONTROL_FILE)
        done.append(f"saved the output {OUTPUT['file_name']} and the control file")
    return done


def _joins_before_set(client, sid: str, set_id: str) -> bool:
    """A join attached after the set is placed after it, where the set can't see its columns; moves
    every join ahead of the set. Returns whether the order changed."""
    steps = client.pipeline(sid)
    step_id = lambda s: s.get("step_id") or s["source_function_map_id"]  # noqa: E731
    at = next(i for i, s in enumerate(steps) if s.get("set_id") == set_id)
    late = [s for s in steps[at:] if s.get("builtin_type") == "join"]
    if not late:
        return False
    order = [s for s in steps if s not in late]
    order[at:at] = late
    client.reorder(sid, [step_id(s) for s in order])
    return True


def _ensure_prep(client, report: dict, prep: dict[str, dict]) -> list[str]:
    """A right-hand report's ``PREPS`` built-ins: select_columns, then rename to ``<prefix> *``. Also
    drops the Python step first used on the STM Transaction Report
    (``msig_transaction_report_columns``), which timed out."""
    done, sid = [], report["source_id"]
    for step in client.pipeline(sid):
        if step.get("set_name") == "msig_transaction_report_columns":
            client.detach_step(sid, step["source_function_map_id"])
            done.append(f"detached msig_transaction_report_columns from {report['source_name']}")
    for builtin_type, key in (("select_columns", "columns"), ("rename", "renames")):
        config = prep[builtin_type]
        existing = next((s for s in client.pipeline(sid) if s.get("builtin_type") == builtin_type), None)
        if existing is None:
            client.attach_builtin(sid, builtin_type, config)
            done.append(f"attached {builtin_type} to {report['source_name']}")
        elif existing["builtin_config"].get(key) != config[key]:
            client.patch_builtin(sid, existing["step_id"], config)
            done.append(f"updated {builtin_type} on {report['source_name']}")
    return done


def _report(sources: list[dict]) -> dict:
    return A._report_for(sources, AC_REPORT, AC_SAMPLE)


def sent_file(sent_dir: Path, month: str) -> Path | None:
    """The month's sent file: otc names it ``MSIGAccountCurrentResults - September 2026.xlsx``; a
    re-send in the agreed layout is ``… - September 2026 (Updated).xlsx`` and wins."""
    stem = pd.Timestamp(f"{month}-01").strftime("MSIGAccountCurrentResults - %B %Y")
    for name in (f"{stem} (Updated).xlsx", f"{stem}.xlsx"):
        if (sent_dir / name).exists():
            return sent_dir / name
    return None


def as_new_format(sent: pd.DataFrame) -> pd.DataFrame:
    """A sent file, comparable with a build: no index column, and a blank stamp duty exemption is
    'No' (otc leaves a policy the Endorsement Query doesn't cover blank; the build says 'No')."""
    sent = sent.drop(columns=[c for c in sent.columns if c.startswith("Unnamed:")])
    for field in T.EXEMPT_FIELDS:
        if field in sent.columns:
            sent[field] = sent[field].fillna("No")
    return sent


def check(client, month: str, sent_dir: Path) -> tuple[dict, list[A.BookParity]]:
    """Builds the month's file in pipeui (as the Build output files button does) and compares it with
    the one sent in ``sent_dir`` on the columns that file has. Returns (the build response, parity —
    empty without a sent file)."""
    built = client.build_outputs(_report(client.sources())["source_id"], month)
    sent = sent_file(sent_dir, month)
    path = next((Path(f["path"]) for f in built["files"] if f["name"] == OUTPUT["name"]), None)
    if sent is None or path is None:
        return built, []
    sent_df = as_new_format(A.read_deliverable(sent))
    built_df = A.read_deliverable(path)
    return built, [A.compare_book(f"MSIG Australia ({sent.name})", built_df, sent_df)]
