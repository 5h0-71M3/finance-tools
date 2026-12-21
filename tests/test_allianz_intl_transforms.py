"""Allianz international transforms (pipeui_functions/allianz_intl/transforms.py) and their wiring /
parity helpers (bdx_reports/allianz_intl.py)."""
import datetime
from pathlib import Path

import pandas as pd
import pytest

from finance_tools.bdx_reports import allianz_intl as I
from finance_tools.bdx_reports import msig_aus as M
from finance_tools.bdx_reports.manifest import BDX_REPORTS
from finance_tools.pipeui_functions.allianz_intl import transforms as T

AUS, DEU, DNK = T.AUS_SUBSIDIARY, T.DEU_SUBSIDIARY, T.DNK_SUBSIDIARY


def _joined(ac: dict, master: dict, prefix: str = T.AC_PREFIX) -> pd.DataFrame:
    """An Account Current (prefixed) left-joined to a raw Master, as pipeui hands it to the gate."""
    left = pd.DataFrame(ac).rename(columns=lambda c: f"{prefix} {c}")
    right = pd.DataFrame(master)
    return left.merge(right, how="left", left_on=f"{prefix} Internal ID", right_on="Internal ID")


# ── the gate ──────────────────────────────────────────────────────────────────────────────────

def test_gate_matches_the_subsidiary_exactly_and_needs_a_share():
    df = _joined(
        {"Internal ID": [4, 1, 2, 3, 5], "Insured Name": ["d", "a", "b", "c", "e"]},
        {"Internal ID": [1, 2, 3, 4], "Allianz Quota Share": [1.0, 1.0, 0.0, 1.0],
         "Subsidiary [Agency Customer]": [DEU, DNK, DEU, DEU], "Policy Subsidiary": [DEU, DNK, DEU, ""]},
    )
    out = T.allianz_deu_master_gate(df)
    assert list(out["Internal ID"]) == [1, 4]  # 2 is Denmark (a child), 3 has no share, 5 isn't on the Master
    assert list(out.columns) == ["Internal ID", "Insured Name"]  # Master columns gone, AC names back


def test_gate_falls_back_to_the_agency_when_policy_subsidiary_is_blank_or_zero():
    df = _joined(
        {"Internal ID": [1, 2, 3]},
        {"Internal ID": [1, 2, 3], "Allianz Quota Share": [1.0, 1.0, 1.0],
         "Subsidiary [Agency Customer]": [DEU, DEU, AUS], "Policy Subsidiary": [None, "0", DEU]},
    )
    assert list(T.allianz_deu_master_gate(df)["Internal ID"]) == [1, 2, 3]


def test_gate_keeps_a_row_once_when_the_master_repeats_it():
    df = _joined(
        {"Internal ID": [1]},
        {"Internal ID": [1, 1], "Allianz Quota Share": [0.0, 1.0],
         "Subsidiary [Agency Customer]": [DEU, DEU], "Policy Subsidiary": [DEU, DEU]},
    )
    assert list(T.allianz_deu_master_gate(df)["Internal ID"]) == [1]


def test_gate_keeps_the_masters_split_columns_and_the_joined_reports():
    df = _joined(
        {"Internal ID": [1], "Total Bound Premium": [10.0], "Insurance Program": ["GERMANY"]},
        {"Internal ID": [1], "Allianz Quota Share": [1.0], "Subsidiary [Agency Customer]": [DEU],
         "Policy Subsidiary": [DEU], "Insurance Program": ["Large Market"], "Multi-National Policy": ["Yes"],
         "Arch Segment": ["SME"], "Total Bound Premium": [999.0]},
    )
    df["PL Insurance Program"] = ["SMB Program"]
    out = T.allianz_deu_master_gate(df)
    assert out.loc[0, "Total Bound Premium"] == 10.0  # the AC's, not the Master's
    assert out.loc[0, "Insurance Program"] == "GERMANY"  # the AC's own column keeps its name
    assert out.loc[0, T.MASTER_PROGRAM] == "Large Market"
    assert out.loc[0, T.MASTER_MULTINATIONAL] == "Yes"
    assert out.loc[0, "PL Insurance Program"] == "SMB Program"
    assert "Arch Segment" not in out.columns


def test_uk_format_gate_reads_the_addr_prefix():
    df = _joined(
        {"Internal ID": [7], "Phising Sublimit": [5]},
        {"Internal ID": [7], "Allianz Quota Share": [0.5], "Subsidiary [Agency Customer]": [AUS],
         "Policy Subsidiary": [AUS]},
        prefix=T.UK_FORMAT_PREFIX,
    )
    out = T.allianz_aus_uk_column_names(T.allianz_aus_uk_master_gate(df))
    assert list(out.columns) == ["Internal ID", "Phishing Sublimit"]


