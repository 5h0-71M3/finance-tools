"""Allianz US Day 5 transforms (pipeui_functions/allianz_us/transforms.py) and the split/parity
helpers (bdx_reports/allianz_us.py)."""
import json
from pathlib import Path

import pandas as pd
import pytest

from finance_tools.bdx_reports import allianz_us as A
from finance_tools.pipeui_functions.allianz_us import transforms as T


def _rows(**columns):
    return pd.DataFrame(columns)


def test_relabel_soft_delete_binder_edit_type_and_deleted_id():
    df = _rows(**{
        "Transaction Description": ["soft delete", "soft delete", "Issuance", "Endorsement", "Issuance"],
        "Total Bound Premium": [-10.0, 5.0, -7.0, -7.0, 3.0],
        "External ID": ["A-1", "A-2", "C-X-2026-BE1", "C-X-2026-BE3",
                        "C-4LQL-116667-DELETED-30ee2f9a-ba44-4d3c-a994-9c40583649f9-IL-1000-RN"],
        "Renewal of Policy": [None, "C-OLD", None, None, None],
    })
    out = T.allianz_relabel_transactions(df)
    assert list(out["Transaction Description"]) == [
        "Cancellation - Flat", "Endorsement", "Cancellation - Flat", "Endorsement", "Issuance"]
    assert list(out["Transaction Type"]) == ["New", "Renewal", "New", "New", "New"]
    assert out["External ID"].iloc[4] == "C-4LQL-116667-9c40583649f9-IL-1000-RN"  # otc drops segments [3:8]


@pytest.mark.parametrize("config, expected", [
    ({"package_keys": ["a", "b"]}, "a, b"),
    ({"package_keys": []}, "endorsement_replacement"),
    ({"package_keys": ["a"], "erp": {"x": 1}}, "a, erp"),
    ({"package_keys": ["a"], "cancellation_date": "2026-09-01"}, "cancellation"),
    ({}, None),
])
def test_package_keys_from_config(config, expected):
    df = _rows(Config=[json.dumps(config)], **{"Total Bound Premium": [1.0]})
    assert T.allianz_endorsement_package_keys(df)["Package Keys"].iloc[0] == expected


def test_zero_dollar_endorsement_replacement_dropped():
    df = _rows(Config=[json.dumps({"package_keys": []})] * 2, **{"Total Bound Premium": [0.0, 5.0]})
    assert list(T.allianz_endorsement_package_keys(df)["Total Bound Premium"]) == [5.0]


def test_limits_take_tbp_sign_and_stm_fields_scale_by_quota_share():
    df = _rows(**{
        "Total Bound Premium": [-100.0, 100.0],
        "Allianz Quota Share %": ["10.0%", "10.0%"],
        "Network and Information Security": ["$1,000,000", "-"],
        "Per Event Limit": ["250000", None],
    })
    out = T.allianz_apply_limits(df)
    assert list(out["Network and Information Security"]) == [-1_000_000, 0]
    assert list(out["Per Event Limit"]) == [-25_000.0, 0.0]


def test_mpl_split_applies_quota_share_once():
    df = _rows(**{
        "Total Bound Premium": [14985.0],
        "Allianz Quota Share %": ["10.0%"],
        "Coalition Commission %": ["33.0%"],
        "MPL Sublimit": [500000],
        "MPL Premium": [4714.842],
    })
    out = T.allianz_mpl_cyber_split(df).iloc[0]
    assert out["Total MPL Premium"] == pytest.approx(4714.842)
    assert out["Allianz Bound MPL Premium"] == pytest.approx(471.4842)
    assert out["Allianz Net MPL Premium"] == 315.89
    assert out["Total Cyber Premium"] == pytest.approx(10270.158)
    assert out["Allianz Net Cyber Premium"] == 688.1


def test_mpl_premium_by_policy_drops_duplicated_policies():
    mpl = _rows(**{
        "Quote Coalition Policy Number": ["P1", "P2", "P2"],
        "Total Bound MPL Premium": ["$1,000", "5", "6"],
    })
    out = T.mpl_premium_by_policy(mpl)
    assert list(out["MPL Policy Number"]) == ["P1"]
    assert list(out["MPL Premium"]) == [1000.0]


