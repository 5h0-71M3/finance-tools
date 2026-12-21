"""finance-tools bdx-checks: Day-level checks on the sent BDX files (finance_tools/bdx_checks)."""
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from finance_tools.bdx_checks import checks as C
from finance_tools.bdx_checks import report as R
from finance_tools.bdx_checks.files import day_files


def _by_total(results, total):
    return next(r for r in results if r.summary.startswith(next(t.label for t in C.TAX_TIES if t.total == total)))


def test_eu_total_ties_to_the_country_taxes_with_text_numbers_and_blanks():
    df = pd.DataFrame({
        "Internal ID": [1, 2, 3],
        "Allianz Total Taxes & Levies": ["$1,100.00", "(50.00)", "10"],
        "DE Tax Amount": [1000.0, -50.0, None],
        "FR Tax Amount": ["100", None, "9.00"],
        "Allianz Bound Premium": [5000, 5000, 5000],  # not a tax: never a part
    })
    [result] = C.tax_ties_to_total(df, "f.xlsx")
    assert result.status == C.FAIL and result.off == 1
    assert result.rows["Internal ID"].tolist() == [3]
    assert result.rows.loc[0, "Difference"] == 1.0
    assert result.rows.loc[0, "Non-zero parts"] == "FR Tax Amount 9.00"


def test_stamp_duty_and_gross_premium_ties():
    df = pd.DataFrame({
        "Internal ID": [7, 8],
        "Stamp Duty Total": [45.18, 10.0],
        "Australia NSW SD": [0.57, 4.0], "Australia VIC SD": [42.1, 6.0], "Australia QLD SD": [2.55, 0.0],
        "Base Premium Amount": [100.0, 200.0], "Premium GST": [10.0, 20.0], "Gross Premium Amount": [155.18, 230.0],
    })
    results = C.tax_ties_to_total(df, "aus.csv")
    stamp = _by_total(results, "Stamp Duty Total")
    assert stamp.status == C.FAIL and stamp.rows["Internal ID"].tolist() == [7]  # 45.22 vs 45.18
    assert _by_total(results, "Gross Premium Amount").status == C.PASS
    assert C.tax_ties_to_total(df, "aus.csv", tolerance=0.05)[0].status == C.PASS
    df["Stamp Duty Total"] = [45.19, 10.0]  # 3 cents: rounding, within the default
    assert _by_total(C.tax_ties_to_total(df, "aus.csv"), "Stamp Duty Total").status == C.PASS


def test_zurich_surcharge_counts_the_florida_columns():
    df = pd.DataFrame({"Internal ID": [1, 2], "Surcharge Total": [16, -40], "FL482": [16, None],
                       "Admin Fee": [0, 0]})
    [result] = C.tax_ties_to_total(df, "zurich.xlsx")
    assert result.rows["Internal ID"].tolist() == [2]


def test_files_without_a_total_or_without_taxes_are_n_a():
    no_total = pd.DataFrame({"DE Tax Amount": [19.0], "Total Bound Premium": [100.0], "Insured GST Status": ["Y"]})
    [result] = C.tax_ties_to_total(no_total, "de.xlsx")
    assert result.status == C.NA and "1 tax fields sum to 19.00" in result.summary and "100.00" in result.summary
    [none] = C.tax_ties_to_total(pd.DataFrame({"Total Bound Premium": [1.0], "Transaction Description": ["x"]}), "x")
    assert none.status == C.NA and none.summary == "no tax fields"


def test_intl_allianz_taxes_tie_to_the_master_passthrough_per_row():
    master = pd.DataFrame({"Internal ID": [1, 2.0, " 3"],
                           C.MASTER_PASSTHROUGH: [19.0, 10.0, 0]})
    passthrough = C.master_lookup(master)
    df = pd.DataFrame({"Internal ID": [1, 2, 3, None], "DE Tax Amount": ["19", 7, None, 26],
                       "FR Tax Amount": [0, 1, 0, 0], "SL Tax Amount": [0, 0, 500, 0]})
    (result,) = C.tax_ties_to_master(df, "Allianz_Germany_AccountCurrentResults - 11.2026 - Sub1bn.xlsx",
                                     lookup=passthrough)
    assert result.status == C.FAIL and result.off == 1 and result.checked == 3  # SL excluded, totals row left out
    assert list(result.rows["Difference"]) == [-2.0]


