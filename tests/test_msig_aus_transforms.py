"""MSIG Australia Day 10 transforms (pipeui_functions/msig_aus/transforms.py) and the pipeui wiring
constants (bdx_reports/msig_aus.py)."""
import pandas as pd

from finance_tools.bdx_reports import msig_aus as M
from finance_tools.pipeui_functions.msig_aus import transforms as T

AUS = "ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS"
US = "ProForma : GAAP : MGA Consolidation : Coalition, Inc"


def _rows(**columns):
    return pd.DataFrame(columns)


def test_master_gate_keeps_aus_rows_msig_has_a_share_of():
    df = _rows(**{
        "Internal ID": [1, 2, 3, 4],
        "Master MSIG Quota Share": [0.25, 0.0, None, 0.25],
        "Master Subsidiary": [AUS, AUS, AUS, US],
    })
    assert list(T.msig_master_gate(df)["Internal ID"]) == [1]


def test_soft_deletes_relabelled_by_agwp_sign():
    df = _rows(**{
        "Transaction Type": ["soft delete", "soft delete", "Issuance", "Cancellation - Flat"],
        "Annual Gross Written Premium": [-10.0, 5.0, -3.0, -4.0],
    })
    assert list(T.msig_relabel_transactions(df)["Transaction Type"]) == [
        "Cancellation - Flat", "Endorsement", "Issuance", "Cancellation - Flat"]


def test_premium_formats_gst_gross_and_state_columns_at_msig_share():
    df = _rows(**{
        "Annual Gross Written Premium": [363.0, -200.0],
        "Base Premium Amount": [363.0, -200.0],
        "Stamp Duty Total": [34.104, -10.0],
        "MSIG Quota Share": [0.25, 0.5],
        "Insured GST Status": [True, "F"],
        **{c: [0.0, 0.0] for c in T.STATE_PREMIUM_COLUMNS},
    })
    df["GWP NSW Premium"] = [435.6, 30.0]
    df["Australia VIC SD"] = ["70.28", "8"]
    out = T.msig_premium_formats(df)
    assert list(out["Annual GST"]) == [36.3, -20.0]
    assert list(out["Premium GST"]) == [36.3, -20.0]
    assert list(out["Gross Premium Amount"]) == [433.4, -230.0]
    assert list(out["Stamp Duty Total"]) == [34.1, -10.0]
    assert list(out["GWP NSW Premium"]) == [108.9, -15.0]
    assert list(out["Australia VIC SD"]) == [17.57, -4.0]
    assert list(out["Insured GST Status"]) == ["T", "F"]


def test_endorsement_query_keeps_latest_row_with_values_per_msig_policy():
    blank = {f: None for f in T.EXEMPT_FIELDS}
    yes = {f: "Yes" if f.startswith("REVENUE_AU_NSW") else "No" for f in T.EXEMPT_FIELDS}
    no = {f: "No" for f in T.EXEMPT_FIELDS}
    rows = [
        {"CARRIER_BDX_FILE": "MSIG Australia", "COALITION_POLICY_NUMBER": "P1 ", "TRANSACTION_CREATION_DATE": "2026-09-01", **no},
        {"CARRIER_BDX_FILE": "MSIG Australia", "COALITION_POLICY_NUMBER": "P1", "TRANSACTION_CREATION_DATE": "2026-09-05", **yes},
        {"CARRIER_BDX_FILE": "MSIG Australia", "COALITION_POLICY_NUMBER": "P1", "TRANSACTION_CREATION_DATE": "2026-09-09", **blank},
        {"CARRIER_BDX_FILE": "Allianz", "COALITION_POLICY_NUMBER": "P2", "TRANSACTION_CREATION_DATE": "2026-09-09", **yes},
    ]
    out = T.msig_endorsement_exemptions(pd.DataFrame(rows))
    assert list(out["EQ Coalition Policy Number"]) == ["P1"]
    assert out.loc[0, "REVENUE_AU_NSW_PERCENTAGE_EXEMPT"] == "Yes"