def test_master_gate_keeps_us_rows_allianz_shares():
    df = _rows(**{
        "Master Allianz Quota Share": [0.2, 0.0, 0.2, None],
        "Master Subsidiary": [T.US_SUBSIDIARY, T.US_SUBSIDIARY, "ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS", None],
    })
    assert len(T.allianz_master_gate(df)) == 1


def test_master_pattern_takes_a_reissue_suffix():
    import re
    assert re.fullmatch(A.MASTER_PATTERN, "Masterfile-Cyber-7.2026-2026-08-01_R")
    assert re.fullmatch(A.MASTER_PATTERN, "Masterfile-Cyber-9.2026-2026-10-01")
    assert not re.fullmatch(A.MASTER_PATTERN, "test_Masterfile-Cyber-9.2026-2026-10-01")


def test_sent_file_found_in_the_allianz_us_subfolder(tmp_path):
    (tmp_path / "Allianz US").mkdir()
    (tmp_path / "Allianz US" / "AllianzAccountCurrentResults - Admitted - 08.2026.xlsx").touch()
    (tmp_path / "AllianzAccountCurrentResults - Runoff - 08.2026.csv").touch()
    assert A.sent_file(tmp_path, "Admitted", "2026-08").parent.name == "Allianz US"
    assert A.sent_file(tmp_path, "Runoff", "2026-08").suffix == ".csv"
    assert A.sent_file(tmp_path, "Multi-National", "2026-08") is None


def test_book_split_at_the_new_paper_start():
    df = _rows(**{
        "Policy Effective Date": ["07-12-26", "07-13-26", "09-30-26", None, "09-30-26"],
        "Market": ["ADMITTED", "ADMITTED", "SURPLUS", "ADMITTED", "SURPLUS"],
        "Master Multi-National": ["No", "No", "No", "No", "Yes"],
    })
    assert list(T.allianz_us_book(df)["Book"]) == ["Runoff", "Admitted", "Non-Admitted", "Runoff", "Multi-National"]


def test_commission_columns_by_book_and_program():
    df = _rows(**{
        "Book": ["Runoff", "Non-Admitted", "Non-Admitted", "Admitted"],
        "Insurance Program": ["Large Market", "SMB Program", "Large Market", "Middle Market Program"],
        "Broker Commission %": ["20.0%"] * 4,
        "MGA Commission %": ["14.0%"] * 4,
    })
    out = T.allianz_us_commission_columns(df)
    assert list(out["Broker Commission %"]) == [None, None, "20.0%", None]
    assert list(out["MGA Commission %"]) == [None, "33.0%", "14.0%", "33.0%"]


def test_bookroll_flags_follow_the_expo_list_not_the_policy_version():
    df = _rows(**{
        "Expo Policy Number": ["C-1", None, None],
        "Master Policy Version": ["v3", "coalition_manuscripted_2026_v1_0", None],
    })
    out = T.allianz_bookroll_flags(df)
    assert list(out["Allianz Bookroll"]) == ["Yes", "No", "No"]  # manuscripted but not Expo → No
    assert set(out["Captive Frontend"]) == {"No"} and set(out["FAC Reinsurance"]) == {"No"}


def test_bookroll_flags_without_the_expo_join_are_all_no():
    out = T.allianz_bookroll_flags(_rows(**{"Master Policy Version": ["coalition_manuscripted_2026_v1_0"]}))
    assert list(out["Allianz Bookroll"]) == ["No"]


def test_expo_bookroll_columns():
    expo = _rows(**{"Coalition Policy Number": [" C-1 ", "C-1", None], "Match Confidence": ["High", "High", "Review"],
                    "Match Status": ["Matched - Expo renewal"] * 3})
    out = T.expo_bookroll_columns(expo)
    assert list(out.columns) == ["Expo Policy Number", "Expo Match Confidence"]
    assert list(out["Expo Policy Number"]) == ["C-1"]


def _expo_sheet(rows):
    header = ["AGCS Insured Name", "Coalition Account Name", "Match Status", "Match Confidence",
              "Renewal / Expiry Date", "AGCS Policy #(s)", "Coalition Policy #(s)"]
    return pd.DataFrame([["Title (n accounts)"] + [None] * 6, [None] * 7, header] + rows)