def test_tax_to_master_skips_us_and_explains_layouts_without_country_taxes():
    passthrough = C.master_lookup(pd.DataFrame({"Internal ID": [1], C.MASTER_PASSTHROUGH: [12.5]}))
    df = pd.DataFrame({"Internal ID": [1], "Total Bound Premium": [100]})
    assert C.tax_ties_to_master(df, "AllianzAccountCurrentResults - Admitted - 11.2026.csv", lookup=passthrough) == []
    (result,) = C.tax_ties_to_master(df, "Allianz_UK_AccountCurrentResults - 11.2026 - Primary - Sub1bn.xlsx",
                                     lookup=passthrough)
    assert result.status == C.NA and "12.50" in result.summary


def test_australia_stamp_duty_ties_to_the_master_at_the_allianz_share():
    lookup = C.master_lookup(pd.DataFrame({"Internal ID": [1, 2], C.MASTER_PASSTHROUGH: [337.98, 10.0],
                                           C.MASTER_STAMP_DUTY: [168.99, 5.0], C.MASTER_ALLIANZ_SHARE: [50, 0.75]}))
    df = pd.DataFrame({"Internal ID": [1, 2], "Coalition Policy Number": ["C-1", "C-2"],
                       "Stamp Duty Total": [84.50, 4.0]})
    (result,) = C.tax_ties_to_master(df, "AllianzAccount_Australia_CurrentResults - 11.2026 - All - Runoff.xlsx",
                                     lookup=lookup)
    assert result.status == C.FAIL and result.off == 1  # 84.50 ≈ 168.99 × 50%; 4.00 ≠ 5.00 × 75%
    assert list(result.rows["Coalition Policy Number"]) == ["C-2"]


def test_package_keys_and_nyftz_are_listed_for_hand_filling():
    df = pd.DataFrame({"Internal ID": [1, 2, 3, 4], "Coalition Policy Number": ["C-1", "C-2", "C-3", "C-4"],
                       "Endorsement Number": [None, "E2", None, None],
                       "Transaction Description": ["Cancellation - Flat", "Endorsement", "Endorsement", "Endorsement"],
                       "Total Bound Premium": [100, -50, 0, 20], "Package Keys": [None, " ", None, "limits"],
                       "Insured State": ["NY", "NY", "CA", "ny"], "NYFTZ": ["2-13000", None, None, None]})
    (keys,) = C.package_key_filled(df, "x.csv")
    assert keys.status == C.REVIEW and keys.off == 2  # the $0 line isn't listed
    issuance = df.assign(**{"Transaction Description": "Issuance"})
    assert C.package_key_filled(issuance, "x.csv")[0].status == C.PASS  # issuances carry no key
    assert list(keys.rows["Policy Number"]) == ["C-1", "C-2"] and keys.rows.loc[1, "Endorsement #"] == "E2"
    (ny,) = C.nyftz_filled(df, "x.csv")
    assert ny.status == C.REVIEW and list(ny.rows["Policy Number"]) == ["C-2", "C-4"]
    assert C.package_key_filled(df.drop(columns="Package Keys"), "x.csv") == []


def test_blank_state_fee_in_a_fee_state_is_listed():
    df = pd.DataFrame({"Internal ID": [1, 2, 3, 4], "Coalition Policy Number": ["C-1", "C-2", "C-3", "C-4"],
                       "Insured State": ["FL", "nj", "CA", "KY"], "State Fee": [None, 0, None, 12.5]})
    (result,) = C.state_fee_filled(df, "AllianzAccountCurrentResults - Admitted - 11.2026.csv")
    assert result.status == C.REVIEW and list(result.rows["Policy Number"]) == ["C-1"]  # 0 counts as filled