def test_limits_at_msig_share_under_msig_names():
    df = _rows(**{
        "MSIG Quota Share": [0.25, 0.25, 0.25],
        "Ransomware and Cyber Extortion": ["1000000", "-0.0", None],
        "Phishing/Impersonation Repair": [None, "250000", None],
        "Network and Information Security": [1000000.0, "-", None],
        "Enhanced Waiting Period (Y/N)": ["No", "Yes", None],
    })
    out = T.msig_apply_limits(df)
    assert list(out["Cyber Extortion"]) == [250000.0, 0.0, 0.0]
    assert list(out["Phising Sublimit"]) == [0.0, 62500.0, 0.0]
    assert list(out["Network and Information Security"]) == [250000.0, 0.0, 0.0]
    assert list(out["TCPA"]) == [0.0, 0.0, 0.0]
    assert list(out["Enhanced Waiting Period (Y/N)"]) == ["No", "Yes", "No"]
    assert "Ransomware and Cyber Extortion" not in out.columns  # no near-duplicate names left behind
    assert "Agg Limit" not in out.columns


def test_new_format_fields():
    df = _rows(**{
        "Transaction Effective Date": ["06-25-26", pd.Timestamp("2026-07-01"), "08-01-26"],
        "Policy Effective Date": [pd.Timestamp("2026-06-25"), None, "08-01-26"],
        "REVENUE_AU_NSW_PERCENTAGE_EXEMPT": [None, "Yes", "No"],
        "Txn GICS Code": [40102010.0, None, 20202020.0],
        "Txn IBC Code": [6413.0, None, "6414"],
        "Txn Industry": ["Banks - Thrifts and Mortgage Finance (Mortgage Broker)", None, None],
        "Txn Extended Reporting Period": ["No", "Yes", None],
        "Txn Excess Layer": [0.0, 1.0, None],
        "Risk N Employees": ["1-25", None, None],
        "Addr Insured Zip Code": ["0828", "2000", None],
    })
    out = T.msig_new_format_fields(df)
    assert list(out["Transaction Effective Date"]) == ["06-25-26", "07-01-26", "08-01-26"]
    assert list(out["REVENUE_AU_NSW_PERCENTAGE_EXEMPT"]) == ["No", "Yes", "No"]  # untied → No
    assert list(out["REVENUE_AU_VIC_PERCENTAGE_EXEMPT"]) == ["No", "No", "No"]  # not joined → No
    assert list(out["GICS Code"]) == ["40102010", None, "20202020"]
    assert list(out["IBC Code"]) == ["6413", None, "6414"]
    assert out.loc[0, "Industry"] == "Banks - Thrifts and Mortgage Finance (Mortgage Broker)"
    assert list(out["Extended Reporting Period"]) == ["No", "Yes", "No"]
    assert list(out["Excess Layer"]) == [0, 1, None]
    assert out.loc[0, "N Employees"] == "1-25"
    assert list(out["Insured Zip Code"]) == ["0828", "2000", None]  # text: NT postcodes keep the 0
    assert out["Insured Primary URL"].isna().all()  # no Addr column joined
    assert list(out["Policy Effective Date"]) == ["06-25-26", None, "08-01-26"]