def test_gate_needs_the_master_joined():
    with pytest.raises(KeyError):
        T.allianz_aus_master_gate(pd.DataFrame({"AC Internal ID": [1]}))


def test_prefix_renames_every_column():
    out = T.allianz_intl_prefix(pd.DataFrame({"Internal ID": [1], "Revenue": [2]}))
    assert list(out.columns) == ["AC Internal ID", "AC Revenue"]


# ── the split ─────────────────────────────────────────────────────────────────────────────────

def test_book_multinational_first_then_runoff_before_sept_2026_then_insurance_program():
    df = pd.DataFrame({
        "Policy Effective Date": ["08-31-26", "08-31-26", "09-01-26", "09-01-26", "10-01-26", "10-01-26", "10-01-26"],
        T.MASTER_MULTINATIONAL: ["Yes", "No", "No", "No", "No", None, "No"],
        T.MASTER_PROGRAM: ["Large Market", "Large Market", "Large Market", "Middle Market Program",
                           "GERMANY", "Large Market", ""],
    })
    out = T.allianz_intl_book(df)
    assert list(out["Book"]) == ["IIP1bn+", "Runoff", "1bn+", "Sub1bn", "Sub1bn", "1bn+", "Sub1bn"]
    assert pd.isna(out.loc[6, "Insurance Program (split)"])  # blank: listed by `transactions`
    assert list(out["Multi-National (split)"]) == [True] + [False] * 6


def test_book_insurance_program_master_then_account_current_then_policylist():
    df = pd.DataFrame({
        "Policy Effective Date": ["10-01-26"] * 4,
        T.MASTER_PROGRAM: ["SMB Program", None, None, ""],
        "Insurance Program": ["Large Market", "Large Market", None, None],
        "PL Insurance Program": ["Large Market", "SMB Program", "Large Market", None],
    })
    assert list(T.allianz_intl_book(df)["Book"]) == ["Sub1bn", "1bn+", "1bn+", "Sub1bn"]


def test_book_multinational_falls_back_to_the_policylist():
    df = pd.DataFrame({"Policy Effective Date": ["10-01-26", "10-01-26", "10-01-26"],
                       T.MASTER_MULTINATIONAL: [None, "No", True],
                       "PL Multi-National Policy": ["Yes", "Yes", None]})
    assert list(T.allianz_intl_book(df)["Book"]) == ["IIP1bn+", "Sub1bn", "IIP1bn+"]


def test_book_ignores_arch_segment():
    df = pd.DataFrame({"Policy Effective Date": ["10-01-26"], "Arch Segment": ["Large Market"],
                       "PL Arch Segment": ["Large Market"], "Insurance Program": ["SWEDEN"]})
    assert list(T.allianz_intl_book(df)["Book"]) == ["Sub1bn"]


def test_book_reads_real_dates_too():
    df = pd.DataFrame({"Policy Effective Date": pd.to_datetime(["2026-08-15", "2026-09-15"]),
                       "Insurance Program": ["Large Market", "Large Market"]})
    assert list(T.allianz_intl_book(df)["Book"]) == ["Runoff", "1bn+"]


# ── otc's formatting ──────────────────────────────────────────────────────────────────────────

def test_relabel_soft_deletes_on_description_or_aus_transaction_type():
    eu = pd.DataFrame({"Transaction Description": ["soft delete", "soft delete", "Issuance"],
                       "Total Bound Premium": [-5.0, 0.0, -1.0]})
    assert list(T.allianz_intl_relabel(eu)["Transaction Description"]) == [
        "Cancellation - Flat", "Endorsement", "Issuance"]
    aus = pd.DataFrame({"Transaction Type": ["soft delete"], "Annual Gross Written Premium": [-3.0]})
    assert T.allianz_intl_relabel(aus).loc[0, "Transaction Type"] == "Cancellation - Flat"


def test_fill_limits_whole_numbers_with_the_premium_sign_per_country_list():
    df = pd.DataFrame({"Total Bound Premium": [-10.0, 10.0], "Aggregate Total Limit": ["1,000,000", None],
                       "Phising Sublimit": [None, "250000"]})
    eu = T.allianz_eu_fill_limits(df)
    assert list(eu["Aggregate Total Limit"]) == [-1000000, 0]
    assert list(eu["Phising Sublimit"]) == [0, 250000]
    se = T.allianz_sweden_fill_limits(df)  # Sweden leaves Phising as NetSuite has it
    assert se["Phising Sublimit"].isna().iloc[0]