def test_bound_before_the_new_paper_is_listed_for_the_carrier_payable_section():
    df = pd.DataFrame({"Internal ID": [1, 2, 3], "Coalition Policy Number": ["C-1", "C-2", "C-3"],
                       "Policy Effective Date": ["11-04-26", "09-01-26", "08-31-26"],
                       "Transaction Effective (Bind) Date": ["07-28-26", "09-02-26", "08-01-26"]})
    (result,) = C.bound_in_prior_month(df, "Allianz_Germany_AccountCurrentResults - 11.2026 - Sub1bn.xlsx")
    assert result.status == C.REVIEW and list(result.rows["Policy Number"]) == ["C-1"]
    assert C.bound_in_prior_month(df, "AllianzAccountCurrentResults - Admitted - 11.2026.csv") == []


def _write_day(root: Path) -> Path:
    day = root / "2026-10" / "Day 10"
    (day / "NA").mkdir(parents=True)
    (day / "Support").mkdir()
    pd.DataFrame({"Internal ID": [10718163], "Stamp Duty Total": [2.82], "Australia NSW SD": [-84.50]}) \
        .to_csv(day / "MSIG.csv", index=False)
    pd.DataFrame({"Internal ID": [1], "Allianz Total Taxes & Levies": [5.0], "FR Tax Amount": [5.0]}) \
        .to_excel(day / "NA" / "France_NA.xlsx", index=False)
    pd.DataFrame({"a": [1]}).to_csv(day / "Support" / "Day 10 Control.csv", index=False)
    (day / "~$MSIG.xlsx").write_bytes(b"")
    return day


def test_day_files_finds_na_and_skips_support_and_lock_files(tmp_path):
    _write_day(tmp_path)
    assert [p.name for p in day_files(tmp_path, "2026-10", 10)] == ["MSIG.csv", "France_NA.xlsx"]


def test_report_html_lists_the_rows_off(tmp_path):
    _write_day(tmp_path)
    report = R.run(tmp_path, "2026-10", 10)
    assert [f.failed for f in report.files] == [True, False]
    html = R.render_html(report)
    assert 'id="todo"' in html and "10718163" in html and "NA/France_NA.xlsx" in html
    assert "Live recheck" in html and 'id="recheck"' not in html  # a plain file: no Recheck button
    assert 'id="recheck"' in R.render_html(report, live=True, version="1")


def test_cli_writes_the_report(tmp_path):
    from finance_tools.cli import app

    _write_day(tmp_path)
    out = tmp_path / "report.html"
    result = CliRunner().invoke(app, ["bdx-checks", "--month", "2026-10", "--day", "10", "--folder", str(tmp_path),
                                      "--out", str(out), "--no-open"])
    assert result.exit_code == 0, result.output
    assert "1 files with check rows off" in " ".join(result.output.split()) and "10718163" in out.read_text()


# ── deliverables and tie-out, computed from the Masterfile's Master sheet ──────────────────────

from finance_tools.bdx_checks import master as MF
from finance_tools.bdx_checks import splits as S

COALITION = S.US
GERMANY = S.INTL.DEU_SUBSIDIARY
QUOTA_SHARES = ("Allianz Quota Share", "Lloyds Quota Share", "MSIG Quota Share", "Hartford Quota Share",
                "Chaucer Quota Share", "HDI Quota Share")


def _row(sub=COALITION, eff="2026-10-01", tbp=100.0, agency=None, layer=0, umr=None, state="CA", market="ADMITTED",
         program=None, mn="No", **shares):
    row = {"Policy Subsidiary": sub, "Subsidiary [Agency Customer]": agency, "Policy Effective Date": eff,
           "Excess Layer": layer, "UMR": umr, "Insured State": state, "Market": market, "Insurance Program": program,
           "Multi-National Policy": mn, "Total Bound Premium": tbp}
    row.update({q: 0 for q in QUOTA_SHARES})
    row.update({f"{k} Quota Share": v for k, v in shares.items()})
    return row


