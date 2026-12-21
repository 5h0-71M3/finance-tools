# HDI Canada BDX Process

# Overview

This page covers the monthly **HDI Canada** BDX (cyber), reported under the subsidiary
**Coalition Insurance Solutions Canada Inc.** It's a **Day 10** deliverable. The otc script writes
**one** Excel file, with no row-number / index column:

```
HDICanadaAccountCurrent - <YYYY>.<MM>.xlsx
```

The month and year come from **today minus 15 days**. A build on 2026-11-09 lands on 2026-10-25,
so the file is `HDICanadaAccountCurrent - 2026.10.xlsx`. (The script works this date out when the
otc server starts, not when you call the route, so restart it if it has been running since last
month.)

**What changed recently.** In November 2026 the 13 Surplus 3.0 coverage columns (including `Data
Recovery and Computer Replacement Costs`) started getting the same limit cleanup as the other
limits instead of going out blank, and the Master gate started reading `Policy Subsidiary` (falling
back to `Subsidiary [Agency Customer]`). In October 2026 the Australia rows were split out of this
file.

**One report holds two books.** The HDI saved search (`HDICanadaResults`) carries both the Canada
and the Australia books. They're split on the `Market` column: rows where `Market` is `AUSTRALIA`
are **not** part of this file. They go out as the HDI Australia (Canada format) file, covered on
[HDI-Australia-BDX-Process.md](HDI-Australia-BDX-Process.md). Everything else (`CANADA`, `EXCESS`,
blank) stays here. See Formatting step 1.

**Don't multiply limits by the quota share.** The HDI saved search **already applies the HDI quota
share** to the limits and coverages. The script only cleans, zero-fills and signs them (Formatting
step 4). Earlier versions of this page said to multiply by `HDI Quota Share %`. That was wrong.

This is a light file. Apart from the Master gate, every column goes out **exactly as NetSuite
exported it**, except the soft-delete descriptions (step 3) and the limit columns (step 4). There
are no lookups, no renames, no date or percentage reformatting, and no derived premium columns.

The steps below were checked against the October 2026 file
(`HDICanadaAccountCurrent - 2026.10.xlsx`, built from `HDICanadaResults641.csv`). Following them
reproduces it exactly: the same 92 columns in the same order, the same 1,577 rows, and no differing
cells.

# Reports

## Netsuite

- **[HDI Canada Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=7943&whence=)**
  (saved search 7943, exports as `HDICanadaResults<n>.csv`, for example `HDICanadaResults641.csv`).
  This is the whole file. Two things to know about the raw export:
  - it has **93 columns**, including `Internal ID` **twice** (the second copy shows up as
    `Internal ID.1`). Delete the second copy (step 2).
  - it holds **both** the Canada and Australia books (step 1). The October 2026 export had 43,665
    `CANADA`, 92 `EXCESS` and 9,053 `AUSTRALIA` rows.

  The script doesn't read this from a production folder. It reads the **most recently modified**
  file in `~/Downloads` whose name starts with `HDICanadaResults`, saved in the last 30 days. Make
  sure the newest one is the export you want before running.

  NetSuite saved searches are usually set to filter `Modified Date` to the previous day. Edit the
  search, remove that filter, Preview, then Run before exporting.

  > Note: `HDICanadaResults` is the **export**. `HDICanadaAccountCurrent` is the **delivered** file.
  > Don't mix them up when you open files from Downloads.