def _pq(**columns) -> pd.DataFrame:
    """Rows as the gate leaves them with Policy Query joined: ``PQ <name>`` columns plus PQ Match."""
    return pd.DataFrame({(k if k in ("Total Bound Premium", "System Improvement Sublimit") else f"PQ {k}"): v
                         for k, v in columns.items()})


def test_eu_taxes_tie_to_the_premium_signed_zero_on_zero_premium_and_ac_wins():
    df = _pq(**{
        "Total Bound Premium": [-100.0, 0.0, 639.0, 300.0, 500.0, 200.0],
        "Match": ["policy", "policy", "policy", "transaction", "transaction", None],
        "Premium": [100.0, 5000.0, 11653.0, 300.0, 1000.0, None],
        "DE Tax Amount": ["1,000.50", "217.36", 2214.07, 57.0, 95.0, None],
        "Business Interruption Sublimit": [1000000, 5, 6, 7, 8, None],
        "System Improvement Sublimit": [9, 9, 9, 9, 9, 9],
    })
    df["System Improvement Sublimit"] = [1, 2, 3, 4, 5, 6]  # Denmark's export has it: the AC's copy stays
    out = T.allianz_eu_tax_columns(df)
    assert list(out["DE Tax Amount"]) == [
        -1000.5,  # flat cancel of the policy's own premium: ×1, signed
        0.0,      # $0 endorsement: no tax
        121.41,   # Germany 10879461 (Oct 2026): 2,214.07 × 639 / 11,653
        57.0,     # its own row, premium ties: as is
        47.5,     # its own row but the premium doesn't tie: scaled 500 / 1000
        0.0,      # the policy isn't in Policy Query
    ]
    assert list(out["AT Tax Amount"]) == [0.0] * 6
    assert out["SL Tax Amount"].isna().all()  # Slovenia: not in Policy Query, sent blank
    assert list(out["System Improvement Sublimit"]) == [1, 2, 3, 4, 5, 6]
    assert out.loc[0, "Business Interruption Sublimit"] == 1000000  # signed by fill_limits later


def test_gate_picks_the_transactions_own_policy_query_row_else_the_policys_latest():
    df = _joined(
        {"Internal ID": [1, 2, 3], "External ID": ["900", "901", "902"],
         "Coalition Policy Number": ["P1", "P1", "P2"]},
        {"Internal ID": [1, 2, 3], "Allianz Quota Share": [1.0, 1.0, 1.0],
         "Subsidiary [Agency Customer]": [DEU] * 3, "Policy Subsidiary": [DEU] * 3},
    )
    pq = pd.DataFrame({
        "PQ Coalition Policy Number": ["P1", "P1", "P1", "P1"],
        "PQ Netsuite Transaction ID": [900.0, 800.0, 777.0, None],  # numeric in Snowflake, text in NetSuite
        "PQ Transaction At": ["2026-09-01", "2026-11-01 10:00:00", "2026-10-01", "2026-11-29 09:39:33.062 Z"],
        "PQ Premium": [1.0, 2.0, 3.0, 0.0],  # the newest is a $0 change row: can't price anything
    })
    df = df.merge(pq, how="left", left_on="AC Coalition Policy Number", right_on="PQ Coalition Policy Number")
    out = T.allianz_deu_master_gate(df)
    assert list(out["Internal ID"]) == [1, 2, 3]
    assert list(out["PQ Premium"].fillna(0)) == [1.0, 2.0, 0.0]  # 1: its own row (older); 2: the newest priced
    assert list(out[T.PQ_MATCH].fillna("")) == ["transaction", "policy", ""]


def test_sublimits_within_aggregate_limit_check():
    from finance_tools.pipeui_functions.allianz_intl import validations as V

    df = pd.DataFrame({
        "Total Bound Premium": [10.0, -10.0, 0.0, 10.0, 10.0],
        "Aggregate Total Limit": [1000, -1000, 0, 1000, 1000],
        "System Improvement Sublimit": [1000, -500, 250000, 1001, None],
        "Business Interruption Sublimit": [500, -1000, 250000, 10, 2000],
    })
    assert V.allianz_sublimits_within_aggregate_limit(df).tolist() == [True, True, True, False, False]