def _master(rows) -> pd.DataFrame:
    return S.prepare(pd.DataFrame(rows))


def _totals(rows, *keys):
    totals = S.master_totals(_master(rows), [s for s in S.SPLITS if s.key in keys])
    return [totals[k] for k in keys]


def test_master_lines_need_a_quota_share_and_the_subsidiary_falling_back_to_the_agencys():
    rows = [
        _row(sub=GERMANY, tbp=1000, program="Large Market", Allianz=0.5),  # 1bn+: premium × share
        _row(sub="0", agency=GERMANY, tbp=200, Allianz=1),  # Policy Subsidiary 0 → the agency's
        _row(sub=GERMANY, tbp=300, Allianz=0),  # no share: not Allianz's
        _row(sub=S.INTL.DNK_SUBSIDIARY, tbp=400, Allianz=1),  # Denmark, not Germany
        _row(sub=GERMANY, eff="2026-08-01", tbp=-50.005, Allianz=1),  # run-off
        _row(sub=GERMANY, tbp=10, mn="Yes", Allianz=1),  # multi-national, ahead of every other book
    ]
    assert _totals(rows, "Allianz - Germany 1bn+", "Allianz - Germany Sub1bn", "Allianz - Germany Runoff",
                   "Allianz - Germany IIP1bn+", "Allianz - Denmark Sub1bn") == [
        (1, 500.0), (1, 200.0), (1, -50.0), (1, 10.0), (1, 400.0)]


def test_allianz_us_books_follow_pipeui():
    rows = [
        _row(eff="2026-07-01", Allianz=1),  # before the new paper → run-off
        _row(eff="2026-08-01", market="ADMITTED", Allianz=1),
        _row(eff="2026-08-01", market="NON-ADMITTED", Allianz=1),
        _row(eff="2026-08-01", market="NON-ADMITTED", mn="Yes", Allianz=1),
        _row(eff="2026-07-01", mn="Yes", Allianz=1),  # multi-national on the old paper stays run-off
    ]
    assert _totals(rows, "Allianz - US (Run-Off)", "Allianz - US (Admitted)", "Allianz - US (Non-Admitted)",
                   "Allianz - US (MN)") == [(2, 200.0), (1, 100.0), (1, 100.0), (1, 100.0)]


def test_lloyds_by_umr_msig_by_state_hartford_by_layer_chaucer_by_date():
    rows = [
        _row(sub=S.CANADA, umr="B174010160SS24S", Lloyds=0.5),  # any subsidiary; SS24S is the 2025 year
        _row(umr="B174010161SS24", Lloyds=1),
        _row(state="NY", MSIG=1), _row(state="CA", MSIG=1), _row(state=None, MSIG=1),
        _row(sub=S.UK, layer=1, Hartford=1), _row(sub=S.UK, layer=0, Hartford=1), _row(sub=S.UK, layer=None, Hartford=1),
        _row(eff="2024-06-30", Chaucer=1), _row(eff="2024-07-01", Chaucer=1), _row(eff="2025-10-01", Chaucer=1),
    ]
    assert _totals(rows, "Lloyds - CAN (2025)", "Lloyds - UK (2024)", "MSIG-US - Transverse", "MSIG-US - Specialty",
                   "Hartford - UK - Excess", "Hartford - UK - Primary", "Chaucer (Pre July 2024)",
                   "Chaucer (Post July 2024)", "Chaucer (Post October 2025)") == [
        (1, 50.0), (1, 100.0), (1, 100.0), (2, 200.0), (1, 100.0), (2, 200.0), (1, 100.0), (1, 100.0), (1, 100.0)]


