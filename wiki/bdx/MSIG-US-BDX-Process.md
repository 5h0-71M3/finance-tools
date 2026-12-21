# MSIG US BDX Process

# Overview

MSIG, US entity, reported under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc`. This is a **Day 10** monthly deliverable,
and it is **two** Excel files:

```
Coalition - MSIG US - <Month> <YYYY> BDX Report.xlsx               <- the main file
Coalition - MSIG US - Transverse - <Month> <YYYY> BDX Report.xlsx  <- the New York rows only
```

The script only makes the first one, and under a different name: the Day 10 route writes
`MSIGUSAccountCurrent - <Month> <YYYY>.xlsx`. The New York rows are then moved out of it **by hand**
into the Transverse file (step 7 and the **Transverse file** section), and the rest is saved
under the `Coalition - MSIG US - ...` name. For October 2026, both files in
`Account Current/2026-10/Day 10` came out of the script's file this way. Nothing else in them
changed.

The month name and year come from **today minus 15 days**, not from today. If you build on
2026-11-10, that lands on 2026-10-26, so the month is `October 2026`. Save both files without a
row-number / index column.

The script's name is deliberately `...AccountCurrent - ...` and **not**
`...AccountCurrentResults - ...`. The script finds the Netsuite source by the
`MSIGUSAccountCurrentResults` prefix, so a file named with `Results` in it would be picked up as the
source on the next run. Keep it that way if you rename anything.

**What changed recently.** MSIG US used to be run off to the side as a standalone script. It now
runs inside the Day 10 route, after the MSIG Australia file. Two limits —
`CBI Non IT System Failure` and `Data Recovery and Computer Replacement Costs` — are now pulled from
the STM Limits Report, because the MSIG US saved search does not carry them. Both get the same
cleanup and quota share as the other Surplus 3.0 limits (steps 2 and 5).

> Note: the old standalone script (`run_msig_us` in `local.py`) is still there. It writes
> `Coalition - MSIG US - <Month> <YYYY> BDX Report (STM Limits).xlsx` and does **not** apply the
> Master File filter, so it is the whole MSIG US book, not the month's file. It also writes a
> row-number index column in front (`Unnamed: 0`), and does not split out New York. For October 2026
> it held all 24 rows of the export (94 columns, counting the index), New York rows included, against
> 4 on the Master. Use the Day 10 output.

# Reports

## Netsuite

- **[MSIG US Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=10165&whence=)**
  (saved search 10165, exports as `MSIGUSAccountCurrentResults<N>.csv`) — this is the spine of the
  file. Every other report gets looked up onto it, and its column order becomes the delivered column
  order.

  **`Internal ID` is exported twice** (the first two columns). The second copy comes through as
  `Internal ID.1`. Unlike most carriers, **the script does not delete it** — the delivered file
  carries both. Leave it in.

  Columns the build actually touches: `Internal ID`, `Transaction Description`,
  `Total Bound Premium`, `MSIG Quota Share %`, and the limit columns in steps 4 and 5. Everything
  else passes through as Netsuite hands it over — including `MSIG Bound Premium`,
  `MSIG $ Commission To Coalition` and `MSIG Net Premium`, which are not recalculated.

- **STM Limits Report** (saved search 8180, exports as `DataQualityLimitsSTMResults<N>.csv`) —
  supplies **only two columns** for MSIG US:

  ```
  CBI Non IT System Failure, Data Recovery and Computer Replacement Costs
  ```

  The MSIG US saved search already carries the other Surplus 3.0 limits itself, so nothing else
  comes from this report. Ignore the rest of the file.

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column is **`Internal ID`** on both
  sides. A policy with no limits row comes across blank on both columns, and the blanks become `0`
  in step 5.

  **Check for duplicate `Internal ID`s in the limits report before you look anything up.** The
  script checks that the lookup did not change the MSIG US row count, and **stops** with
  `STM Limit Report merge changed the MSIG US row count` if it did. An Xlookup will quietly take the
  first match instead, so you have to do that check yourself.

## Master File

- **Master File** for the reporting month — the `Master` tab of the Cyber MasterFile workbook in
  that month's Account Current folder (e.g. `2026-10`). If that month's folder does not have it, the
  script falls back to the previous month's folder.

  This is **not** a column lookup. It is a **row filter that you apply last** (step 6). On the
  Master tab, keep only the rows where **both**:

  - `MSIG Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly `ProForma : GAAP : MGA Consolidation : Coalition, Inc`

  For "the row's subsidiary", use `Policy Subsidiary`. Where `Policy Subsidiary` is blank or `0`,
  use `Subsidiary [Agency Customer]` from the same row instead. (If the Master tab only has one of
  the two columns, use that one.)

  Take the `Internal ID` values off those rows, and keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **Leave `Internal ID.1` alone.** See the Reports section — the script keeps it.