def test_checks_discovered_as_column_validations():
    from pipeui.backend.domain.functions.discovery import extract_contracts
    from finance_tools.pipeui_functions.allianz_intl import validations as V

    found = {f.function_name: f.contract.return_type for f in extract_contracts(Path(V.__file__))}
    assert found == {name: "pd.Series[bool]" for name in I.EU_CHECKS}  # pipeui's column-shaped validation


def test_domestic_tax_only_where_policy_query_has_none():
    taxes = {t: [0.0, 0.0, 5.0] for t in T.EU_TAX_COLUMNS}
    df = pd.DataFrame({"Total Bound Premium": [3600.0, 0.0, 100.0], **taxes})
    dk = T.allianz_dnk_danish_tax(df)
    assert list(dk["DK Tax Amount"]) == [39.6, 0.0, 5.0]
    fr = T.allianz_fra_french_tax(df)
    assert list(fr["FR Tax Amount"]) == [324.0, 0.0, 5.0]
    half = pd.DataFrame({"Total Bound Premium": [3275.5, -3275.5], **{t: [0.0, 0.0] for t in T.EU_TAX_COLUMNS}})
    assert list(T.allianz_dnk_danish_tax(half)["DK Tax Amount"]) == [36.03, -36.03]  # Excel ROUND (Oct 2026 DK)


def test_aus_gst_stamp_duty_and_state_columns_at_the_quota_share():
    states = {c: [0.0] for c in T.AUS_STATE_COLUMNS}
    states["Australia NSW SD"] = [8.92]
    states["GWP WA Premium"] = [-1787.0]
    df = pd.DataFrame({"Annual Gross Written Premium": [1340.25], "Base Premium Amount": [12.548],
                       "Stamp Duty Total": [1.385], "Allianz Quota Share": [0.5], **states})
    out = T.allianz_aus_gst_stamp_duty(df)
    assert out.loc[0, "Annual GST"] == 134.02  # 134.025 rounds half-even, as otc's .round(2)
    assert out.loc[0, "Premium GST"] == 1.25
    assert out.loc[0, "Gross Premium Amount"] == round(12.548 + 1.25 + 1.385, 2)
    assert out.loc[0, "Stamp Duty Total"] == pd.Series([1.385]).round(2).iloc[0]
    assert out.loc[0, "Australia NSW SD"] == 4.46
    assert out.loc[0, "GWP WA Premium"] == 893.5  # signed by AGWP, then the share
    assert "Allianz Quota Share" not in out.columns


def test_blank_earned_premium_and_germany_notes():
    df = pd.DataFrame({"Total Earned Premium": [1.0], "Total Unearned Premium": [2.0]})
    out = T.allianz_deu_notes(T.allianz_blank_earned_premium(df))
    assert out.loc[0, "Total Earned Premium"] is None and out.loc[0, "Total Unearned Premium"] is None
    assert "Notes" in out.columns and out.loc[0, "Notes"] is None


# ── written back like the sends ───────────────────────────────────────────────────────────────

def test_eu_formats_dates_as_netsuite_text_tcpa_stays_boolean():
    df = pd.DataFrame({
        "Policy Effective Date": pd.to_datetime(["2026-10-01"]),
        "Retroactive Short Date": [datetime.date(1970, 1, 1)],
        "TCPA": [False], "Carrier Referral": [True], "Revenue": [13778668],
    })
    out = T.allianz_eu_formats(df)
    assert out.loc[0, "Policy Effective Date"] == "10-01-26"
    assert out.loc[0, "Retroactive Short Date"] == "1/1/1970"
    assert out.loc[0, "TCPA"] is False or out.loc[0, "TCPA"] == False  # noqa: E712
    assert out.loc[0, "Carrier Referral"] == "Yes"
    assert out.loc[0, "Revenue"] == 13778668


def test_aus_formats_like_the_csv_sends():
    df = pd.DataFrame({
        "Internal ID": [7464357], "Policy Effective Date": pd.to_datetime(["2025-10-15"]),
        "Retroactive Short Date": ["1/1/1970"], "ERP Tail Date": [None],
        "TCPA": [False], "Insured GST Status": [True], "Allianz Quota Share %": ["75.0%"],
        "Total Bound Premium": [1787.0], "Base Premium Amount": [12.548], "GWP ACT Premium": [-0.0],
    })
    out = T.allianz_aus_formats(df)
    row = out.iloc[0]
    assert row["Policy Effective Date"] == "10/15/25"
    assert row["Retroactive Short Date"] == "1/1/70"
    assert row["ERP Tail Date"] is None
    assert (row["TCPA"], row["Insured GST Status"]) == ("FALSE", "T")
    assert row["Allianz Quota Share %"] == "75.00%"
    assert (row["Total Bound Premium"], row["Base Premium Amount"], row["GWP ACT Premium"]) == (1787.0, 12.548, 0.0)
    assert str(row["GWP ACT Premium"]) == "0.0"  # not -0.0
    assert row["Internal ID"] == 7464357


