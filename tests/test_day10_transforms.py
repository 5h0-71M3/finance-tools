"""The Day 10 carriers ported from otc (Fortegra's Master gate, Zurich AC / Premium / Crime) and the
wiring they added to bdx_reports/allianz_intl.py (copies, per-file renames, repeated-ID checks)."""
from pathlib import Path

import pandas as pd

from finance_tools.bdx_reports import allianz_intl as I
from finance_tools.bdx_reports import msig_aus as M
from finance_tools.bdx_reports.manifest import BDX_REPORTS
from finance_tools.pipeui_functions.allianz_intl import transforms as T

US = T.US_SUBSIDIARY


# ── Fortegra: the Master's transformed output, cut by a SQL filter first ─────────────────────────

def test_fortegra_gate_reads_the_master_columns_and_drops_them():
    df = pd.DataFrame({
        "Internal ID": [3, 1, 2, 1],
        "Insured Name": ["c", "a", "b", "a"],
        "Master Fortegra Quota Share": [1.0, 1.0, 0.0, 1.0],
        "Master Subsidiary": [US, US, US, US],
    })
    out = T.fortegra_master_gate(df)
    assert list(out["Internal ID"]) == [1, 3]  # 2 has no share; the repeated 1 goes out once
    assert list(out.columns) == ["Internal ID", "Insured Name"]


def test_fortegra_gate_needs_the_us_subsidiary():
    df = pd.DataFrame({"Internal ID": [1, 2], "Master Fortegra Quota Share": [1.0, 1.0],
                       "Master Subsidiary": [US, T.UK_SUBSIDIARY]})
    assert list(T.fortegra_master_gate(df)["Internal ID"]) == [1]


def test_fortegra_country_filters_on_its_master_share_before_its_set():
    fortegra = I.COUNTRIES["fortegra"]
    assert fortegra.master_columns == "Fortegra Quota Share"
    assert {j.left_col for j in fortegra.extra_joins} == {"Internal ID", "Coalition Policy Number"}  # unprefixed


# ── the gate's options for Zurich ─────────────────────────────────────────────────────────────

def _joined(ac: dict, master: dict) -> pd.DataFrame:
    left = pd.DataFrame(ac).rename(columns=lambda c: f"{T.AC_PREFIX} {c}")
    return left.merge(pd.DataFrame(master), how="left", left_on=f"{T.AC_PREFIX} Internal ID", right_on="Internal ID")


def test_gate_works_with_only_policy_subsidiary_and_keeps_rows_per_row_key():
    # the MPL Master has Policy Subsidiary but no agency subsidiary; Crime has several lines per ID
    df = _joined(
        {"Internal ID": [7, 7, 8, 9], "Crime Row": [3, 1, 2, 4]},
        {"Internal ID": [7, 8, 9], "Zurich Quota Share": [1.0, 0.0, 1.0], "Policy Subsidiary": [US, US, "Other"]},
    )
    out = T._gate(df, US, T.AC_PREFIX, "Zurich Quota Share", row_key="Crime Row")
    assert list(out["Crime Row"]) == [1, 3]
    assert list(out["Internal ID"]) == [7, 7]


def test_zurich_looker_gate_takes_the_internal_id_from_the_transaction_report():
    df = pd.DataFrame({
        "AC Netsuite Transaction Id": ["MPL 1-00-1000-RN", "MPL 2-00-1000-RN", "MPL 3-00-1000-RN"],
        "AC Total Price": [100, 200, 300],
        "Txn Internal ID": [11, 12, None],  # the third isn't on the transaction report
        "Txn Transaction ID": ["MPL 1-00-1000-RN", "MPL 2-00-1000-RN", None],
        "Internal ID": [11, 12, None],
        "Zurich Quota Share": [1.0, 1.0, None],
        "Policy Subsidiary": [US, US, None],
    })
    out = T.zurich_premium_master_gate(df)
    assert list(out["Internal ID"]) == [11, 12]
    assert "Netsuite Transaction ID" in out.columns  # otc's name for the Looker header
    assert not any(c.startswith("Txn ") for c in out.columns)


# ── Zurich transforms ─────────────────────────────────────────────────────────────────────────

def _zurich_ac(**overrides) -> pd.DataFrame:
    row = {c: "x" for c in T.ZURICH_AC_COLUMNS}
    row.update({"Internal ID": 1, "Transaction ID": "MPL 1-00-1000-RN", "Policy Number": 20,
                "Transaction Effective Date": pd.Timestamp("2026-10-15"),
                "Month Reported": pd.Timestamp("2026-10-31"), "Transaction Type": "Issuance",
                "Gross Premium": 1000, "Coalition Commission $": 300, "Net Premium Amount": 700,
                "Surcharge Total": 0})
    row.update(overrides)
    return pd.DataFrame([row])


def test_zurich_ac_adds_a_surcharge_row_and_sorts_by_policy():
    df = pd.concat([_zurich_ac(**{"Surcharge Total": 20}),
                    _zurich_ac(**{"Internal ID": 2, "Policy Number": 10, "Transaction ID": "MPL 2-00-1000-RN"})],
                   ignore_index=True)
    out = T.zurich_ac_surcharge(df)
    assert list(out.columns) == list(T.ZURICH_AC_COLUMNS)
    assert list(out["Policy Number"]) == [10, 20, 20]
    surcharge = out.iloc[2]
    assert surcharge["Transaction ID"] == "MPL 1-00-1000-RN-surcharge"
    assert surcharge["Transaction Type"] == "Surcharge"
    assert (surcharge["Gross Premium"], surcharge["Coalition Commission $"], surcharge["Net Premium Amount"]) == (20, 0, 20)
    assert out.iloc[1]["Transaction Effective Date"] == "10/15/2026"  # NetSuite's m/d/yyyy