2. **Look up the two STM limits** on `Internal ID` (see Reports) and put them at the **very end**
   of the file, in this order:

   ```
   CBI Non IT System Failure, Data Recovery and Computer Replacement Costs
   ```

   After the lookup, confirm the row count has not changed.

3. **`Transaction Description` — the soft delete pass.** Only cells that read literally
   `soft delete` change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything that is not `soft delete` is left exactly as it is. There is no binder edit pass on
   this file.

4. **Clean the Netsuite limit columns.** These are the limit columns on the current export that the
   script cleans:

   ```
   Aggregate Total Limit, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Crisis Management and Public Relationship,
   Cyber Extortion, Business Interruption And Extra Expense, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Computer Replacement, Technology E&O, Service Fraud, Reputational Harm Loss,
   Invoice Manipulation Sublimit, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
   Court Attendance Sublimit, MPL Sublimit, Systems Integrity Restoration
   ```

   On each one:

   1. Empty / blank cells become `0`.
   2. Strip out `$` signs and thousands commas.
   3. Text values of `-`, `none` and `no` become `0`.
   4. Convert to a whole number, no decimals — `10000.0` becomes `10000`. Drop the decimals, do not
      round them.
   5. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
      `Total Bound Premium`. If the premium is negative, the limit shows negative; if positive (or
      0), positive.

   **These are not multiplied by the quota share.** Only the step 5 columns are.

   > Note: the script's list was copied from another carrier, so it doesn't line up exactly with
   > this export. It also names `Total Limit`, `Allianz Limit of Liability`,
   > `Breach Response Costs Sublimit`, `Crisis Management and Public`,
   > `Business Interruption And Extra`, `Proof of Loss Preparation Expenses Sublimit`,
   > `Phishing Sublimit`, `Breach Response Costs` and `System Integrity Restoration`. None of those
   > are on the MSIG US export, so skip them. The other way round, these five columns **are** on the
   > export but **are not** in the script's list. They go out exactly as Netsuite sends them, so do
   > not clean them: `MSIG Limit of Liability`, `Proof of Loss Preparation Expenses`,
   > `Phising Sublimit`, `Breach Response Cost`, `TCPA`.

5. **Clean the 15 Surplus 3.0 limits, then multiply them by the quota share.**

   ```
   Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
   DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
   CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
   CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
   Per Event Limit, Data Recovery and Computer Replacement Costs
   ```

   Run the same five-part cleanup as step 4, **and then** multiply each one by that row's
   `MSIG Quota Share %`. The script multiplies by the column exactly as it stands, so it has to be a
   plain decimal: `1` is 100%, `0.25` is 25%. If your export shows it as text like `25.0%`, read it
   as `0.25` first.

   All 15 have to be present. Thirteen come from the MSIG US export, and the last two come from
   step 2. If one is missing, the script fails, so stop and check the export rather than adding a
   blank column.

   Because the whole-number step happens *before* the multiplication, these 15 can end up with
   decimals while the step 4 columns never do.

   `Surplus 3.0` and `Anyone Claim (Unlimited Reinstatements)` are on the export too. They are not
   cleaned and not scaled, so they pass through as they arrived.

6. **Apply the Master File filter.** Do this after all the formatting above, and before the New
   York split in step 7.
   The conditions and the `Internal ID` matching are described in the Master File section of
   Reports.

7. **Move the New York rows out.** Cut every row where `Insured State` is `NY` and put it in the
   Transverse file (see the **Transverse file** section). Leave the main file with everything else.
   **This step is not in the script.** The Day 10 output still has the New York rows in it, so you
   have to do this by hand even when the script ran.

8. **Save the main file as Excel** (`.xlsx`), with no index / row-number column, as
   `Coalition - MSIG US - <Month> <YYYY> BDX Report.xlsx`. Keep the sheet as the script names it
   (`Sheet1`).

# Renames and Deletions

## Renames

There are **no renames** on this file. The columns go out under the names the Netsuite saved search
uses, in the order it uses them. The two STM columns from step 2 sit at the very end.

## Deletions

- **No columns are deleted** from the main file. That includes `Internal ID.1`. (The Transverse
  file drops it. See below.)
- The rows dropped by the Master File filter in step 6.
- The New York rows moved to the Transverse file in step 7.

## Output

Two files, Excel, no index column. The month name and year are the month of today minus 15 days.

```
Coalition - MSIG US - <Month> <YYYY> BDX Report.xlsx               <- everything but NY, sheet "Sheet1"
Coalition - MSIG US - Transverse - <Month> <YYYY> BDX Report.xlsx  <- NY rows only, sheet "NY"
```

