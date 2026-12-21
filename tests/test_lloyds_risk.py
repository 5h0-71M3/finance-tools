from datetime import datetime

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from finance_tools.lloyds_risk.build import (
    CANADA, UK, build_region, check_filename, read_frame, write_deliverable,
)
from finance_tools.lloyds_risk.server import find_old_files

UK_UMR = "Lloyd's UMR Code"

_LOOKER_SPELLING = {  # how the Canada look names the deliverable's fields
    "Coalition Policy Number": "Quote Coalition Policy Number", "Effective Date": "Quote Effective Date Date",
    "Total Bound Premium": "Bound Premium Incl Endorsements", "Lloyds Umr Code": "Lloyd's UMR Code",
}
_UK_AS_CANADA = {"Lloyd's UMR Code": "Lloyds Umr Code", "Lloyd's Risk Share": "Lloyds Risk Share",
                 "Company Full Address": "Quote Company Address Complete", "Lifecycle State": "Quote Status"}


def _new(spec, rows: list[tuple[str, str]], headers: list[str] | None = None) -> pd.DataFrame:
    """a Looker download with (policy, looker UMR) rows; every other cell is blank"""
    headers = headers or spec.output_headers[int(spec.duplicate_key):]
    df = pd.DataFrame(np.nan, index=range(len(rows)), columns=headers, dtype=object)
    umr_col = next(c for c in headers if "umr" in c.lower())
    df[headers[0]] = [p for p, _ in rows]
    df[umr_col] = [u for _, u in rows]
    df[headers[1]] = datetime(2026, 9, 30)
    return df


def _old(rows: list[tuple[str, str]]) -> pd.DataFrame:
    return pd.DataFrame({"Coalition Policy Number": [p for p, _ in rows], "Lloyds Umr Code": [u for _, u in rows]})


def test_umr_priority_is_old_24_then_old_25_then_looker():
    new = _new(UK, [("P1", UK.umr_25), ("P2", UK.umr_24), ("P3", UK.umr_24), ("P4", UK.umr_24)])
    old_24 = _old([("P1", UK.umr_24)])
    old_25 = _old([("P1", UK.umr_25), ("P2", UK.umr_25)])

    r = build_region(new, old_24, old_25, UK)

    assert list(r.file_24["Coalition Policy Number"]) == ["P1", "P3", "P4"]
    assert list(r.file_25["Coalition Policy Number"]) == ["P2"]
    assert set(r.file_24[UK_UMR]) == {UK.umr_24} and set(r.file_25[UK_UMR]) == {UK.umr_25}
    assert (r.from_old_24, r.from_old_25, r.from_looker) == (1, 1, 2)
    assert r.umr_changed_by_carry_forward == 2


def test_blanks_become_zero_and_order_is_kept():
    new = _new(UK, [("P2", UK.umr_24), ("P1", UK.umr_24)])
    r = build_region(new, _old([]), _old([]), UK)

    assert list(r.file_24["Coalition Policy Number"]) == ["P2", "P1"]
    assert (r.file_24["Pollution Sublimit"] == 0).all()
    assert r.file_24["Effective Date"].iloc[0] == pd.Timestamp(2026, 9, 30)


def test_unexpected_umr_goes_to_25_file_and_is_reported():
    new = _new(UK, [("P1", UK.umr_25), ("P2", UK.umr_25)])
    old_25 = _old([("P1", "B174010161SS24S")])

    r = build_region(new, _old([]), old_25, UK)

    assert r.file_24.empty
    assert list(r.file_25[UK_UMR]) == ["B174010161SS24S", UK.umr_25]
    assert r.unexpected_umrs == {"B174010161SS24S": 1}


def test_canada_renames_headers_and_duplicates_policy_number():
    looker_headers = [_LOOKER_SPELLING.get(h, h) for h in CANADA.field_headers]
    new = _new(CANADA, [("C1", CANADA.umr_25)], headers=looker_headers)
    old_24 = pd.DataFrame({"Coalition Policy Number": ["C1"], "Coalition Policy Number.1": ["C1"],
                           "Lloyds Umr Code": [CANADA.umr_24]})

    r = build_region(new, old_24, _old([]), CANADA)

    assert list(r.file_24.columns) == CANADA.output_headers
    assert list(r.file_24.iloc[0, :2]) == ["C1", "C1"]
    assert r.file_24["Lloyds Umr Code"].iloc[0] == CANADA.umr_24


def test_reordered_looker_columns_are_matched_by_name():
    # Sept 2026: the UK look came back with Canada-style names and State moved to the end
    reordered = [h for h in UK.field_headers if h != "Quote Company State"] + ["Quote Company State"]
    new = _new(UK, [("P1", UK.umr_24)], headers=[_UK_AS_CANADA.get(h, h) for h in reordered])
    new["Quote Company State"] = "ENG"
    new["Lloyds Risk Share"] = 0.2

    r = build_region(new, _old([]), _old([]), UK)

    assert list(r.file_24.columns) == UK.output_headers
    assert r.file_24["Quote Company State"].iloc[0] == "ENG"
    assert r.file_24["Lloyd's Risk Share"].iloc[0] == 0.2
    assert r.file_24[UK_UMR].iloc[0] == UK.umr_24


