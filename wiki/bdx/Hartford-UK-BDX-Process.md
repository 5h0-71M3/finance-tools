# Hartford UK BDX Process

# Overview

This page covers the monthly **Hartford UK** BDX (cyber), written through the UK subsidiary
**Coalition Risk Solutions Ltd.** It's a **Day 10** deliverable. The otc Day 10 route writes **one**
Excel file to Downloads:

```
HartFordUKAccountCurrentResults-<Month> <YYYY>.xlsx
```

Note the capital **F** in `HartFord`. The export you start from is spelled `Hartford`.

The month (spelled out) and year come from **today minus 15 days**. A build on 2026-11-06 lands on
2026-10-22, so the file is `HartFordUKAccountCurrentResults-October 2026.xlsx`. (The script works
this date out when the otc server starts, not when you call the route, so restart it if it has been
running since last month.)

The analyst then makes the **two files that go to Hartford** by hand from that one (steps 7-11):

```
HartFordUKAccountCurrentResults-<Month> <YYYY> (Primary).xlsx     <- Excess Layer 0
HartFordUKAccountCurrentResults-<Month> <YYYY> (Excess).xlsx      <- Excess Layer 1 and up
```

There's also a separate file, the **Hartford ITD Report**, built in finance-tools. It doesn't feed
the BDX. See [The Hartford ITD Report](#the-hartford-itd-report).

**What changed recently.** In the last three months no committed change touched the Hartford code.
One change is still uncommitted in the working tree: the Master gate now reads `Policy Subsidiary`,
and falls back to `Subsidiary [Agency Customer]` (step 5). It made no difference in October 2026.

This is a light file. Apart from the Master gate, every column goes out **exactly as NetSuite
exported it**, except the soft-delete descriptions (step 3) and the limit columns (step 4). There are
no lookups, no renames, no date or percentage reformatting, no quota-share multiplication and no
derived premium columns.

The steps below were checked against the October 2026 file
(`HartFordUKAccountCurrentResults-October 2026.xlsx`, built from
`HartfordUKAccountCurrentResults593.csv`). Following them reproduces it exactly: the same 79 columns
in the same order, the same 1,249 rows, and no differing cells. Steps 7-10 reproduce the sent
`(Primary)` and `(Excess)` files the same way.

# Reports

## Netsuite

- **[Hartford UK Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=9108&whence=)**
  (saved search 9108, exports as `HartfordUKAccountCurrentResults<n>.csv`, for example
  `HartfordUKAccountCurrentResults593.csv`). This is the whole file. It has **79 columns** and is
  inception-to-date: the October 2026 export had 19,395 rows, and the Master gate keeps the month's
  rows (step 5). Its `Market` column is `UNITED KINGDOM` on almost every row. The 15 `EXCESS` rows in
  October 2026 weren't on the Master, so none of them went out.

  The script reads the **most recently modified** file in `~/Downloads` whose name starts with
  `HartfordUKAccountCurrentResults`, saved in the last 30 days. Make sure the newest one is the
  export you want before running.

  NetSuite saved searches are usually set to filter `Modified Date` to the previous day. Edit the
  search, remove that filter, Preview, then Run before exporting.

  > Note: `HartfordUKAccountCurrentResults` is the **export**. `HartFordUKAccountCurrentResults-<Month> <YYYY>`
  > is the **delivered** file. Don't mix them up when you open files from Downloads.

No other report is joined onto this file. The script doesn't load the STM Limits Report, the
Industries or Endorsement Looker reports, or the Hartford ITD Report for Hartford UK. Earlier
versions of this page described Limits Report and Looker (Industries / Endorsement) lookups on
`Transaction ID`, and `Employee Count`, `Attachment Point` and `Package Keys` columns. None of them
happen, so skip them.

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `2026-10/Masterfile-Cyber-10.2026-2026-11-01.xlsx`). You pass the file name to the Day 10
  route. If it isn't in the month's folder (or `<YYYY>/<YYYY-MM>`), the script tries the previous
  month's folder.

  It's a **row filter only** (step 5). On the `Master` sheet, keep the rows where **both**:

  - `Hartford Quota Share` is greater than 0 (on the Master it's a decimal, such as `0.3`), **and**
  - the subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition Risk Solutions Ltd.`

  For the subsidiary, use `Policy Subsidiary`. Where that's blank or `0` (after trimming spaces),
  use `Subsidiary [Agency Customer]` from the **same row**. On an older Master with no
  `Policy Subsidiary` column, use `Subsidiary [Agency Customer]` for every row. (This used to be
  `Subsidiary [Agency Customer]` alone.) The Master's last row is a totals row with no
  `Internal ID`. Ignore it.

  Take the `Internal ID` values from those Master rows. For the lookup (Vlookup, Xlookup,
  Index-Match, etc.), the key column is **`Internal ID`** on both sides: keep only the BDX rows whose
  `Internal ID` is on that list. Nothing comes across from the Master. In October 2026, 1,249 Master
  rows passed, and every one of them was in the export.

# Formatting

Work through these in order.

1. **Open the export as text.** The delivered file keeps NetSuite's text exactly: dates read like
   `10-30-25`, `Date Created` like `9/4/2025 4:15 pm`, percentages like `30.0%`, postcodes like
   `EC4N 6AF`. If you double-click the CSV, Excel turns the dates into real dates and the
   percentages into numbers, and your file won't tie out. Import it instead
   (**Data → From Text/CSV**) and set every column except the limit and premium columns to **Text**.

   Keep the columns in the export order, and don't sort the rows.

2. **Delete nothing.** There are no columns to remove. All 79 export columns go out.

3. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else stays as it is (`Issuance`, `Endorsement`, `Cancellation - Flat`,
   `Cancellation - Pro-Rated`, `Reinstatement`). There's no binder-edit pass, and `Transaction Type`
   is left as NetSuite sent it. In October 2026, 34 soft deletes made it through the Master gate.
   All were negative, so all became `Cancellation - Flat`.

4. **Clean the 27 limit columns.** These are the columns, all from the export:

   ```
   Aggregate Total Limit, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Crisis Management and Public Relationship,
   Cyber Extortion, Business Interruption And Extra Expense, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Systems Integrity Restoration, Computer Replacement, Technology E&O,
   Service Fraud, Reputational Harm Loss, Proof of Loss Preparation Expenses,
   Invoice Manipulation Sublimit, Funds Transfer Liability Sublimit,
   Criminal Reward Sublimit, Court Attendance Sublimit, MPL Sublimit
   ```

   On each one:

   1. Empty / blank cells become `0`. This is most of what the step does. In October 2026, for
      example, `MPL Sublimit` was blank on all 1,249 rows, `Breach Response` on 1,215 and
      `Network and Information Security` on 51.
   2. Strip out `$` signs and thousands commas. Text values of `none`, `no` or `-` become `0`.
   3. Take the **absolute value** and drop any decimals (cut them off, don't round), so `10000.0`
      becomes `10000`.
   4. **Sign alignment.** Give the cell the same sign as that row's `Total Bound Premium`: negative
      when the premium is negative, positive otherwise (a premium of exactly 0 counts as
      positive). The premium decides the sign, not the sign the limit came in with. In October
      2026 the export already had every filled limit on the right sign, so only the blanks changed.

   **Do not multiply by `Hartford Quota Share %`.** The limits go out as exported.

   **Leave these limit-like columns alone, blanks included:** `Hartford Limit of Liability`,
   `Phising Sublimit` (NetSuite's spelling), `Breach Response Cost`, `Any One Claim` and
   `Excess Layer`. The script's list spells two of them differently (`Phishing Sublimit`,
   `Breach Response Costs`) and doesn't list the others, so it skips them. (On the sent Primary
   file the analyst zero-fills two of them by hand, in step 9.)

5. **Apply the Master File filter.** Keep only the rows whose `Internal ID` passes the Master gate
   in the Reports section. It's a pure row filter, so it doesn't matter when you do it. The script
   does it last. The rows stay in export order.

6. **Save as Excel** (`.xlsx`) under the file name in the Overview.

   The script's file has one extra column at the very front, with no header. It holds each row's
   position in the export, counting from 0 (Excel row number minus 2), so the first October 2026
   row shows `13770`. It isn't data, and it's deleted from the sent files (step 7), so you don't need
   to build it by hand. Apart from that column, the script's file is the internal copy filed in
   `Day 10/Base`.

## Optional sanity checks

The script doesn't validate this file, but these held on every row of the October 2026 file and
are quick to check by hand. Read the `%` text as a decimal, so `30.0%` is `0.30`:

- `Hartford Bound Premium` = `Total Bound Premium` × `Hartford Quota Share %`
- `Hartford Commission to Coalition` = `Hartford Bound Premium` × `Coalition Commission %`
- `Hartford Net Premium` = `Hartford Bound Premium` × (1 − `Coalition Commission %`)
- `IPT` = `Hartford Bound Premium` × 12%

Allow $0.02 on each. These columns come from NetSuite; you don't build them. There's no automatic
commission-rate check for Hartford, so if a rate looks off, confirm `Coalition Commission %` against
the [OTC Commission Rate sheet](https://docs.google.com/spreadsheets/d/1yHG90_XFwbneIrGhwgpDMNjelcn2BK90j36lu5BEijo/edit?gid=1587427731#gid=1587427731).
October 2026 had `33.5%` on every row, and `Hartford Quota Share %` of `30.0%` (1,248 rows) and
`20.0%` (1 row).

## The files sent to Hartford (by hand)

The script stops at the one file. These steps are what the analyst did to make the October 2026
sent files. With them, the sent files match the script's output cell for cell.

7. **Delete the row-number column** (the unnamed first column from step 6). That leaves the
   export's 79 columns, starting with `Internal ID`.

8. **Split on `Excess Layer`.** Rows where `Excess Layer` is `0` go to the Primary file, on a sheet
   named `Primary`. Rows where it's `1` or more go to the Excess file, on a sheet named `Excess`.
   Keep the row order. October 2026 had 1,231 Primary and 18 Excess rows.

9. **Primary only: zero-fill two columns.** Fill the blank cells in `Phising Sublimit` and
   `Breach Response Cost` with `0` (135 and 51 cells in October 2026). Leave them blank on the Excess
   file (its 18 and 3 blank cells stayed blank in October 2026).

10. **Primary only: add a total.** In the row under the last data row, put a sum of
    `Hartford Bound Premium` (column `T`), for example `=SUM(T2:T1232)`. October 2026: 559,648.95.
    The Excess file has no total row (its `Hartford Bound Premium` came to 73,650.56). Primary plus
    Excess equals the control figure (633,299.51).

11. **Save** both as `.xlsx`, named as in the Overview, in that month's `Day 10` folder. The
    internal copy (step 6, without the row-number column) and the ITD report go in `Day 10/Base`.
    Then copy the two sent files into `~/Desktop/Hartford/<YYYY>/`, because next month's ITD report
    is built from that folder.

These by-hand steps haven't been the same every month. Check last month's sent files before you
start:

- **September 2026** renamed `Phising Sublimit` to `Phishing Sublimit` on both files, zero-filled
  only 29 Primary rows in `Phishing Sublimit` and `Breach Response Cost`, had no total row, and
  added an `ITD` sheet to each file (step 12). October went back to `Phising Sublimit`.
- **April, May, June and September 2026** each added an `ITD` sheet. July, August and October
  2026 didn't.
- **Before April 2026** the file went out unsplit, on one sheet.

12. **If you add an `ITD` sheet** (as in September 2026): take the Hartford ITD Report, delete its
    unnamed first column and its trailing `Unnamed: 0` column, and split it on `Excess Layer` the
    same way as step 8. Put the `0` rows on an `ITD` sheet in the Primary file and the rest on an
    `ITD` sheet in the Excess file. Each sheet starts with the `From` column.

# Renames and Deletions

## Renames

**None.** Every column goes out under its export name, including `SIR / Attachment Point` and
`Phising Sublimit`. Earlier versions of this page renamed `SIR / Attachment Point` to `SIR` and
renamed the `Run-Off` columns. The script does neither, and this export has no `Run-Off` columns.

## Deletions

- Everything the Master gate filters out (step 5).
- Sent files only: the row-number column (step 7).

That's all. Earlier versions of this page also deleted `Quote Coalition Policy Number`,
`Internal ID.1` and `Reputational Harm Loss.1`. None of them is in this export.

## Output

```
HartFordUKAccountCurrentResults-<Month> <YYYY>.xlsx              <- script; Sheet1, row-number column + 79 columns
HartFordUKAccountCurrentResults-<Month> <YYYY> (Primary).xlsx    <- sent; Primary sheet, 79 columns + total row
HartFordUKAccountCurrentResults-<Month> <YYYY> (Excess).xlsx     <- sent; Excess sheet, 79 columns
```

It's an Excel file, and it's sent as Excel. Earlier versions of this page said to save as CSV.

## Tie out against the control file

The Day 10 run writes `Day 10 Control - <today>.csv` to Downloads. Its `Hartford` column holds the
sum of `Hartford Bound Premium` (first row) and the count of `Internal ID` (second row) for the
script's file. For October 2026 (`Day 10 Control - 2026-11-06.csv`) that was **633,299.51** and
**1,249**.

- The control file is written at the very end of the route. If a later carrier fails, no new control
  file is written, and an older one from the same day may be left in place. In that case, total
  `Hartford Bound Premium` and count `Internal ID` on your file yourself.
- On the sent files, add Primary and Excess together, and leave the Primary total row out of the
  count.
- Only flag a premium variance greater than **$0.05**.

## The Hartford ITD Report

The Day 10 route's notes say "NEED TO RUN THE HARTFORD ITD REPORT LOCALLY IN finance-tools". That's
this report. It's a **separate file**, not an input to the BDX: otc never reads it.

- **What it is.** Every Hartford UK file sent so far, stacked into one sheet. It reads the first
  sheet of every workbook under `~/Desktop/Hartford/` (subfolders included), and adds a `From`
  column with each row's source file name. The 2026-11-06 report had 16,099 rows from 30 files,
  `October 2024` through `September 2026 (Primary)` and `(Excess)`. It doesn't include the month
  you're building, because that hasn't been sent yet.
- **How to run it.** Copy last month's sent files into `~/Desktop/Hartford/<YYYY>/` (step 11), then:

  ```
  cd ~/Developer/finance-tools && uv run finance-tools generate-hartford-itd
  ```

  It writes `Hartford ITD Report - <today>.xlsx` to Downloads, with a row-number column in front.
  October 2026's is `Hartford ITD Report - 2026-11-06.xlsx`, filed in `2026-10/Day 10/Base`.
- **What to expect in it.** Columns line up by header, so anything that changed between months gets
  its own column: `Perc Price Increase Renewals` (April-June 2026 only), `Unnamed: 0` (the
  row-number column, left on the July, September and October 2025 files) and `Phishing Sublimit`
  (September 2026's rename, separate from `Phising Sublimit`). If you rename a column on a sent
  file, it splits like this in every later ITD report.

# Current Pending / Known Gaps

- **Three limit-like columns aren't cleaned.** `Phising Sublimit`, `Breach Response Cost` and
  `Hartford Limit of Liability` aren't on the script's limit list, so they keep their blanks and
  aren't sign-checked. The analyst zero-fills the first two on the Primary file by hand (step 9).
- **The sent-file steps vary.** Steps 7-12 aren't in the code, and they've changed month to month
  (see the list after step 11). Agree on one version with whoever receives the files.
- **Commission rate.** There's no automatic check. Confirm against the OTC sheet when in doubt
  (see the sanity checks).
- **Industry / employee / package-key columns.** The Hartford UK file doesn't carry
  `Employee Count`, `Attachment Point` or `Package Keys`, and the script doesn't look them up. If
  Hartford ever asks for them, that's new work, not a missed step.


# Running it in pipeui

Report in pipeui: **`Hartford UK AC`** (Day 10), built from otc's `HartfordUKBDX` on 2026-12-09.
Set it up once with `uv run finance-tools allianz-intl-bdx setup --country hartford` (re-runnable; it
only changes what's missing). Each month: download the exports into Downloads (pipeui's watch folder
loads them), load the month's Cyber Masterfile (the `Master` report), then **Data → Hartford UK AC → Outputs → Build output files**.
`uv run finance-tools allianz-intl-bdx check --month <YYYY-MM> --country hartford` builds the same files
and diffs them with what was sent.

**Inputs:** the NetSuite export (search 9108) and the Master, joined raw on `Internal ID`.

**Steps** (function set `Hartford UK BDX`): `hartford_master_gate` (Hartford Quota Share > 0, Policy
Subsidiary Coalition Risk Solutions Ltd., else the agency's) → `allianz_intl_relabel` (soft delete →
Cancellation - Flat / Endorsement) → `hartford_fill_limits` (otc's limit list, blank → 0, TBP's sign) →
`hartford_layer_book` (`Excess Layer` > 0 → Excess, else Primary) → `carrier_ac_formats`.

**Outputs:** `HartFordUKAccountCurrentResults-<Month> <YYYY> (Primary).xlsx`, `… (Excess).xlsx` (79
columns each) and `Hartford UK Control - <YYYY-MM>.csv` (sum of Hartford Bound Premium).

> **Parity.** October 2026: every cell matches otc's output, and the split matches the two sent files.
> November 2026 (built by hand from the raw exports): rows match. The November send left 21 `soft
> delete` descriptions as they were (pipeui and otc write Cancellation - Flat), added a
> `Perc Price Increase Renewals` column, and named the files `HartfordUK…-November 2026 - Primary.xlsx`
> / `- Excess (1).xlsx`. The sent Primary file also has a hand-typed totals row with no Internal ID.
