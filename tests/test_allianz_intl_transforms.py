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


def test_gate_keeps_the_masters_arch_segment_and_the_joined_reports():
    df = _joined(
        {"Internal ID": [1], "Total Bound Premium": [10.0]},
        {"Internal ID": [1], "Allianz Quota Share": [1.0], "Subsidiary [Agency Customer]": [DEU],
         "Policy Subsidiary": [DEU], "Arch Segment": ["Large Market"], "Total Bound Premium": [999.0]},
    )
    df["PL Arch Segment"] = ["SME"]
    out = T.allianz_deu_master_gate(df)
    assert out.loc[0, "Total Bound Premium"] == 10.0  # the AC's, not the Master's
    assert out.loc[0, T.MASTER_SEGMENT] == "Large Market"
    assert out.loc[0, "PL Arch Segment"] == "SME"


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

def test_book_runoff_before_sept_2026_then_segment_master_first():
    df = pd.DataFrame({
        "Policy Effective Date": ["08-31-26", "09-01-26", "09-01-26", "10-01-26", "10-01-26"],
        T.MASTER_SEGMENT: ["Large Market", None, "Large Market", None, ""],
        "PL Arch Segment": ["Large Market", "Large Market", "SME", "SME", None],
    })
    out = T.allianz_intl_book(df)
    assert list(out["Book"]) == ["Runoff", "1bn+", "1bn+", "Sub1bn", "Sub1bn"]
    assert out.loc[4, "Arch Segment"] is pd.NA or pd.isna(out.loc[4, "Arch Segment"])


def test_book_reads_real_dates_too():
    df = pd.DataFrame({"Policy Effective Date": pd.to_datetime(["2026-08-15", "2026-09-15"]),
                       "PL Arch Segment": ["Large Market", "Large Market"]})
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


def test_eu_taxes_from_the_looker_signed_zero_on_zero_premium_and_ac_wins():
    df = pd.DataFrame({
        "Total Bound Premium": [-100.0, 0.0, 50.0],
        "Looker DE Tax Amount": ["1,000.50", "217.36", None],
        "Looker SL Tax Amount": [None, None, "6.76"],
        "Looker Business Interruption Sublimit": ["1,000,000", "5", "6"],
        "System Improvement Sublimit": [1, 2, 3],  # Denmark's export has it: the AC's copy stays
        "Looker System Improvement Sublimit": [9, 9, 9],
    })
    out = T.allianz_eu_tax_columns(df)
    assert list(out["DE Tax Amount"]) == [-1000.5, 0.0, 0.0]
    assert list(out["AT Tax Amount"]) == [0.0, 0.0, 0.0]
    assert out["SL Tax Amount"].isna().tolist() == [True, True, False]
    assert out.loc[2, "SL Tax Amount"] == 6.76
    assert list(out["System Improvement Sublimit"]) == [1, 2, 3]
    assert out.loc[0, "Business Interruption Sublimit"] == "1,000,000"  # filled to a number by fill_limits


def test_domestic_tax_only_where_the_looker_has_none():
    taxes = {t: [0.0, 0.0, 5.0] for t in T.LOOKER_TAX_COLUMNS.values()}
    df = pd.DataFrame({"Total Bound Premium": [3600.0, 0.0, 100.0], **taxes})
    dk = T.allianz_dnk_danish_tax(df)
    assert list(dk["DK Tax Amount"]) == [39.6, 0.0, 5.0]
    fr = T.allianz_fra_french_tax(df)
    assert list(fr["FR Tax Amount"]) == [324.0, 0.0, 5.0]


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
    assert {o["filter_value"] for o in country.outputs} == set(I.BOOKS)
    assert len({o["file_name"] for o in country.outputs}) == 3
    assert all(o["format"] == "xlsx" and o["columns"] == list(country.columns) for o in country.outputs)
    assert country.control_file["file_name"] != "Day 5 Control - {YYYY-MM}.csv"  # never Allianz US's control file
    assert any(s.name == country.report for s in BDX_REPORTS)


def test_column_counts_match_the_latest_sends():
    assert [len(c.columns) for c in I.COUNTRIES.values()] == [49, 88, 108, 107, 109, 92, 109, 49, 78]


def test_output_names_follow_the_new_allianz_files():
    assert I.COUNTRIES["deu"].files["Sub1bn"] == "Allianz_Germany_AccountCurrentResults - {M}.{YYYY} - Sub1bn.xlsx"
    assert I.COUNTRIES["ukbranch"].files["1bn+"] == "Allianz_UKBranchofGmbH_AccountCurrentResults_{M}.{YYYY}_1bn+.xlsx"
    assert I.COUNTRIES["aus-uk"].files["Sub1bn"].endswith("- UK Format - Non-LM.xlsx")
    assert I.COUNTRIES["aus"].output_name("1bn+") == "LM"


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


def test_looker_pattern_takes_the_incl_premium_title():
    from pipeui.backend.domain.sources.create import pattern_matches

    spec = next(s for s in BDX_REPORTS if s.name == I.LOOKER_REPORT)
    assert pattern_matches(spec.pattern, "Germany report for Allianz (incl. Premium) 2026-11-04T1111.csv")
    assert pattern_matches(spec.pattern, "Germany report for Allianz 2026-10-08T1142.csv")


def test_offline_books_gate_and_split_like_the_pipeline():
    export = pd.DataFrame({"Internal ID": pd.array([1, 2, 3], dtype="Int64"),
                           "Policy Effective Date": ["08-01-26", "09-15-26", "09-15-26"]})
    master = pd.DataFrame({"Internal ID": [1, 2, 3], "Allianz Quota Share": [1.0, 1.0, 1.0],
                           "Subsidiary [Agency Customer]": [DEU, DEU, DNK], "Policy Subsidiary": [DEU, DEU, DNK]})
    segments = pd.DataFrame({"PL Internal ID": [2], "PL Arch Segment": ["Large Market"]})
    out = I.offline_books(export, master, segments, I.COUNTRIES["deu"])
    assert out[["Internal ID", "Book"]].values.tolist() == [[1, "Runoff"], [2, "1bn+"]]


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
    assert I.single_file(tmp_path, country, "2026-10") == single
    aus = tmp_path / "2026-10" / "Day 5" / "AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv"
    aus.touch()
    assert I.single_file(tmp_path, I.COUNTRIES["aus"], "2026-10") == aus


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


def test_hdi_reports_are_one_unfiltered_csv_each():
    for key in ("hdi-aus", "hdi-aus-can"):
        c = I.COUNTRIES[key]
        assert c.function_set.startswith("HDI ") and not c.split
        [out] = c.outputs
        assert out["format"] == "csv" and out["filter_column"] is None and out["filter_value"] is None
        assert "allianz_intl_book" not in c.members and c.members[0] == "hdi_aus_master_gate"
    assert I.COUNTRIES["hdi-aus"].columns == I.AUS_COLUMNS
    assert I.COUNTRIES["hdi-aus"].control_file["file_name"] == "HDI AUS Control - {YYYY-MM}.csv"
    assert any(s.name == "HDI AUS AC" for s in BDX_REPORTS)