def test_allianz_uk_primary_excess_by_the_international_books():
    rows = [_row(sub=S.UK, eff="2026-08-31", Allianz=1), _row(sub=S.UK, eff="2026-09-01", layer=2, Allianz=1),
            _row(sub=S.UK, program="Large Market", Allianz=1), _row(sub=S.UK, eff="2026-08-01", layer=1, mn="Yes", Allianz=1)]
    assert _totals(rows, "Allianz - UK - Primary Runoff", "Allianz - UK - Primary Sub1bn",
                   "Allianz - UK - Excess Runoff", "Allianz - UK - Excess Sub1bn", "Allianz - UK - Primary 1bn+",
                   "Allianz - UK - Excess IIP1bn+") == [
        (1, 100.0), (0, 0.0), (0, 0.0), (1, 100.0), (1, 100.0), (1, 100.0)]
    assert len([s for s in S.SPLITS if s.group.startswith("Allianz - UK - ")]) == 8


def test_files_map_to_their_split():
    def keys(name):
        found, unsplit = S.splits_for(name)
        return [s.key for s in found] if not unsplit else ("unsplit", found[0].group, len(found))

    assert keys("Allianz_Germany_AccountCurrentResults - 11.2026 - Sub1bn.xlsx") == ["Allianz - Germany Sub1bn"]
    assert keys("Allianz_Germany_AccountCurrentResults - 11.2026 - 1bn+.xlsx") == ["Allianz - Germany 1bn+"]
    assert keys("Allianz_Germany_AccountCurrentResults - 11.2026 - IIP1bn+.xlsx") == ["Allianz - Germany IIP1bn+"]
    assert keys("NA/Allianz_France_AccountCurrentResults - 10.2026 - Runoff_NA.xlsx") == ["Allianz - France Runoff"]
    assert keys("Allianz_UKBranchofGmbH_AccountCurrentResults_10.2026_IIP1bn+.xlsx") == ["Allianz - UK Branch of Germany IIP1bn+"]
    assert keys("Allianz_UK_AccountCurrentResults - 10.2026 - Excess - sub1bn.xlsx") == ["Allianz - UK - Excess Sub1bn"]
    assert keys("Allianz_UK_AccountCurrentResults - 11.2026 - Primary - IIP1bn+.xlsx") == ["Allianz - UK - Primary IIP1bn+"]
    assert keys("NA/Allianz_UK_AccountCurrentResults - 11.2026 - Excess - 1bn+_NA.xlsx") == ["Allianz - UK - Excess 1bn+"]
    assert keys("AllianzAccount_Australia_CurrentResults - 12.2026 - All - 1bn+.xlsx") == ["Allianz - AUSTRALIA 1bn+"]
    assert keys("AllianzAccount_Australia_CurrentResults - 12.2026 - UK Format - Sub1bn.xlsx") == ["Allianz - AUSTRALIA UK Sub1bn"]
    # files already sent / built under the Sept-Nov names still map to the same split
    assert keys("AllianzAccount_Australia_CurrentResults - 11.2026 - All - LM.xlsx") == ["Allianz - AUSTRALIA 1bn+"]
    assert keys("N:A/AllianzAccount_Australia_CurrentResults - 11.2026 - UK Format - Non-LM_NA.xlsx") == ["Allianz - AUSTRALIA UK Sub1bn"]
    assert keys("AllianzAccountCurrentResults - Non-Admitted - 10.2026.csv") == ["Allianz - US (Non-Admitted)"]
    assert keys("LloydsCanadaAccountCurrent - 10.2026 (2024).xlsx") == ["Lloyds - CAN (2024)"]
    assert keys("HDICanadaAccountCurrent (Global SE) - 2026.10.xlsx") == ["HDI - CAN"]
    assert keys("Coalition - HDI Australia (Canada Format) - October 2026 BDX Report.xlsx") == ["HDI - AUS CAN format"]
    assert keys("Coalition - MSIG US - October 2026 BDX Report.xlsx") == ["MSIG-US - Specialty"]
    assert keys("AllianzDEAccountCurrentResults-November 2026.xlsx") == ("unsplit", "Allianz - Germany", 4)
    assert keys("AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv") == ("unsplit", "Allianz - AUSTRALIA", 4)
    assert keys("Zurich Account Current File - 10.2026.xlsx") == []
    assert MF.normalise("Allianz - UK Branch of Germany IIP 1bn+") == MF.normalise("Allianz - UK Branch of Germany IIP1bn+")
    assert MF.normalise("Allianz - Germany run-off") == MF.normalise("Allianz - Germany Runoff")