def test_zurich_ac_relabels_soft_deletes_by_gross_premium():
    df = pd.concat([_zurich_ac(**{"Transaction Type": "soft delete", "Gross Premium": -5}),
                    _zurich_ac(**{"Transaction Type": "soft delete", "Gross Premium": 5, "Policy Number": 30})],
                   ignore_index=True)
    assert list(T.zurich_ac_surcharge(df)["Transaction Type"]) == ["Cancellation - Flat", "Endorsement"]


def test_zurich_premium_columns_follow_otc():
    df = pd.DataFrame({
        "Netsuite Transaction ID": ["MPL 1-00-1000-RN", "MPL 2-00-1001-E-BE1", "MPL 3-00-1001-E", "MPL 4-00-1000-N"],
        "Insured Name [Customer Name]": ["Acme Co-uuid1", "Big-Name LLC-uuid2", None, "Plain"],
        "Transaction Description": ["Issuance", "Cancellation - Flat", "soft delete", None],
        "Total Price": [100, -50, -10, 0],
    })
    out = T.zurich_premium_columns(df)
    assert list(out["Direct Commission"]) == [0.30] * 4
    assert list(out["Insured Name [Customer Name]"]) == ["Acme Co", "Big-Name LLC", "Missing", "Plain"]
    # a negative soft delete is still an Endorsement here (cancel_mod off); a binder edit too
    assert list(out["Transaction Description"]) == ["Issuance", "Endorsement", "Endorsement", ""]


def test_zurich_crime_cut_keys_on_lookers_row_number(tmp_path: Path):
    path = tmp_path / "Exec Risks Zurich Crime Premium Report (x) 2026-11-06T1734.xlsx"
    pd.DataFrame({"Unnamed: 0": [1, 2], "Netsuite Transaction Id": ["A-BE0", "A-BE0"], "Premium": [-4, -2]}) \
        .rename(columns={"Unnamed: 0": ""}).to_excel(path, index=False)
    out = I.zurich_crime_list(path)
    assert list(out.columns) == [T.CRIME_ROW, "Netsuite Transaction ID", "Premium"]
    assert list(out[T.CRIME_ROW]) == [1, 2]


# ── Zurich wiring ─────────────────────────────────────────────────────────────────────────────

def test_zurich_files_are_copies_not_a_book_split():
    for key in ("zurich", "zurich-premium", "zurich-crime"):
        country = I.COUNTRIES[key]
        assert not country.filtered
        assert all(o["filter_column"] is None for o in country.outputs)
        assert country.master_report == I.MPL_MASTER


def test_zurich_carrier_copy_puts_the_netsuite_id_under_transaction_id():
    premium = I.COUNTRIES["zurich-premium"]
    external = premium.build_columns(I.ZURICH_EXTERNAL)
    assert len(external) == 90 and external[:3] == ["Internal ID", "Transaction ID", "Transaction Number"]
    assert not set(external) & {"Policy Issued Date Date", "Transaction Creation Date Date", "Netsuite Transaction ID"}
    assert premium.file_renames[I.ZURICH_EXTERNAL] == {
        "Transaction ID": I.ZURICH_LOOKER_TRANSACTION_ID, "Netsuite Transaction ID": "Transaction ID"}
    assert I.COUNTRIES["zurich-crime"].build_columns(I.ZURICH_EXTERNAL) == [
        "Internal ID", "Transaction ID", "Transaction Number", "Form Code", "Exposure", "Premium", "Deductible"]


def test_zurich_looker_reports_join_the_transaction_report_for_their_internal_id():
    premium, crime = I.COUNTRIES["zurich-premium"], I.COUNTRIES["zurich-crime"]
    assert premium.id_join.left_col == "AC Netsuite Transaction Id"  # the Looker header
    assert crime.id_join.left_col == "AC Netsuite Transaction ID"  # the cut renames it
    assert premium.master_left == crime.master_left == "Txn Internal ID"
    # the STM Transaction Report's one prep serves MSIG AUS and Zurich
    renames = M.PREPS["STM Transaction Report"]["rename"]["renames"]
    assert renames[M.TXN_ID] == "Txn Transaction ID"
    assert premium.id_join.prep is M.PREPS["STM Transaction Report"]


def test_masterfile_reports_load_the_master_sheet():
    masters = {r.name: r for r in BDX_REPORTS if r.system == "masterfile"}
    assert {n: r.sheet_name for n, r in masters.items()} == {"Allianz US Master": "Master", "MPL Master": "Master"}


# ── the check pairs repeated IDs by content ───────────────────────────────────────────────────

def test_compare_pairs_repeated_internal_ids_whatever_the_order():
    built = pd.DataFrame({"Internal ID": ["1", "1", "2"], "Transaction ID": ["a-surcharge", "a", "b"],
                          "Gross Premium": ["20", "1000", "5"]})
    sent = built.iloc[[1, 0, 2]].reset_index(drop=True)
    parity = I._compare("Zurich", built, sent)
    assert not parity.column_diffs and not parity.only_built and not parity.only_sent


def test_deleted_transaction_ids_lose_only_their_uuid():
    ids = pd.Series(["CCP1190725-00-DELETED-870d36b2-e0e0-454d-9ef5-2c1ac94faa53-NH-1000-N",
                     "C-4MP6-092569-CEPSME-2026-DELETED-5157c488-3bbc-4a06-be35-49db6fdac2dd-WI-1000-N",
                     "CCP1-00-NH-1000-N"])
    assert list(T._parse_deleted_transaction_id(ids)) == [
        "CCP1190725-00-DELETED-NH-1000-N", "C-4MP6-092569-CEPSME-2026-DELETED-WI-1000-N", "CCP1-00-NH-1000-N"]