No other report is joined onto this file. The script doesn't load a Limits Report or any Looker
report for HDI Canada. Earlier versions of this page described Limits Report and Looker
(Industries / Endorsement) lookups on `Transaction ID`. None of them happen, so skip them.

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `2026-10/Masterfile-Cyber-10.2026-2026-11-01.xlsx`). You pass the file name to the Day 10
  route. If it isn't in the month's folder (or `<YYYY>/<YYYY-MM>`), the script tries the previous
  month's folder.

  It's a **row filter only** (step 5). On the `Master` sheet, keep the rows where **both**:

  - `HDI Quota Share` is greater than 0 (on the Master it's a decimal, such as `0.3`), **and**
  - the subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition Insurance Solutions Canada Inc.`

  For the subsidiary, use `Policy Subsidiary`. Where that's blank or `0` (after trimming spaces),
  use `Subsidiary [Agency Customer]` from the **same row**. On an older Master with no
  `Policy Subsidiary` column, use `Subsidiary [Agency Customer]` for every row. (This used to be
  `Subsidiary [Agency Customer]` alone.)

  Take the `Internal ID` values from those Master rows. For the lookup (Vlookup, Xlookup,
  Index-Match, etc.), the key column is **`Internal ID`** on both sides: keep only the BDX rows whose
  `Internal ID` is on that list. Nothing comes across from the Master.

# Formatting

Work through these in order.

**Open the export as text first.** The delivered file keeps NetSuite's text exactly: dates read
like `10-01-26`, percentages like `30.0%`, postal codes like `T6N 1H8`. If you double-click the CSV,
Excel turns the dates into real dates and the percentages into numbers, and your file won't tie
out. Import it instead (**Data → From Text/CSV**) and set every column except the limit and premium
columns to **Text**.

1. **Remove the Australia rows.** Delete every row whose `Market` is exactly `AUSTRALIA` (exact
   match, case-sensitive). The values you'll see are `CANADA`, `AUSTRALIA` and `EXCESS`. `CANADA`,
   `EXCESS` and any blanks stay. The `AUSTRALIA` rows are the HDI Australia (Canada format) file.

   Do this first. The Master gate in step 5 should drop the Australia rows anyway (they're on the
   AUS subsidiary), but removing them up front keeps the row counts honest.

2. **Delete the duplicate `Internal ID`.** The export has `Internal ID` twice. Delete the second
   copy (`Internal ID.1`). That's the **only** column you delete.

3. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else stays as it is (`Issuance`, `Endorsement`, `Cancellation - Flat`,
   `Cancellation - Pro-Rated`, `Reinstatement`). There's no binder-edit pass on this file, and
   `Transaction Type` is left as NetSuite sent it. In October 2026, 17 soft deletes made it through
   the Master gate: 15 became `Cancellation - Flat` and 2 became `Endorsement`.

4. **Clean the 44 limit columns.** These columns all come from the export itself:

   ```
   Aggregate Total Limit, Total Limit, HDI Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Breach Response Costs,
   Crisis Management and Public Relationship, Cyber Extortion,
   Business Interruption And Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
   Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
   Reputational Harm Loss, Court Attendance Sublimit, Criminal Reward Sublimit,
   Funds Transfer Liability Sublimit, Invoice Manipulation Sublimit, MPL Sublimit,
   Phishing Sublimit, Proof of Loss Preparation Expenses,
   Data Recovery and Computer Replacement Costs, Breach Response Separate Limit,
   DBI Security Failure, DBI Voluntary Shutdown, DBI Systems Failure,
   Contingent Business Interruption (CBI), CBI Security Failure, CBI System Failure,
   CBI Voluntary Shutdown, CBI Non IT Security Failure, CBI Non IT System Failure,
   Missed Bid, Enhanced Privacy
   ```

   The last 13 (from `Data Recovery and Computer Replacement Costs` on) are the Surplus 3.0
   coverages. They come straight from `HDICanadaResults`, not from a separate limits report, and
   until November 2026 they went out blank.

   On each one:

   1. Empty / blank cells become `0`. This is most of what the step does. In October 2026, for
      example, `Phishing Sublimit` was blank on 331 rows and `Data Recovery and Computer
      Replacement Costs` on 296.
   2. Strip out `$` signs and thousands commas. Text values of `none`, `no` or `-` become `0`.
   3. Take the **absolute value** and drop any decimals (cut them off, don't round), so `10000.0`
      becomes `10000`.
   4. **Sign alignment.** Give the cell the same sign as that row's `Total Bound Premium`: negative
      when the premium is negative, positive otherwise (a premium of exactly 0 counts as
      positive). The premium decides the sign, not the sign the limit came in with. For example,
      Internal ID 10629654 (an `Endorsement` with $500.00 of premium) came in with a
      `Funds Transfer Liability Sublimit` of `-150000` and goes out as `150000`.

   **Do not multiply by `HDI Quota Share %`.** The saved search already applies the quota share.

   Leave every other column alone, including `TCPA`, `Primary Insurance`, `Revenue`,
   `Gross Profit / Net Revenue` and `Excess Layer`.

5. **Apply the Master File filter.** Keep only the rows whose `Internal ID` passes the Master gate
   in the Reports section. It's a pure row filter, so it doesn't matter when you do it. The script
   does it last.

6. **Save as Excel** (`.xlsx`), no index / row-number column, under the file name in the Overview.
   Keep the columns in the order they came out of the export (the export order minus
   `Internal ID.1`).

## Optional sanity checks

The script doesn't validate this file, but these held on every row of the October 2026 file and
are quick to check by hand. Read the `%` text as a decimal, so `30.0%` is `0.30`:

- `HDI Bound Premium` = `Total Bound Premium` × `HDI Quota Share %`
- `HDI $ Commission to Coalition` = `HDI Bound Premium` × `Coalition Commission %`
- `HDI Net Premium` = `HDI Bound Premium` × (1 − `Coalition Commission %`)

Allow $0.02 on each. These columns come from NetSuite; you don't build them. There's no automatic
commission-rate check for HDI, so if a rate looks off, confirm `Coalition Commission %` against the
[OTC Commission Rate sheet](https://docs.google.com/spreadsheets/d/1yHG90_XFwbneIrGhwgpDMNjelcn2BK90j36lu5BEijo/edit?gid=1587427731#gid=1587427731).
October 2026 had `30.0%` and `38.0%`.

# Renames and Deletions

## Renames

**None.** Every column goes out under its export name, including `SIR / Attachment Point`.
Earlier versions of this page renamed it to `SIR` and renamed the `Run-Off` columns. The script
does neither, and this export has no `Run-Off` columns.

## Deletions

- The `AUSTRALIA` rows (step 1).
- The duplicate `Internal ID.1` column (step 2).
- Everything the Master gate filters out (step 5).

That's all. Earlier versions of this page also deleted `Quote Coalition Policy Number` and
`Reputational Harm Loss.1`. Neither is in this export.

## Output

```
HDICanadaAccountCurrent - <YYYY>.<MM>.xlsx     <- 92 columns
```

The same route also writes `HDIAUSCanadaFormatAccountCurrent - <YYYY>.<MM>.xlsx` from the
`AUSTRALIA` rows. That's the other book. Don't combine them.

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv` to
Downloads. Its `HDI - CAN` column holds the sum of `HDI Bound Premium` (first row) and the count of
`Internal ID` (second row) for this file. For October 2026 that was **1,656,380.27** and **1,577**.

- There's an `HDI - AUS` column next to it for the Australia (Canada format) file, and an
  `HDI AUS` column for the Australia-format file. Don't add either one to this file's figures.
- The control file is written at the very end of the route. If a later carrier fails, no new
  control file is written, and an older one from the same day may be left in place. In that case,
  total `HDI Bound Premium` and count `Internal ID` on your file yourself.
- Only flag a premium variance greater than **$0.05**.

# Current Pending / Known Gaps

- **Commission rate.** There's no automatic check. Confirm against the OTC sheet when in doubt
  (see the sanity checks).
- **Industry / employee / package-key columns.** The HDI Canada file doesn't carry
  `Employee Count`, `Attachment Point` or `Package Keys`, and the script doesn't look them up. If
  HDI ever asks for them, that's new work, not a missed step.


# Running it in pipeui

Report in pipeui: **`HDI Canada AC`** (Day 10), built from otc's `HDICanadaBDX` on 2026-12-09.
Set it up once with `uv run finance-tools allianz-intl-bdx setup --country hdi-can` (re-runnable; it
only changes what's missing). Each month: download the exports into Downloads (pipeui's watch folder
loads them), load the month's Cyber Masterfile (the `Master` report), then **Data → HDI Canada AC → Outputs → Build output files**.
`uv run finance-tools allianz-intl-bdx check --month <YYYY-MM> --country hdi-can` builds the same files
and diffs them with what was sent.

**Inputs:** the NetSuite export `HDICanadaResults` and the Master, joined raw on `Internal ID`.

**Steps** (function set `HDI Canada BDX`): `hdi_can_master_gate` (drops `Market` = AUSTRALIA; HDI Quota
Share > 0 and the Canada subsidiary) → `allianz_intl_relabel` → `hdi_can_fill_limits` (otc's list; the
search already applies the quota share) → `hdi_can_global_se_book` (`HDI Global SE` = Yes → Global SE,
else HDI) → `carrier_ac_formats`.

**Outputs:** `HDICanadaAccountCurrent (HDI) - <YYYY>.<MM>.xlsx`, `HDICanadaAccountCurrent (Global SE) -
<YYYY>.<MM>.xlsx` (92 columns each) and `HDI Canada Control - <YYYY-MM>.csv`.

> **Parity.** October 2026: every cell matches otc and the two sent files. November 2026: both files
> match every cell of the send (which used `HDICanadaAccountCurrent_HDI - …` names).