def test_premium_column_is_the_carriers_share():
    assert MF.premium_column(pd.DataFrame(columns=["Total Bound Premium", "Hartford Bound Premium"])) == "Hartford Bound Premium"
    assert MF.premium_column(pd.DataFrame(columns=["Total Bound Premium", "Bound Premium"])) == "Bound Premium"
    assert MF.premium_column(pd.DataFrame(columns=["Total Bound Premium", "Gross Premium - Ascot"])) == "Gross Premium - Ascot"
    assert MF.premium_column(pd.DataFrame(columns=["Annual Gross Written Premium", "Gross Premium Amount"])) == \
        "Annual Gross Written Premium"


GERMANY_FILE = "Allianz_Germany_AccountCurrentResults - 11.2026 - {}.xlsx"


def test_deliverables_say_what_to_do():
    master = _master([_row(sub=GERMANY, tbp=100, Allianz=1), _row(sub=GERMANY, eff="2026-08-01", tbp=7, Allianz=1),
                      _row(sub=S.INTL.DNK_SUBSIDIARY, Allianz=1)])
    files = [
        MF.SentFile(GERMANY_FILE.format("Sub1bn"), 1, 100.0),
        MF.SentFile(GERMANY_FILE.format("Runoff"), 1, 7.0),
        MF.SentFile(GERMANY_FILE.format("1bn+"), 0, 0.0),  # no transactions, still in the folder
        MF.SentFile("NA/" + GERMANY_FILE.format("IIP1bn+").replace(".xlsx", "_NA.xlsx"), 0, 0.0),
        MF.SentFile("Zurich Account Current File - 11.2026.xlsx", 3, None),
    ]
    tie = MF.tie_out(files, master, 5, 0.03)
    status = {d.split.key: d.status for d in tie.deliverables}
    assert status["Allianz - Germany Sub1bn"] == MF.SEND
    assert status["Allianz - Germany 1bn+"] == MF.NA_MOVE
    assert status["Allianz - Germany IIP1bn+"] == MF.NA_DONE
    assert status["Allianz - Denmark Sub1bn"] == MF.MISSING
    assert status["Allianz - Denmark Runoff"] == MF.NA_NO_FILE
    assert "Allianz - France Sub1bn" not in status  # Day 10's
    assert tie.deliverables[0].status == MF.NA_MOVE  # the files to move come first
    assert [d.split.key for d in tie.to_move] == ["Allianz - Germany 1bn+"]
    assert [f.name for f in tie.other_files] == ["Zurich Account Current File - 11.2026.xlsx"]


def test_a_file_with_lines_the_master_has_none_of():
    tie = MF.tie_out([MF.SentFile(GERMANY_FILE.format("1bn+"), 2, 5.0)], _master([_row()]), 5, 0.03)
    assert {d.split.key: d.status for d in tie.deliverables}["Allianz - Germany 1bn+"] == MF.FILE_NOT_MASTER


def test_one_tie_table_in_the_tie_out_order():
    master = _master([_row(sub=GERMANY, tbp=100, Allianz=1), _row(sub=GERMANY, tbp=50, Allianz=1),
                      _row(sub=GERMANY, tbp=9, program="Large Market", Allianz=1)])
    files = [MF.SentFile(GERMANY_FILE.format("Sub1bn"), 2, 150.0),
             MF.SentFile(GERMANY_FILE.format("1bn+"), 1, 9.04, note="1 row without an Internal ID left out")]
    labels = ["Vantage", "Allianz - Germany 1b+", "Allianz - Germany sub1b", "Allianz - Germany run-off"]
    tie = MF.tie_out(files, master, 5, 0.03, labels=labels)
    rows = {r.label: r for r in tie.tie_rows}
    order = [r.label for r in tie.tie_rows if r.label.startswith("Allianz - Germany")]
    assert order[:3] == ["Allianz - Germany 1b+", "Allianz - Germany sub1b", "Allianz - Germany run-off"]
    assert order[-1] == "Allianz - Germany IIP 1bn+" and not rows[order[-1]].on_tie_out  # no Tie-Out row: last
    assert rows["Allianz - Germany sub1b"].status == MF.TIES
    one = rows["Allianz - Germany 1b+"]
    assert one.status == MF.OFF and one.variance == -0.04  # Master − AC, as the tab
    assert "without an Internal ID" in one.files[0]
    assert rows["Allianz - Germany run-off"].status == MF.TIES  # 0 = 0, no file needed
    assert rows["Allianz - Denmark sub1b"].status == MF.TIES and rows["Allianz - Denmark sub1b"].master_count == 0