_NOV_2026_LOCAL = {  # Nov 2026: money columns gained ` (Local)`, PCI/BIPD went upper case
    "Binder Agg Limit": "Binder Agg Limit (Local)", "Pci Sublimit": "PCI Sublimit (Local)",
    "Bipd Third Party Sublimit": "BIPD Third Party Sublimit (Local)", "Network Sublimit": "Network Sublimit (Local)",
}

# header row of the Nov 2026 Canada All download (B174010160SS24 Risk BDX 2026-11-05T1615.csv)
_NOV_2026_CANADA_HEADERS = (
    "Quote Coalition Policy Number,Quote Effective Date Date,Policy Coverage End Date Date,"
    "Was Policy Cancelled (Yes / No),Is Renewal (Quote) (Yes / No),Bound Premium Incl Endorsements (Local),"
    "Default Retention (Local),Binder Agg Limit (Local),Company Ratable Revenue (Local),"
    "Quote Company Name (Quote),GICS Code,Industry Display Name,Number of Employees,Insurance Market (Quote),"
    "Quote Insurance Program,Network Sublimit (Local),Regulatory Defense Sublimit (Local),"
    "Media Liability Sublimit (Local),PCI Sublimit (Local),Crisis Management Sublimit (Local),"
    "Extortion Sublimit (Local),Business Interruption Sublimit (Local),Asset Restoration Sublimit (Local),"
    "Funds Transfer Sublimit (Local),Reputation Sublimit (Local),BIPD Third Party Sublimit (Local),"
    "BIPD First Party Sublimit (Local),Pollution Sublimit (Local),Computer Replacement Sublimit (Local),"
    "Service Fraud Sublimit (Local),Company Full Address,Quote Company City,Quote Company ZIP,Lifecycle State,"
    "Quote Currency Code,Lloyd's UMR Code,Lloyd's Risk Share,Quote Company State"
).split(",")


def test_local_suffix_and_case_are_ignored_when_matching_headers():
    new = _new(UK, [("P1", UK.umr_24)], headers=[_NOV_2026_LOCAL.get(h, h) for h in UK.field_headers])
    new["PCI Sublimit (Local)"] = 250000

    r = build_region(new, _old([]), _old([]), UK)

    assert list(r.file_24.columns) == UK.output_headers
    assert r.file_24["Pci Sublimit"].iloc[0] == 250000


def test_nov_2026_canada_download_maps_to_the_deliverable():
    new = _new(CANADA, [("C1", CANADA.umr_24)], headers=_NOV_2026_CANADA_HEADERS)
    new["Bound Premium Incl Endorsements (Local)"] = 1234.5

    r = build_region(new, _old([]), _old([]), CANADA)

    assert list(r.file_24.columns) == CANADA.output_headers
    assert r.file_24["Total Bound Premium"].iloc[0] == 1234.5


def test_local_and_plain_versions_of_a_column_are_not_guessed_between():
    headers = list(UK.field_headers) + ["Binder Agg Limit (Local)"]
    with pytest.raises(ValueError, match="Missing: \\['Binder Agg Limit'\\]"):
        build_region(_new(UK, [("P1", UK.umr_24)], headers=headers), _old([]), _old([]), UK)


def test_filename_must_match_the_slot():
    check_filename("B174010161SS24 Risk BDX 2026-11-05T1616.csv", UK)
    check_filename("B174010160SS25 Risk BDX 2026-11-05T1614.csv", CANADA)
    check_filename("B174010161SS24 Risk BDX 2026-10-06T1717.xlsx", UK, UK.umr_24)

    with pytest.raises(ValueError, match="is a UK file but was put in the Canada Looker download slot"):
        check_filename("B174010161SS24 Risk BDX 2026-11-05T1616.csv", CANADA)
    with pytest.raises(ValueError, match="is a Canada file but was put in the last month's B174010161SS25 slot"):
        check_filename("B174010160SS25 Risk BDX 2026-10-06T1717.xlsx", UK, UK.umr_25)
    with pytest.raises(ValueError, match="doesn't match the last month's B174010161SS24 slot"):
        check_filename("B174010161SS24S Risk BDX 2026-10-06T1717.xlsx", UK, UK.umr_24)
    with pytest.raises(ValueError, match="doesn't match the UK Looker download slot"):
        check_filename("Risk BDX export.xlsx", UK)


def test_wrong_file_is_rejected():
    with pytest.raises(ValueError, match="Unrecognised: \\['a', 'b', 'c'\\]"):
        build_region(pd.DataFrame(columns=["a", "b", "c"]), _old([]), _old([]), UK)