UPDATED_HEADERS = [  # MSIGAccountCurrentResults - September 2026 (Updated).xlsx, as MSIG agreed it
    "Internal ID", "Insured Name", "Trading As", "Client ID", "Coalition Policy Number", "Policy Effective Date",
    "Policy Expiration Date", "Policy Product Type", "Policy Product Class", "Transaction Type",
    "Transaction Effective Date", "Sum Insured / Policy Limits", "Excess", "State of Risk", "Risk Postcode",
    "Annual Gross Written Premium", "Gross Commission", "Annual GST", "Australia NSW SD", "Australia QLD SD",
    "Australia ACT SD", "Australia VIC SD", "Australia NT SD", "Australia SA SD", "Australia WA SD",
    "Australia TAS SD", "Australia Overseas SD", "Distribution Channel", "Payment Terms", "Broker Name",
    "Broker ABN", "Insured ABN", "Insured GST Status", "Policy Type", "Gross Premium Amount",
    "Base Premium Amount", "Premium GST", "Stamp Duty Total", "Broker ID", "Commission / Brokerage Amount",
    "GWP ACT Premium", "GWP NSW Premium", "GWP NT Premium", "GWP Overseas Premium", "GWP QLD Premium",
    "GWP SA Premium", "GWP TAS Premium", "GWP VIC Premium", "GWP WA Premium",
    "REVENUE_AU_NSW_PERCENTAGE_EXEMPT", "REVENUE_AU_VIC_PERCENTAGE_EXEMPT", "REVENUE_AU_QLD_PERCENTAGE_EXEMPT",
    "REVENUE_AU_WA_PERCENTAGE_EXEMPT", "REVENUE_AU_SA_PERCENTAGE_EXEMPT", "REVENUE_AU_ACT_PERCENTAGE_EXEMPT",
    "REVENUE_AU_TAS_PERCENTAGE_EXEMPT", "REVENUE_AU_NT_PERCENTAGE_EXEMPT", "REVENUE_AU_OVERSEAS_PERCENTAGE_EXEMPT",
    "BI/PD - First Party", "BI/PD - Third Party", "Breach Response", "Breach Response Cost",
    "Business Interruption And Extra Expense", "Computer Replacement", "Court Attendance Sublimit",
    "Criminal Reward Sublimit", "Crisis Management and Public Relationship", "Cyber Extortion",
    "Digital Asset Restoration", "Funds Transfer Fraud", "Funds Transfer Liability Sublimit",
    "Invoice Manipulation Sublimit", "MPL Sublimit", "Multimedia Content", "Network and Information Security",
    "PCI Fines and Assessments", "Phising Sublimit", "Pollution", "Proof of Loss Preparation Expenses",
    "Regulatory Fines and Penalties", "Reputation Repair", "Reputational Harm Loss", "Service Fraud",
    "System Integrity Restoration", "TCPA", "Technology E&O", "N Employees", "Company Revenue",
    "Enhanced Waiting Period (Y/N)", "ERP Tail Date", "Excess Layer", "Extended Reporting Period",
    "Insured Address Line 1", "Insured Address Line 2", "Insured City", "Insured Primary URL", "Insured State",
    "Insured Zip Code", "Broker Address", "Broker City", "Broker State", "Broker Zip Code", "GICS Code",
    "IBC Code", "Industry",
]


def test_layout_is_the_updated_file_in_order():
    assert list(M.SENT_COLUMNS) == UPDATED_HEADERS
    assert M.OUTPUT["columns"] == UPDATED_HEADERS
    assert set(T.ADDRESS_FIELDS) | set(T.RISK_FIELDS) | set(T.TRANSACTION_REPORT_FIELDS) <= set(UPDATED_HEADERS)


def test_preps_rename_then_select_the_prefixed_names():
    prep = M.PREPS["Allianz AUS AC (UK format)"]
    assert prep["rename"]["renames"]["Internal ID"] == "Addr Internal ID"
    assert prep["select_columns"]["columns"] == list(prep["rename"]["renames"].values())
    assert {join[0] for join in M.JOINS if join[2] == M.PREP} == set(M.PREPS)
    txn = M.PREPS["STM Transaction Report"]["rename"]["renames"]
    assert txn["IBC Code"] == "Txn IBC Code" and txn["Industry"] == "Txn Industry"


def test_sent_file_compares_with_untied_exemptions_as_no():
    sent = _rows(**{"Unnamed: 0": [0, 1], "Internal ID": ["1", "2"],
                    "REVENUE_AU_NSW_PERCENTAGE_EXEMPT": ["Yes", None]})
    out = M.as_new_format(sent)
    assert list(out.columns) == ["Internal ID", "REVENUE_AU_NSW_PERCENTAGE_EXEMPT"]
    assert list(out["REVENUE_AU_NSW_PERCENTAGE_EXEMPT"]) == ["Yes", "No"]


def test_sent_file_prefers_the_updated_resend(tmp_path):
    assert M.sent_file(tmp_path, "2026-09") is None
    (tmp_path / "MSIGAccountCurrentResults - September 2026.xlsx").touch()
    assert M.sent_file(tmp_path, "2026-09").name == "MSIGAccountCurrentResults - September 2026.xlsx"
    (tmp_path / "MSIGAccountCurrentResults - September 2026 (Updated).xlsx").touch()
    assert M.sent_file(tmp_path, "2026-09").name == "MSIGAccountCurrentResults - September 2026 (Updated).xlsx"