def test_an_unsplit_file_covers_its_carrier():
    master = _master([_row(sub=S.AUS, tbp=10, Allianz=1), _row(sub=S.AUS, eff="2026-01-01", tbp=5, Allianz=1)])
    files = [MF.SentFile("AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv", 2, 15.0)]
    tie = MF.tie_out(files, master, 5, 0.03)
    aus = [d for d in tie.deliverables if d.split.group == "Allianz - AUSTRALIA"]
    assert {d.status for d in aus} == {MF.IN_UNSPLIT}
    [row] = [r for r in tie.tie_rows if r.label == "Allianz - AUSTRALIA"]
    assert (row.ac_count, row.master_count, row.status) == (2, 2, MF.TIES)
    germany = MF.tie_out([MF.SentFile("AllianzDEAccountCurrentResults-October 2026.xlsx", 0, 0.0)], master, 5, 0.03)
    assert "Allianz - Germany (all books: unsplit file)" in [r.label for r in germany.tie_rows]


def _masterfile(path: Path, rows, labels=()) -> Path:
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame(rows).to_excel(writer, sheet_name="Master", index=False)
        tie = pd.DataFrame({"Carrier": list(labels) + [None, "TBP Reconciliation"], "Variance": None,
                            "AC - Bound Premium": None, "AC - Count": None, "Master - Bound Premium": 999,
                            "Master - Count": 999})
        tie.to_excel(writer, sheet_name="Tie-Out ", index=False)  # the real sheet name has a trailing space
    return path


def test_report_computes_the_master_side_and_leaves_out_a_totals_row(tmp_path):
    day = tmp_path / "2026-10" / "Day 10"
    day.mkdir(parents=True)
    pd.DataFrame({"Internal ID": [1, 2, None], "Total Bound Premium": [10, 20, 30],
                  "Hartford Bound Premium": [5.0, 6.0, 11.0]}) \
        .to_excel(day / "HartFordUKAccountCurrentResults-October 2026 (Primary).xlsx", index=False)
    pd.DataFrame({"a": [1]}).to_csv(day / "Allianz Germany Control - 2026-10.csv", index=False)  # not a BDX
    _masterfile(tmp_path / "2026-10" / "Masterfile-Cyber-10.2026-2026-11-01.xlsx",
                [_row(sub=S.UK, tbp=10, Hartford=0.5), _row(sub=S.UK, tbp=12, Hartford=0.5)],
                ["Hartford - UK - Primary", "Hartford - UK - Excess"])
    report = R.run(tmp_path, "2026-10", 10)
    assert [f.name for f in report.files] == ["HartFordUKAccountCurrentResults-October 2026 (Primary).xlsx"]
    row = report.master.tie_rows[0]
    assert (row.label, row.ac_count, row.ac_premium, row.master_count, row.master_premium, row.status) == \
        ("Hartford - UK - Primary", 2, 11.0, 2, 11.0, MF.TIES)  # computed, not the tab's 999
    assert report.master.tie_rows[1].label == "Hartford - UK - Excess"
    html = R.render_html(report)
    assert "Tie-Out tab entry" in html and "Master - Bound Premium" in html
    assert html.count('<table class="tieout">') == 1  # one copy-ready table, in the tab's order
    cards = R.build_cards(report)
    assert [c.name for c in cards][:1] == ["Hartford - UK"]  # Primary and Excess are one report
    assert all(a.colour != b.colour for a, b in zip(cards, cards[1:]))  # neighbours always differ