def test_expo_bookroll_policies_from_the_analysis_workbook(tmp_path):
    workbook = tmp_path / "Expo Renewal Book Analysis Skill Sheet.xlsx"
    all_accounts = _expo_sheet([
        ["A", "A Inc", "Matched - Expo renewal", "High", "2026-08-31", "USF1", "C-AAA-2026, C-BBB-2026"],
        ["B", "B Inc", "Matched - Expo renewal", "Review", "2026-10-31", "USF2", "C-CCC-2026"],
        ["C", "C Inc", "In Coalition - not flagged Expo", "High", "2026-10-31", "USF3", "C-DDD-2026"],
        ["D", "AGCS only - not in Snowflake/Looker", None, None, "2026-07-30", "USF4", None],
    ])
    outside = _expo_sheet([
        ["A", "A Inc", "Matched - Expo renewal", "High", "2027-01-01", "USF1", "C-AAA-2026"],
        ["E", "E Inc", "Matched - Expo renewal", "Confirmed", "2026-06-30", "USF5", "C-EEE-2026"],
    ])
    with pd.ExcelWriter(workbook) as writer:
        pd.DataFrame([["Summary"]]).to_excel(writer, sheet_name="Summary", header=False, index=False)
        all_accounts.to_excel(writer, sheet_name="All Accounts", header=False, index=False)
        outside.to_excel(writer, sheet_name="Outside Window", header=False, index=False)
    out = A.expo_bookroll_policies(workbook)
    assert list(out["Coalition Policy Number"]) == ["C-AAA-2026", "C-BBB-2026", "C-CCC-2026", "C-EEE-2026"]
    assert list(out["Source Sheet"]) == ["All Accounts"] * 3 + ["Outside Window"]
    assert list(out["Match Confidence"]) == ["High", "High", "Review", "Confirmed"]


def test_expo_bookroll_policies_from_the_all_accounts_csv(tmp_path):
    # the "All Accounts" tab downloaded as CSV: same two title rows, Outside Window from a workbook
    csv = tmp_path / "Expo Renewal Book Analysis Skill Sheet - All Accounts.csv"
    _expo_sheet([
        ["A", "A Inc", "Matched - Expo renewal", "High", "2026-08-31", "USF1", "C-AAA-2026, C-BBB-2026"],
        ["C", "C Inc", "In Coalition - not flagged Expo", "High", "2026-10-31", "USF3", "C-DDD-2026"],
    ]).to_csv(csv, header=False, index=False)
    assert list(A.expo_bookroll_policies(csv)["Coalition Policy Number"]) == ["C-AAA-2026", "C-BBB-2026"]

    workbook = tmp_path / "Expo Renewal Book Analysis Skill Sheet.xlsx"
    with pd.ExcelWriter(workbook) as writer:
        _expo_sheet([["E", "E Inc", "Matched - Expo renewal", "Confirmed", "2026-06-30", "USF5", "C-EEE-2026"]]
                    ).to_excel(writer, sheet_name="Outside Window", header=False, index=False)
    out = A.expo_bookroll_policies(csv, workbook)
    assert list(out["Coalition Policy Number"]) == ["C-AAA-2026", "C-BBB-2026", "C-EEE-2026"]
    assert list(out["Source Sheet"]) == ["All Accounts"] * 2 + ["Outside Window"]


def test_expo_file_name_is_claimed_by_its_report_pattern():
    import re
    from finance_tools.bdx_reports.manifest import BDX_REPORTS

    spec = next(s for s in BDX_REPORTS if s.name == A.EXPO_REPORT)
    assert re.fullmatch(spec.pattern, Path(A.EXPO_FILE.format(date="2026-11-06")).stem)
    assert spec.ingestion_method == "replace"


def test_column_names_after_endorsement_join():
    df = _rows(**{"Endorsement Label": ["ns"], "Endorsement Label_1": ["looker"], "Config": ["{}"]})
    out = T.allianz_us_column_names(df)
    assert out["Endorsement Label_endts"].iloc[0] == "ns" and out["Endorsement Label"].iloc[0] == "looker"
    assert "Config" not in out.columns