The script's own file, `MSIGUSAccountCurrent - <Month> <YYYY>.xlsx`, is the starting point for both.
It is not sent under that name.

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv`. Its
`MSIG US` column holds the sum of `MSIG Bound Premium` and the count of `Internal ID`. It is taken
**before** the New York rows come out, so it ties to the **two files added together**, not to the
main file alone. For October 2026, the control shows 17,453.00 over 4 rows. The main file has
15,117.00 over 3 rows and the Transverse file has 2,336.00 over 1 row. Only flag a premium variance
greater than **$0.05**; anything smaller is rounding.

**If MSIG US is skipped.** If anything goes wrong building this file (a missing column, the row
count check in step 2), the Day 10 route prints `Skipped MSIG US: <reason>` and keeps going. The
`MSIG US` control column is then blank. Read the printed reason, fix the source, and re-run, or
build it by hand from this page.

# Transverse file

The second deliverable. It holds the month's **New York** MSIG US rows, and nothing else. It is
made **by hand**. No code writes it. Build the main file first (steps 1-6), then:

1. **Pick the rows.** Take every row where `Insured State` is `NY`. (The state is also the third
   segment of `External ID`, e.g. `CCP1168517-01-NY-1000-RN`.)
2. **Delete the `Internal ID.1` column.** This is the only column difference from the main file. The
   Transverse file has 92 columns, in the same order as the main file's 93, minus `Internal ID.1`.
3. **Do not change any values.** The rows go across exactly as steps 1-6 left them, limits and
   quota share included.
4. **Put them on a sheet named `NY`**, in a new workbook, with the headers in row 1 and no index
   column.
5. **Save as Excel** (`.xlsx`) as:

   ```
   Coalition - MSIG US - Transverse - <Month> <YYYY> BDX Report.xlsx
   ```

   For example, `Coalition - MSIG US - Transverse - October 2026 BDX Report.xlsx`.

6. **Take those rows out of the main file** (step 7 in Formatting).

**If there are no New York rows,** there is no Transverse row to send that month. In February,
July, August and September 2026 there were none, and no Transverse file is in those months' Day 10
folders. Check with the team before you send an empty one.

> Note: the New York rule is **inferred from the files, not written down anywhere**. In October
> 2026 the Master gave MSIG US four rows. All four are `SMB Program`, `SURPLUS`, `CCP`, at a 100%
> share. The one in the Transverse file (Internal ID `10502620`) is the only one with
> `Insured State` `NY`, so `Insurance Program`, `Market` and `Policy Type` can't be what picks it.
> Earlier months match: the October 2025 and January 2026 files were split the same way, as
> `... BDX Report (MS Tranverse).xlsx` (one NY row, sheet `NY`) and
> `... BDX Report (MSIG Specialty).xlsx` (everything else, across CA, WA, HI, NC, GA and a mix of
> programs, markets and policy types). Those files are in `Account Current/2026-01/Day 10`. Every
> one of those Transverse rows is the same insured, so this can't tell "all New York business"
> apart from "this one New York policy". If a second NY insured shows up, confirm before you move
> it.


# Running it in pipeui

Report in pipeui: **`MSIG US AC`** (Day 10, NetSuite search 10165), built from otc's `MSIGUSBDX` on
2026-12-09.
Set it up once with `uv run finance-tools allianz-intl-bdx setup --country msig-us` (re-runnable; it
only changes what's missing). Each month: download the exports into Downloads (pipeui's watch folder
loads them), load the month's Cyber Masterfile (the `Master` report), then **Data → MSIG US AC → Outputs → Build output files**.
`uv run finance-tools allianz-intl-bdx check --month <YYYY-MM> --country msig-us` builds the same files
and diffs them with what was sent.

**Inputs:** the NetSuite export `MSIGUSAccountCurrentResults`, the Master (raw) and the STM Limits
report (`Lim *`), both on `Internal ID`.

**Steps** (function set `MSIG US BDX`): `msig_us_master_gate` → `msig_us_limits` (two STM limit columns,
relabel, System Integrity Restoration filled, the new limits × MSIG Quota Share) → `msig_us_ny_book`
(`Insured State` = NY → the Transverse file) → `carrier_ac_formats`.

**Outputs:** `Coalition - MSIG US - <Month> <YYYY> BDX Report.xlsx` (93 columns),
`Coalition - MSIG US - Transverse - <Month> <YYYY> BDX Report.xlsx` (the NY rows, 92 columns, without
`Internal ID.1`) and `MSIG US Control - <YYYY-MM>.csv`.

> **Parity.** October and November 2026: both files match every cell of the send.