# ── wiring and checks ─────────────────────────────────────────────────────────────────────────

def test_functions_discovered_as_transforms_and_every_member_exists():
    from pipeui.backend.domain.functions.discovery import extract_contracts

    found = {f.function_name for f in extract_contracts(Path(T.__file__))}
    members = {n for c in I.COUNTRIES.values() for n in c.members} | {I.PREFIX_STEP}
    assert members <= found
    assert not any(n.startswith("_") for n in found)


SPLIT = [c for c in I.COUNTRIES.values() if c.split]


@pytest.mark.parametrize("country", SPLIT, ids=[c.key for c in SPLIT])
def test_country_layout(country):
    assert len(country.columns) == len(set(country.columns))
    assert country.members[0].endswith("_master_gate")
    assert country.members.index("allianz_intl_book") < len(country.members) - 1  # formats run after the split
    assert {o["filter_value"] for o in country.outputs} == set(I.UK_BOOKS if country.key == "uk" else I.BOOKS)
    assert len({o["file_name"] for o in country.outputs}) == len(country.books)
    assert all(o["format"] == "xlsx" and o["columns"] == list(country.columns) for o in country.outputs)
    assert country.control_file["file_name"] != "Day 5 Control - {YYYY-MM}.csv"  # never Allianz US's control file
    assert any(s.name == country.report for s in BDX_REPORTS)
    assert country.policy_query == (country.key in ("deu", "dnk", "fra", "swe", "ukbranch"))
    assert ("allianz_eu_tax_columns" in country.members) == country.policy_query


def test_column_counts_match_the_latest_sends():
    assert [len(c.columns) for c in I.COUNTRIES.values()] == [49, 88, 108, 107, 109, 92, 109, 110, 49, 78, 79, 92, 107, 93, 169, 15, 93, 10]


def test_output_names_follow_the_new_allianz_files():
    assert I.COUNTRIES["deu"].files["Sub1bn"] == "Allianz_Germany_AccountCurrentResults - {M}.{YYYY} - Sub1bn.xlsx"
    assert I.COUNTRIES["ukbranch"].files["1bn+"] == "Allianz_UKBranchofGmbH_AccountCurrentResults_{M}.{YYYY}_1bn+.xlsx"
    # Australia uses the same book names as every other country (no more Non-LM / LM)
    assert I.COUNTRIES["aus-uk"].files["Sub1bn"].endswith("- UK Format - Sub1bn.xlsx")
    assert I.COUNTRIES["aus"].files["1bn+"].endswith("- All - 1bn+.xlsx")
    assert [o["name"] for o in I.COUNTRIES["aus"].outputs if o["name"] in I.BOOKS] == list(I.BOOKS)
    # Multi-National: named as the Oct 2026 UK Branch send
    assert I.COUNTRIES["ukbranch"].files["IIP1bn+"] == "Allianz_UKBranchofGmbH_AccountCurrentResults_{M}.{YYYY}_IIP1bn+.xlsx"
    assert I.COUNTRIES["deu"].files["IIP1bn+"] == "Allianz_Germany_AccountCurrentResults - {M}.{YYYY} - IIP1bn+.xlsx"


def test_built_names_claimed_by_no_input_pattern():
    from pipeui.backend.domain.sources.create import pattern_matches

    names = [t.replace("{M}", "10").replace("{YYYY}", "2026").replace("{Month}", "October") for c in I.COUNTRIES.values() for t in c.files.values()]
    for spec in BDX_REPORTS:
        assert not any(pattern_matches(spec.pattern, n) for n in names), spec.name


def test_uk_format_prep_is_a_superset_of_what_msig_reads():
    prep = M._prep_for("Allianz AUS AC (UK format)")
    renamed = set(prep["rename"]["renames"].values())
    assert {f"Addr {f}" for f in M.T.ADDRESS_FIELDS} | {"Addr Internal ID"} <= renamed
    assert {f"Addr {c}" for c in I.AUS_UK_EXPORT_COLUMNS} <= renamed
    assert prep["select_columns"]["columns"] == list(prep["rename"]["renames"].values())