def test_outputs_config_one_file_per_book():
    from pipeui.backend.domain.reports.build import fill_period

    assert [o["filter_value"] for o in A.OUTPUTS] == list(A.BOOKS)
    assert all(o["filter_column"] == "Book" for o in A.OUTPUTS)
    by_book = {o["name"]: o for o in A.OUTPUTS}
    assert by_book["Runoff"]["columns"] == list(A.RUNOFF_COLUMNS)
    assert by_book["Admitted"]["columns"] == list(A.BOOK_COLUMNS["Admitted"])
    assert "NYFTZ" in by_book["Admitted"]["columns"] and "NYFTZ" not in by_book["Non-Admitted"]["columns"]
    assert by_book["Multi-National"]["format"] == "xlsx"
    for book, out in by_book.items():  # pipeui fills the template to the sent file's name
        assert fill_period(out["file_name"], "2026-09") == A.file_name(book, "2026-09")
    assert fill_period(A.CONTROL_FILE["file_name"], "2026-09") == "Day 5 Control - 2026-09.csv"


def test_parity_ignores_excel_resave_noise():
    built = pd.DataFrame({"Internal ID": ["1"], "Date Created": ["8/12/2026 1:51 pm"], "Pct": ["14.0%"],
                          "Short": ["01-01-70"], "Upd": ["2026-08-12"], "Amt": ["103266.0"], "Blank": [None]})
    sent = pd.DataFrame({"Internal ID": ["1"], "Date Created": ["8/12/26 13:51"], "Pct": ["0.14"],
                         "Short": ["1/1/70"], "Upd": ["46246"], "Amt": ["103266"], "Blank": ["0"]})
    assert A.compare_book("Runoff", built, sent).matches


def test_parity_reports_real_differences():
    built = pd.DataFrame({"Internal ID": ["1", "2"], "Amt": ["1", "2"]})
    sent = pd.DataFrame({"Internal ID": ["1", "3"], "Amt": ["5", "2"]})
    r = A.compare_book("Runoff", built, sent)
    assert r.only_built == ["2"] and r.only_sent == ["3"] and r.column_diffs == {"Amt": 1}


def test_formats_typed_columns_like_the_deliverable():
    df = pd.DataFrame({
        "Soft Delete": pd.Series([True, False, None], dtype="boolean"),
        "TCPA": [False, True, False],
        "Policy Effective Date": pd.to_datetime(["2026-07-15", "2026-09-30", None]),
        "Insured Name": ["a", "b", "c"],
    })
    out = T.allianz_us_formats(df)
    assert list(out["Soft Delete"]) == ["Yes", "No", None] or list(out["Soft Delete"])[:2] == ["Yes", "No"]
    assert list(out["TCPA"]) == ["FALSE", "TRUE", "FALSE"]
    assert list(out["Policy Effective Date"])[:2] == ["7/15/26", "9/30/26"]
    assert list(out["Insured Name"]) == ["a", "b", "c"]


def test_multinational_flag_loaded_as_boolean():
    df = _rows(**{"Policy Effective Date": ["09-30-26", "09-30-26"], "Market": ["SURPLUS", "SURPLUS"],
                  "Master Multi-National": pd.Series([True, False], dtype="boolean")})
    assert list(T.allianz_us_book(df)["Book"]) == ["Multi-National", "Non-Admitted"]


def test_master_subsidiary_is_policy_subsidiary_with_agency_fallback():
    aus = "ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS"
    master = _rows(**{
        "Internal ID": [1, 2, 3, 3], "Allianz Quota Share": [0.2] * 4,
        "Subsidiary [Agency Customer]": [T.US_SUBSIDIARY, aus, aus, None],
        "Policy Subsidiary": [aus, None, "  ", None],
        "Policy Version": ["v3"] * 4, "Multi-National Policy": ["No"] * 4,
        "Vantage Quota Share": [0.0] * 4, "MSIG Quota Share": [0.0] * 4,
    })
    out = T.allianz_master_columns(master)
    # Policy Subsidiary wins; blank → the agency subsidiary of that Internal ID (row 3's second
    # occurrence has no agency value either, but dedup keeps the first).
    assert list(out["Master Subsidiary"]) == [aus, aus, aus]
    assert list(T.allianz_master_columns(master.drop(columns="Policy Subsidiary"))["Master Subsidiary"]) \
        == [T.US_SUBSIDIARY, aus, aus]