def test_no_masterfile_is_a_note_not_an_error(tmp_path):
    _write_day(tmp_path)
    report = R.run(tmp_path, "2026-10", 10)
    assert report.master.path is None and "No Masterfile" in report.master.note
    assert "No Masterfile" in R.render_html(report)


def test_cli_ties_to_a_given_masterfile(tmp_path):
    from finance_tools.cli import app

    _write_day(tmp_path)
    master = _masterfile(tmp_path / "elsewhere.xlsx", [_row(sub=S.AUS, MSIG=1)], ["MSIG_AUS"])
    result = CliRunner().invoke(app, ["bdx-checks", "--month", "2026-10", "--day", "10", "--folder", str(tmp_path),
                                      "--master", str(master), "--out", str(tmp_path / "r.html"), "--no-open"])
    assert result.exit_code == 0, result.output
    assert "elsewhere.xlsx" in result.output and "1. Deliverables" in result.output and "MSIG_AUS" in result.output


def test_count_off_only_by_zero_master_lines_ties_and_says_so():
    rows = [_row(eff="2026-07-01", tbp=t, Allianz=1) for t in (100.0, 0.0, 0.0)]
    master = _master([{**r, "Internal ID": i} for i, r in enumerate(rows, start=1)])
    runoff = "AllianzAccountCurrentResults - Runoff - 11.2026.csv"
    tie = MF.tie_out([MF.SentFile(runoff, 1, 100.0, ids=frozenset({"1"}))], master, 5, 0.03)
    row = next(r for r in tie.tie_rows if r.label == "Allianz - US (Run-Off)")
    assert row.status == MF.TIES_ZERO and row.count_variance == 2
    assert row.note == "2 Master lines not in the files (2 of them $0)"
    # a missing line with a premium, or a file line the Master doesn't have, stays off
    tie = MF.tie_out([MF.SentFile(runoff, 2, 100.0, ids=frozenset({"2", "9"}))], master, 5, 0.03)
    row = next(r for r in tie.tie_rows if r.label == "Allianz - US (Run-Off)")
    assert row.status == MF.OFF and "1 file line not on the Master, e.g. 9" in row.note


def test_recheck_reads_only_the_files_that_changed(tmp_path):
    import os
    import time

    _write_day(tmp_path)
    cache = R.Cache()
    first = R.run(tmp_path, "2026-10", 10, cache=cache)
    assert cache.reads == len(first.files)
    R.run(tmp_path, "2026-10", 10, cache=cache)
    assert cache.reads == len(first.files)  # nothing changed: nothing read again
    before = R.folder_signature(tmp_path, "2026-10", 10)
    changed = first.files[0].path
    later = time.time() + 5
    os.utime(changed, (later, later))
    assert R.folder_signature(tmp_path, "2026-10", 10) != before
    R.run(tmp_path, "2026-10", 10, cache=cache)
    assert cache.reads == len(first.files) + 1


def test_live_report_bumps_its_version_when_a_file_is_saved(tmp_path):
    import os
    import time

    from finance_tools.bdx_checks.serve import LiveReport

    _write_day(tmp_path)
    live = LiveReport(tmp_path, "2026-10", 10, 0.03)
    assert live.version == 1 and not live.recheck()
    path = live.report.files[0].path
    later = time.time() + 5
    os.utime(path, (later, later))
    assert live.recheck() and live.version == 2 and live.changed == [path.name]
    assert 'id="recheck"' in live.html()


def test_a_finder_n_a_folder_counts_as_moved():
    from finance_tools.bdx_checks.master import SentFile

    assert SentFile("N:A/Allianz_UK_AccountCurrentResults - 11.2026 - Primary - 1bn+.xlsx", 0, None).in_na