def test_policy_query_prep_names_what_the_transforms_read():
    from pipeui.backend.domain.sources.create import pattern_matches

    spec = next(s for s in BDX_REPORTS if s.name == I.POLICY_QUERY_REPORT)
    assert pattern_matches(spec.pattern, I.POLICY_QUERY_SAMPLE)
    renamed = I.POLICY_QUERY_PREP["rename"]["renames"]
    assert renamed["NETSUITE_TRANSACTION_ID"] == "PQ Netsuite Transaction ID"
    assert renamed["DE_TAX_AMOUNT"] == "PQ DE Tax Amount" and len(T.PQ_TAX_COLUMNS) == 18
    assert renamed["SYSTEM_IMPROVEMENT_SUBLIMIT"] == "PQ System Improvement Sublimit"
    assert I.POLICY_QUERY_PREP["select_columns"]["columns"] == list(renamed.values())
    assert all(c.startswith(T.JOINED_PREFIXES) for c in renamed.values())


def test_offline_books_gate_and_split_like_the_pipeline():
    export = pd.DataFrame({"Internal ID": pd.array([1, 2, 3, 4], dtype="Int64"),
                           "Policy Effective Date": ["08-01-26", "09-15-26", "09-15-26", "08-01-26"],
                           "Insurance Program": ["GERMANY", "GERMANY", "GERMANY", "Large Market"]})
    master = pd.DataFrame({"Internal ID": [1, 2, 3, 4], "Allianz Quota Share": [1.0] * 4,
                           "Subsidiary [Agency Customer]": [DEU, DEU, DNK, DEU],
                           "Policy Subsidiary": [DEU, DEU, DNK, DEU],
                           "Insurance Program": [None, "Large Market", None, "Large Market"],
                           "Multi-National Policy": ["No", "No", "No", "Yes"]})
    out = I.offline_books(export, master, None, I.COUNTRIES["deu"])
    assert out[["Internal ID", "Book"]].values.tolist() == [[1, "Runoff"], [2, "1bn+"], [4, "IIP1bn+"]]


def test_split_files_finds_na_and_lowercase_sends(tmp_path):
    country = I.COUNTRIES["ukbranch"]
    day = tmp_path / "2026-10" / "Day 10"
    (day / "NA").mkdir(parents=True)
    mn = day / "Allianz_UKBranchofGmbH_AccountCurrentResults_10.2026_IIP1bn+.xlsx"
    empty = day / "NA" / "Allianz_UKBranchofGmbH_AccountCurrentResults_10.2026_Runoff_NA.xlsx"
    mn.touch()
    empty.touch()
    assert I.split_files(tmp_path, country, "2026-10") == {"IIP1bn+": mn, "Runoff": empty}


def test_transaction_parity_report():
    result = I.TransactionParity("Germany", "2026-09", {"Sub1bn": {"1", "2"}}, {"Sub1bn": {"2", "3"}}, [])
    assert not result.matches
    assert "only built ['3']" in result.report() and "only sent ['1']" in result.report()


def test_sent_files_found_split_first_then_single(tmp_path):
    country = I.COUNTRIES["deu"]
    (tmp_path / "2026-09" / "Day 5" / "New Allianz").mkdir(parents=True)
    split = tmp_path / "2026-09" / "Day 5" / "New Allianz" / "Allianz_Germany_AccountCurrentResults - 9.2026 - Runoff.xlsx"
    split.touch()
    assert I.split_files(tmp_path, country, "2026-09") == {"Runoff": split}
    (tmp_path / "2026-10" / "Day 5").mkdir(parents=True)
    single = tmp_path / "2026-10" / "Day 5" / "AllianzDEAccountCurrentResults-October 2026.xlsx"
    single.touch()
    assert I.split_files(tmp_path, country, "2026-10") == {}
    assert I.single_files(tmp_path, country, "2026-10") == [single]
    aus = tmp_path / "2026-10" / "Day 5" / "AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv"
    aus.touch()
    assert I.single_files(tmp_path, I.COUNTRIES["aus"], "2026-10") == [aus]


# ── Allianz UK ────────────────────────────────────────────────────────────────────────────────