def test_swapped_region_is_rejected():
    canada_download = _new(UK, [("C1", CANADA.umr_24), ("C2", CANADA.umr_25)])  # same shape, Canada UMRs
    with pytest.raises(ValueError, match="doesn't look like a UK file"):
        build_region(canada_download, _old([]), _old([]), UK)

    uk_download = _new(UK, [("P1", UK.umr_24)])
    with pytest.raises(ValueError, match=f"Last month's {UK.umr_25} doesn't look like a UK file"):
        build_region(uk_download, _old([]), _old([("C1", CANADA.umr_25)]), UK)


def test_written_file_has_sheet_and_date_format(tmp_path):
    r = build_region(_new(UK, [("P1", UK.umr_24)]), _old([]), _old([]), UK)
    path = write_deliverable(r.file_24, tmp_path / "out.xlsx", UK.sheet_24)

    ws = load_workbook(path)[UK.sheet_24]
    assert ws["A2"].value == "P1"
    assert ws["B2"].number_format == "mm-dd-yy"


def _csv_style(spec, **values) -> pd.DataFrame:
    """one row the way a CSV Looker download reads: everything text, money with thousands separators"""
    new = _new(spec, [("P1", spec.umr_24)])
    new["Effective Date"] = "2026-10-31"
    for col, value in values.items():
        new[col] = value
    return new


def test_csv_premiums_and_limits_are_written_as_numbers(tmp_path):
    new = _csv_style(UK, **{"Total Bound Premium": "1,557", "Retention": "1,000", "Binder Agg Limit": "250,000",
                            "Pci Sublimit": "62,500", "Network Sublimit": np.nan, "Lloyd's Risk Share": "20.00%"})
    r = build_region(new, _old([]), _old([]), UK)
    path = write_deliverable(r.file_24, tmp_path / "out.xlsx", UK.sheet_24)

    ws = load_workbook(path)[UK.sheet_24]
    cell = {h.value: c for h, c in zip(ws[1], ws[2])}
    assert [cell[c].value for c in ("Total Bound Premium", "Retention", "Binder Agg Limit", "Pci Sublimit")] == [
        1557, 1000, 250000, 62500]
    assert all(cell[c].data_type == "n" for c in ("Total Bound Premium", "Binder Agg Limit", "Pci Sublimit"))
    assert cell["Network Sublimit"].value == 0  # genuinely blank -> 0, as before
    assert isinstance(r.file_24["Pci Sublimit"].iloc[0], (int, np.integer))  # 62500, not 62500.0
    assert cell["Lloyd's Risk Share"].value == "20.00%"  # out of scope, left as Looker sends it
    assert cell["Effective Date"].is_date and cell["Effective Date"].number_format == "mm-dd-yy"


def test_csv_money_works_for_canada_agg_limit():
    r = build_region(_csv_style(CANADA, **{"Bound Agg Limit": "1,000,000"}), _old([]), _old([]), CANADA)
    assert r.file_24["Bound Agg Limit"].iloc[0] == 1_000_000


@pytest.mark.parametrize("column, value", [("Extortion Sublimit", "n/a"), ("Effective Date", "31/10/2026")])
def test_unparseable_values_stop_the_build_instead_of_becoming_zero(column, value):
    with pytest.raises(ValueError, match=f"{column}: 1 value\\(s\\) aren't valid.*on policy P1"):
        build_region(_csv_style(UK, **{column: value}), _old([]), _old([]), UK)


def test_find_old_files_does_not_confuse_ss24_with_ss24s(tmp_path):
    (tmp_path / "B174010161SS24S Risk BDX 2026-09-04T1148.xlsx").touch()
    (tmp_path / "B174010161SS24 Risk BDX 2026-09-04T1148.xlsx").touch()

    found = find_old_files(tmp_path)

    assert found["B174010161SS24"].name.startswith("B174010161SS24 ")
    assert found["B174010160SS25"] is None


def test_find_old_files_searches_subfolders(tmp_path):
    # the sent set lands in a differently named Day 5 subfolder each month
    sent = tmp_path / "Lloyds Risk BDX - 2026-09"
    sent.mkdir()
    (sent / "B174010160SS25 Risk BDX 2026-10-06T1717.xlsx").touch()
    (sent / "~$B174010161SS24 Risk BDX 2026-10-06T1717.xlsx").touch()
    (sent / "B174010161SS24S Risk BDX 2026-10-06T1717.xlsx").touch()

    found = find_old_files(tmp_path)

    assert found["B174010160SS25"] == sent / "B174010160SS25 Risk BDX 2026-10-06T1717.xlsx"
    assert found["B174010161SS24"] is None


def test_read_frame_drops_looker_row_numbers(tmp_path):
    path = tmp_path / "looker.csv"
    pd.DataFrame({"Unnamed: 0": [1, 2], "Coalition Policy Number": ["P1", "P2"]}).to_csv(path, index=False)

    assert list(read_frame(path).columns) == ["Coalition Policy Number"]