def test_master_columns_keep_every_row_once_loads_replace_the_month():
    master = _rows(**{
        "Internal ID": [1, 2], "Allianz Quota Share": [0.2, 0.0],
        "Subsidiary [Agency Customer]": [T.US_SUBSIDIARY] * 2, "Policy Version": ["v3", "v3"],
        "Multi-National Policy": ["No", "No"], "Vantage Quota Share": [0.05, 0.0], "MSIG Quota Share": [0.0, 0.25],
        "Master Month": [None, None],
    })
    assert len(T.allianz_master_columns(master)) == 2
    assert list(T.allianz_master_columns(master)["Master MSIG Quota Share"]) == [0.0, 0.25]
    master["Master Month"] = ["2026-08", "2026-09"]  # legacy stamped extracts: newest month only
    assert list(T.allianz_master_columns(master)["Master Internal ID"]) == [2]


def test_renamed_reports_are_found_by_their_file_pattern():
    sources = [
        {"source_name": "Allianz Master File", "pattern": A.MASTER_PATTERN, "source_id": "m"},
        {"source_name": "Allianz US AC", "pattern": r"AllianzAccountCurrentResults\d+", "source_id": "a"},
    ]
    assert A._report_for(sources, A.MASTER_REPORT, A.MASTER_SAMPLE)["source_id"] == "m"
    assert A._report_for(sources, A.AC_REPORT, A.AC_SAMPLE)["source_id"] == "a"


# ── the Oct 2026 send's layout ───────────────────────────────────────────────────────────────

# The Oct 2026 send took the Proposed Fields' new columns but kept the old spellings, except Phishing.
OCT_NAMES = ["Tria Accepted (Yes / No)", "Phishing Sublimit", "Endorsement Uuid",
             "Anyone Claim (Unlimited Reinstatements)"]
PROPOSED_ADMITTED_TAIL = ["Allianz Bookroll", "NYFTZ", "Captive Frontend", "FAC Reinsurance", "State Fee",
                          "Kentucky Municipality Jurisdiction Name", "Kentucky Insurance Surcharge (USD)",
                          "Kentucky Municipal Tax (USD)", "Kentucky Collection Fee (USD)"]


def test_book_columns_follow_the_october_send():
    admitted, non_admitted = A.BOOK_COLUMNS["Admitted"], A.BOOK_COLUMNS["Non-Admitted"]
    assert len(admitted) == 151 and len(non_admitted) == 145
    assert list(admitted[-9:]) == PROPOSED_ADMITTED_TAIL
    assert list(non_admitted[-3:]) == ["Allianz Bookroll", "Captive Frontend", "FAC Reinsurance"]
    assert A.BOOK_COLUMNS["Multi-National"] == admitted
    for book in A.BOOK_COLUMNS:
        assert all(name in A.BOOK_COLUMNS[book] for name in OCT_NAMES), book
        assert "Phising Sublimit" not in A.BOOK_COLUMNS[book]
        assert not {"TRIA Accepted (Yes / No)", "Endorsement UUID"} & set(A.BOOK_COLUMNS[book]), book
    assert admitted.index("Tria Accepted (Yes / No)") == 32  # column AG
    assert admitted.index("Anyone Claim (Unlimited Reinstatements)") == 129  # column DZ


def test_runoff_columns_as_the_october_send():
    runoff = A.BOOK_COLUMNS["Runoff"]
    assert len(runoff) == 142 and runoff[-1] == "Allianz Net Cyber Premium"
    assert not set(A.STATE_TAX_COLUMNS) & set(runoff)
    assert set(runoff) <= set(A.PIPELINE_COLUMNS)


def test_column_names_only_fix_phishing():
    df = _rows(**{"Tria Accepted (Yes / No)": ["Yes"], "Phising Sublimit": [1], "Endorsement Uuid": ["u"],
                  "Anyone Claim (Unlimited Reinstatements)": [2]})
    assert list(T.allianz_us_column_names(df).columns) == OCT_NAMES


def test_column_names_keep_a_column_already_spelled_the_new_way():
    df = _rows(**{"Phishing Sublimit": [5], "Phising Sublimit": [None]})
    out = T.allianz_us_column_names(df)
    assert list(out.columns) == ["Phishing Sublimit"] and out["Phishing Sublimit"].iloc[0] == 5