def test_uk_gate_joined_columns_limits_and_layer_book():
    uk = T.UK_SUBSIDIARY
    df = _joined(
        {"Internal ID": [1, 2, 3, 4], "External ID": ["a", "b", "c", "d"],
         "Policy Effective Date": ["08-31-26", "09-01-26", "10-01-26", "10-01-26"],
         "Total Bound Premium": ["100.00", "-50.00", "10.00", "1.00"], "Allianz Quota Share %": ["50.0%"] * 4,
         "Excess Layer": ["0", "1", "0", "0"], "Insurance Program": ["UNITED KINGDOM"] * 4,
         "Aggregate Total Limit": ["1,000,000", "2000000", None, "-"], "Phising Sublimit": [None, "5", "6", "7"]},
        {"Internal ID": [1, 2, 3, 4], "Allianz Quota Share": [0.5] * 4, "Subsidiary [Agency Customer]": [uk, uk, uk, DEU],
         "Policy Subsidiary": [None, uk, uk, DEU]},
    )
    df["Lim Internal ID"] = [1, 2, None, None]
    df["Lim Per Event Limit"] = ["1000000", "2,000,000", None, None]
    df["Lim Surplus 3.0"] = ["Yes", "No", None, None]
    df["CT Uk Company Classification"] = ["micro", None, "small", None]
    out = T.allianz_uk_master_gate(df)
    assert list(out["Internal ID"]) == [1, 2, 3]  # 4 is Germany
    out = T.allianz_uk_fill_limits(T.allianz_uk_joined_columns(out))
    assert list(out["Uk Company Classification"]) == ["micro", "Other", "small"]
    assert list(out["Surplus 3.0"].fillna("")) == ["Yes", "No", ""]  # passed through, not cleaned
    assert list(out["Aggregate Total Limit"]) == [1_000_000, -2_000_000, 0]  # TBP's sign, no share
    assert list(out["Per Event Limit"]) == [500_000, -1_000_000, 0]  # Allianz's share, as the sends
    assert list(out["Phising Sublimit"]) == [0, -5, 6]
    out = T.allianz_uk_layer_book(T.allianz_intl_book(out))
    assert list(out["Book"]) == ["Primary - Runoff", "Excess - Sub1bn", "Primary - Sub1bn"]


def test_uk_formats_keep_policy_effective_date_a_real_date():
    df = pd.DataFrame({"Policy Effective Date": ["10-30-25"], "Transaction Effective Date": [datetime.date(2026, 10, 30)],
                       "TCPA": [False], "Carrier Referral": [False], "Total Bound Premium": ["23371.00"]})
    out = T.allianz_uk_formats(df)
    assert out["Policy Effective Date"].iloc[0] == pd.Timestamp(2025, 10, 30)
    assert out["Transaction Effective Date"].iloc[0] == "10-30-26"
    assert out["TCPA"].iloc[0] is False or out["TCPA"].iloc[0] == False  # noqa: E712
    assert out["Carrier Referral"].iloc[0] == "No"
    assert out["Total Bound Premium"].iloc[0] == 23371.0


def test_uk_eight_files_and_extra_joins():
    uk = I.COUNTRIES["uk"]
    assert uk.books == I.UK_BOOKS and len(uk.books) == 8
    assert uk.outputs[0]["file_name"] == "Allianz_UK_AccountCurrentResults - {M}.{YYYY} - Primary - Runoff.xlsx"
    assert len(uk.columns) == 110 and uk.columns[-1] == T.UK_CLASSIFICATION
    assert [j.report for j in uk.extra_joins] == [I.UK_LIMITS_REPORT, I.CUSTOMER_TYPE_REPORT]
    assert I.UK_LIMITS_PREP["select_columns"]["columns"][0] == "Lim Internal ID"


def test_customer_type_list_keeps_the_classified_ids_once(tmp_path):
    looker = tmp_path / "Allianz UK - Customer Type 2026-12-02T2050.csv"
    pd.DataFrame({"Unnamed: 0": [1, 2, 3, 4, 5], "Uk Company Classification": ["micro", None, "small", "small", "micro"],
                  "Transaction ID": ["T1", "T2", None, "T3", "T1"], "Invoice ID": [1] * 5, "Invoice Number": [1] * 5}
                 ).to_csv(looker, index=False)
    out = I.customer_type_list(looker)
    assert list(out.columns) == ["CT Transaction ID", "CT Uk Company Classification"]
    assert out.values.tolist() == [["T1", "micro"], ["T3", "small"]]


def test_sent_files_two_otc_uk_files_in_allianz_master_files(tmp_path):
    folder = tmp_path / "2026-10" / "Day 5" / "Allianz Master Files"
    folder.mkdir(parents=True)
    files = [folder / f"AllianzAccountUKCurrentResults - 10.2026 - {p}.xlsx" for p in ("Primary", "Excess")]
    for f in files:
        f.touch()
    assert I.single_files(tmp_path, I.COUNTRIES["uk"], "2026-10") == files


# ── HDI Australia ─────────────────────────────────────────────────────────────────────────────

def test_hdi_gate_reads_the_hdi_quota_share_not_allianzs():
    df = _joined(
        {"Internal ID": [1, 2, 3], "HDI Quota Share": [0.25, 0.25, 0.25]},
        {"Internal ID": [1, 2, 3], "HDI Quota Share": [0.25, 0.0, 0.25], "Allianz Quota Share": [0.0, 1.0, 0.0],
         "Subsidiary [Agency Customer]": [AUS, AUS, DEU], "Policy Subsidiary": [AUS, AUS, ""]},
    )
    out = T.hdi_aus_master_gate(df)
    assert list(out["Internal ID"]) == [1]  # 2 has no HDI share, 3 isn't Australia
    assert list(out.columns) == ["Internal ID", "HDI Quota Share"]  # the search's own share kept


def test_hdi_gst_and_states_at_hdis_share():
    df = pd.DataFrame({
        "Annual Gross Written Premium": [-200.0], "Base Premium Amount": [-200.0], "Stamp Duty Total": ["-20"],
        "HDI Quota Share": [0.25], **{c: [8.0] for c in T.AUS_STATE_COLUMNS},
    })
    out = T.hdi_aus_gst_stamp_duty(df)
    assert out.loc[0, "Annual GST"] == -20.0 and out.loc[0, "Premium GST"] == -20.0
    assert out.loc[0, "Gross Premium Amount"] == -240.0
    assert out.loc[0, "Australia NSW SD"] == -2.0  # signed by the premium, at 25%
    assert "HDI Quota Share" not in out.columns


def test_hdi_stops_on_a_broken_stamp_duty():
    df = pd.DataFrame({
        "Annual Gross Written Premium": [100.0, 100.0], "Base Premium Amount": [100.0, 100.0],
        "Stamp Duty Total": ["ERROR: Invalid Expression", None], "HDI Quota Share": [0.25, 0.25],
        **{c: [0.0, 0.0] for c in T.AUS_STATE_COLUMNS},
    })
    with pytest.raises(ValueError, match="10442"):
        T.hdi_aus_gst_stamp_duty(df)
    assert T.hdi_aus_gst_stamp_duty(df.iloc[[1]]).loc[1, "Stamp Duty Total"] == 0  # blank is fine


def test_allianz_aus_math_unchanged_by_the_shared_helper():
    df = pd.DataFrame({
        "Annual Gross Written Premium": [100.0], "Base Premium Amount": [100.0], "Stamp Duty Total": [9.0],
        "Allianz Quota Share": [0.5], **{c: [4.0] for c in T.AUS_STATE_COLUMNS},
    })
    out = T.allianz_aus_gst_stamp_duty(df)
    assert out.loc[0, "Gross Premium Amount"] == 119.0 and out.loc[0, "GWP NSW Premium"] == 2.0
    assert "Allianz Quota Share" not in out.columns


def test_hdi_canada_limits_fill_and_sign_and_drop_the_stray_id():
    df = pd.DataFrame({
        "Internal ID": [1, 2], "Internal ID.1": [1, 2], "Total Bound Premium": [-10.0, 10.0],
        "HDI Limit of Liability": ["$1,000,000", None], "Phishing Sublimit": ["250000", "-"],
    })
    out = T.hdi_can_fill_limits(df)
    assert "Internal ID.1" not in out.columns
    assert list(out["HDI Limit of Liability"]) == [-1000000, 0]
    assert list(out["Phishing Sublimit"]) == [-250000, 0]


def test_hdi_australia_reports_are_one_unfiltered_file_each():
    for key, fmt in (("hdi-aus", "xlsx"), ("hdi-aus-can", "csv")):  # HDI AUS goes out as xlsx (Oct / Nov 2026 sends)
        c = I.COUNTRIES[key]
        assert c.function_set.startswith("HDI ") and not c.split
        [out] = c.outputs
        assert out["format"] == fmt and out["filter_column"] is None and out["filter_value"] is None
        assert "allianz_intl_book" not in c.members and c.members[0] == "hdi_aus_master_gate"
    assert I.COUNTRIES["hdi-aus"].columns == I.AUS_COLUMNS
    assert I.COUNTRIES["hdi-aus"].control_file["file_name"] == "HDI AUS Control - {YYYY-MM}.csv"
    assert any(s.name == "HDI AUS AC" for s in BDX_REPORTS)