def test_kentucky_tax_columns_from_the_looker_export():
    ky = _rows(**{
        "Transaction ID": ["CCP1-00", "CCP1-00"],
        "Transaction ID Extid": ["CCP1-00-KY-1000-N", "CCP1-00-KY-1001-E"],
        "Municipality Jurisdiction Name": ["SOMERSET", "SOMERSET"],
        "Kentucky Insurance Surcharge (USD)": ["$17.59", "-$1.00"],
        "Kentucky Municipal Tax (USD)": ["$1,058.62", "$0.00"],
        "Kentucky Collection Fee (USD)": ["$8.79", None],
    })
    out = T.kentucky_tax_columns(ky)
    assert list(out.columns) == ["KY Transaction ID", "KY Jurisdiction", "KY Surcharge", "KY Municipal Tax",
                                 "KY Collection Fee"]
    assert list(out["KY Municipal Tax"]) == [1058.62, 0.0]
    assert out["KY Surcharge"].iloc[1] == -1.0 and pd.isna(out["KY Collection Fee"].iloc[1])


def test_state_fee_and_kentucky_columns():
    df = _rows(**{
        "Insured State": ["KY", "KY", "FL", "NJ", "CA", "WV"],
        "Master State Fee": [35.38, 66.30, 12.5, 0.0, 99.0, None],
        "KY Transaction ID": ["T1", None, None, None, None, None],
        "KY Jurisdiction": ["SOMERSET", None, None, None, None, None],
        "KY Surcharge": [6.50, None, None, None, None, None],
        "KY Municipal Tax": [28.88, None, None, None, None, None],
        "KY Collection Fee": [4.33, None, None, None, None, None],
    })
    out = T.allianz_us_state_taxes(df)
    fee = list(out["State Fee"])
    assert fee[0] == 39.71  # KY in the report: surcharge + municipal tax + collection fee
    assert fee[1] == 66.30  # KY not in the report: the Master passthrough
    assert fee[2] == 12.5
    assert all(pd.isna(v) for v in fee[3:])  # no fee, not a fee state, blank passthrough
    assert out["Kentucky Municipality Jurisdiction Name"].iloc[0] == "SOMERSET"
    assert out["Kentucky Collection Fee (USD)"].iloc[0] == 4.33
    assert out["Kentucky Insurance Surcharge (USD)"].iloc[1:].isna().all()


def test_state_taxes_without_the_kentucky_join():
    out = T.allianz_us_state_taxes(_rows(**{"Insured State": ["NJ"], "Master State Fee": [3.0]}))
    assert out["State Fee"].iloc[0] == 3.0
    assert all(c in out.columns for c in A.STATE_TAX_COLUMNS)


def test_master_columns_carry_the_state_fee():
    master = _rows(**{
        "Internal ID": [1], "Allianz Quota Share": [0.2], "Subsidiary [Agency Customer]": [T.US_SUBSIDIARY],
        "Policy Version": ["v3"], "Multi-National Policy": ["No"], "Vantage Quota Share": [0.0],
        "MSIG Quota Share": [0.0], "Surcharges Remitted to Carrier (Passthrough)": ["$1,035.38"],
    })
    assert T.allianz_master_columns(master)["Master State Fee"].iloc[0] == 1035.38
    assert pd.isna(T.allianz_master_columns(master.drop(columns=T.MASTER_STATE_FEE))["Master State Fee"].iloc[0])


def test_kentucky_report_pattern_matches_the_draft_export_name():
    import re
    from finance_tools.bdx_reports.manifest import BDX_REPORTS

    spec = next(s for s in BDX_REPORTS if s.name == A.KENTUCKY_REPORT)
    assert re.fullmatch(spec.pattern, "[DHD-910; Draft] Kentucky Taxes 2026-11-06T1022")
    assert re.fullmatch(spec.pattern, "Kentucky Taxes 2026-11-06T1022")


def test_joins_are_moved_ahead_of_the_set():
    class Client:
        def __init__(self, steps):
            self.steps, self.order = steps, None

        def pipeline(self, source_id):
            return self.steps

        def reorder(self, source_id, step_ids):
            self.order = step_ids

    steps = [{"builtin_type": "join", "step_id": "j1"}, {"set_name": "Allianz US BDX", "source_function_map_id": "s"},
             {"builtin_type": "join", "step_id": "j2"}, {"builtin_type": "select_columns", "step_id": "sel"}]
    client = Client(steps)
    assert A._joins_first(client, "ac") and client.order == ["j1", "j2", "s", "sel"]
    already = Client([steps[0], steps[2], steps[1], steps[3]])
    assert not A._joins_first(already, "ac") and already.order is None
