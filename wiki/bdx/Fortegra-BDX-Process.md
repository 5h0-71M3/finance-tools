# Fortegra BDX Process

# Overview

This page covers the monthly **Fortegra** BDX (US surplus lines cyber), reported under the subsidiary
**Coalition, Inc** (`ProForma : GAAP : MGA Consolidation : Coalition, Inc`). It's a **Day 10**
deliverable. The otc script builds it in the standard Day 10 run
(`/bdx/day10/<Cyber Master file name>`, Zurich switched off) and writes **one** Excel file, with no
row-number / index column:

```
FortegraAccountCurrent - <Month> - <YYYY>.<MM>.xlsx
```

The month and year come from **today minus 15 days**: the month spelled out, then the year and the
two-digit month. A build on 2026-11-06 lands on 2026-10-22, so the file is
`FortegraAccountCurrent - October - 2026.10.xlsx`. (The script works this date out when the otc
server starts, not when you call the route, so restart it if it has been running since last month.)

The file goes out as that `.xlsx`. Earlier versions of this page said it's delivered as a CSV. The
script writes Excel, and the copy in the Day 10 folder is Excel.

**What's in the file.** The NetSuite Fortegra Account Current export (96 columns) with:

- 21 Surplus 3.0 columns looked up from the STM Limits Report (step 1),
- `MPL Sublimit` renamed to `MPL Total Limit 100%`, plus 9 new MPL / Cyber premium-split columns
  (step 6),
- 43 new `Fortegra <limit>` columns, each limit times `Fortegra %` (step 8),

so **169 columns**, cut down to the rows the Master File says are this month's Fortegra
transactions (step 9).

**What changed recently.** In October 2026 `Data Recovery and Computer Replacement Costs` was added
from the STM Limits Report, along with its `Fortegra` copy. In November 2026 the Master gate started
reading `Policy Subsidiary` (falling back to `Subsidiary [Agency Customer]`). That second change is
**not committed yet** in otc, and it didn't change any October 2026 rows.

The steps below were checked against the October 2026 file
(`FortegraAccountCurrent - October - 2026.10.xlsx`, built from
`FortegraAccountCurrentSTMSampleResults693.csv`, `MPL - Premium Breakdown 2026-11-06T1730.csv` and
`DataQualityLimitsSTMResults904.csv`). Following steps 0-10 reproduces the script's file exactly:
the same 169 columns in the same order, the same 6,778 rows, and no differing cells. The September
2026 file (6,244 rows) ties out the same way. The copy that was **sent** also has the by-hand edits
in steps 11 and 12.

# Reports

## Netsuite

- **[Fortegra Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6282&whence=)**
  (saved search 6282, exports as `FortegraAccountCurrentSTMSampleResults<n>.csv`, for example
  `FortegraAccountCurrentSTMSampleResults693.csv`). This is the spine of the file. Things to know
  about the raw export:
  - It's big: about 227 MB and 288,177 rows in October 2026. Only 6,778 of those survive the Master
    gate (step 9). If Excel struggles, do the Master gate first. It's a pure row filter, so it
    doesn't change any other step.
  - It has **96 columns**, including `Surplus Lines Tax` **twice**. Keep both. (In pandas the
    second one shows up as `Surplus Lines Tax.1`.)
  - `LOB Code` comes in as `Coalition Cyber` on every row. It's overwritten (step 7).
  - `Fortegra Bound Premium Less TRIA` comes in **blank**. It's filled in (step 2).

  The script doesn't read this from a production folder. It reads the **most recently modified**
  file in `~/Downloads` whose name starts with `FortegraAccountCurrentSTMSampleResults`, saved in the
  last 30 days. Make sure the newest one is the export you want before running.

  NetSuite saved searches are usually set to filter `Modified Date` to the previous day. Edit the
  search, remove that filter, Preview, then Run before exporting.

  > Note: `FortegraAccountCurrentSTMSampleResults` is the **export**. `FortegraAccountCurrent - ...`
  > is the **delivered** file. Don't mix them up when you open files from Downloads.

- **[STM Limits Report](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8180)**
  (saved search 8180, exports as `DataQualityLimitsSTMResults<n>.csv`, for example
  `DataQualityLimitsSTMResults904.csv`). The script reads the most recently modified
  `DataQualityLimitsSTMResults` file in `~/Downloads` (last 30 days). It supplies these **21**
  columns, in this order:

  ```
  Surplus 3.0, Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
  DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
  CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
  CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy, Per Event Limit,
  Non-IT Vendor CBI, Anyone Claim (Unlimited Reinstatements), Run-Off, Run-Off Start Date,
  Run-Off End Date, Data Recovery and Computer Replacement Costs
  ```

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column is **`Internal ID`** on both
  sides. A transaction with no row in this report gets blanks in all 21 columns. (In October 2026
  every Fortegra row had a match.)

  > Note: the script stops if the export is missing any of these 21 columns, including `Data
  > Recovery and Computer Replacement Costs`. Check the export has them all before you start.

## Looker Reports

- **[MPL - Premium Breakdown](https://thecoalitionworkshop.looker.com/looks/3551?toggle=det,fil)**
  (look 3551, downloads as `MPL - Premium Breakdown <YYYY-MM-DD>T<hhmm>.csv`, for example
  `MPL - Premium Breakdown 2026-11-06T1730.csv`). The script reads the most recently modified file
  in `~/Downloads` whose name starts with `MPL - Premium Breakdown` (last 30 days; an `.xlsx`
  download matches too). It's the same report the Allianz US Day 5 run uses.

  It has four columns: an unnamed row number, `Transaction ID`, `Quote Coalition Policy Number` and
  `Total Bound MPL Premium` (text like `$9,299.00`). It feeds the MPL / Cyber split (step 6d). For
  the lookup, the key column is **`Coalition Policy Number`** on the Fortegra file and **`Quote
  Coalition Policy Number`** on the MPL report. The value brought across is `Total Bound MPL
  Premium`.

  The report can list the same policy number more than once (the November 2026 download had 11 repeat
  rows, usually a live row plus a `DELETED` row). The script takes the **last** matching row
  in the report, so when you look it up by hand, search from the bottom (Xlookup with search mode
  `-1`).

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `2026-10/Masterfile-Cyber-10.2026-2026-11-01.xlsx`). You pass the file name to the Day 10
  route. If it isn't in the month's folder (`<YYYY>-<MM>`, or `<YYYY>/<YYYY>-<MM>`), the script
  tries the previous month's folder.

  It's a **row filter only** (step 9). On the `Master` sheet, keep the rows where **both**:

  - `Fortegra Quota Share` is greater than 0 (on the Master it's a decimal, such as `0.35`), **and**
  - the subsidiary is exactly `ProForma : GAAP : MGA Consolidation : Coalition, Inc` (nothing after
    `Inc`, so the Canada / AUS / UK subsidiaries don't count).

  For the subsidiary, use `Policy Subsidiary`. Where that's blank or `0` (after trimming spaces),
  use `Subsidiary [Agency Customer]` from the **same row**. On an older Master with no
  `Policy Subsidiary` column, use `Subsidiary [Agency Customer]` for every row. (This used to be
  `Subsidiary [Agency Customer]` alone. For October 2026 both rules keep the same 6,778 rows.)

  Take the `Internal ID` values from those Master rows. For the lookup, the key column is
  **`Internal ID`** on both sides: keep only the Fortegra rows whose `Internal ID` is on that list.
  Nothing comes across from the Master.

## Not used for Fortegra

Earlier versions of this page listed the Looker **Endorsement Report** (look 3073, package keys) and
**Industries Report** (look 4136, `Employee Count` / `Attachment Point`), joined on `Transaction ID`.
The Fortegra script doesn't load either one, and the file has no `Employee Count`,
`Attachment Point` or `Package Keys` columns. Skip them.

The **OTC Commission Rate Google Sheet** isn't used to build the file either. It's only for the
optional rate check (see the sanity checks below).

# Formatting

Work through these in order. Steps 0-10 are what the script does. Steps 11-12 are by-hand edits
that were made on the copy that was sent.

0. **Open the export as text.** The delivered file keeps NetSuite's text as it is: dates read like
   `10-07-25` or `10/2/2025 7:44 am`, percentages like `35.0%`, zip codes like `30328`. If you
   double-click the CSV, Excel turns the dates into real dates and the percentages into numbers,
   and your file won't tie out. Import it instead (**Data → From Text/CSV**) and set every column
   except the limit and premium columns to **Text**.

   One exception: cells that read exactly `N/A`, `n/a`, `NA`, `#N/A`, `#NA`, `<NA>`, `NULL`,
   `null`, `NaN`, `nan` or `None` come across **blank** (the script reads them as empty). In October 2026 that was
   three `Insured Address Line 2` cells (`N/A`, `n/a`, `NA`).

   Earlier versions of this page said to reformat the dates to `m/d/yyyy h:mm:ss`, pad zip codes,
   show percentages with two decimals and blank out `1900-01-00` retro dates. The script does none
   of that. Leave those columns as NetSuite sent them.

1. **Add the 21 Surplus 3.0 columns.** Look them up from the STM Limits Report on `Internal ID`
   (see Reports) and add them at the far right, after `Proof of Loss Preparation Expenses
   Sublimit`, in the order listed there. A transaction with no row in that report stays blank.
   Bring the values across as they are. The limit columns among them get cleaned in step 8.
   `Surplus 3.0`, `Anyone Claim (Unlimited Reinstatements)`, the three `Run-Off` columns and
   `Non-IT Vendor CBI` aren't cleaned. (`Non-IT Vendor CBI` is mostly blank; see step 11.)

2. **Fill `Fortegra Bound Premium Less TRIA`.** It comes in blank. Overwrite it in place with
   `Fortegra Bound Premium` − `Fortegra TRIA Premium`. In October 2026 no row had any Fortegra TRIA,
   so it equals `Fortegra Bound Premium` throughout.

3. **`Transaction Description`: the binder-edit pass.** Look at the `Transaction ID` **as
   exported** (before step 5). Split it on `-` and look at the last piece. If it's `BE1`, `BE3` or
   `BE5`, and the description isn't already `Endorsement`:

   - `Total Bound Premium` **negative** → `Cancellation - Flat`
   - `Total Bound Premium` **positive** → `Reinstatement`
   - `Total Bound Premium` exactly 0 → leave it

   In October 2026 two rows changed: `CCP1137369-02-NY-1001-E-BE1` ($6,243.00) went from
   `Cancellation - Flat` to `Reinstatement`, and `CCP1021674-08-NJ-1000-RN-BE1` (−$13,098.00) went
   from `Issuance` to `Cancellation - Flat`.

4. **`Transaction Description`: the soft-delete pass.** Every cell that reads exactly
   `soft delete` becomes **`Endorsement`**, whatever the sign of the premium. (Fortegra differs from
   most carriers here: a negative soft delete does **not** become `Cancellation - Flat`.) In October
   2026 that was 54 rows, all negative.

   Everything else stays as it is. `Transaction Type` (`New` / `Renewal`) is left as NetSuite sent
   it.

5. **Strip the UUID from `DELETED` transaction IDs.** Split the `Transaction ID` on `-`. If one of
   the pieces is exactly `DELETED`, delete the 4th through 8th pieces and join the rest back with
   `-`. On a `CCP...` ID those five pieces are the UUID, so
   `CCP1190725-00-DELETED-870d36b2-e0e0-454d-9ef5-2c1ac94faa53-NH-1000-ND` becomes
   `CCP1190725-00-DELETED-NH-1000-ND`. October 2026 had four of these, all `CCP...`.

   > Note: the script always removes pieces 4-8, so on a `C-XXXX-...` style ID it cuts the wrong
   > pieces (`C-4LPY-049975-CYBER-2022-DELETED-a073a73b-0252-4612-9b2f-131fb35d8168-CA-1000-N`
   > becomes `C-4LPY-049975-4612-9b2f-131fb35d8168-CA-1000-N`). None reached the October file. To
   > tie out, copy the script; if you see one, raise it.

6. **The MPL / Cyber premium split.** Fortegra wants the premium on its MPL-endorsed policies split
   between MPL and cyber. Read every percentage as a decimal (`35.0%` → `0.35`,
   `32.0%` → `0.32`). The new columns go at the far right, after
   `Data Recovery and Computer Replacement Costs`, in the order 6b-6j.

   a. **`MPL Sublimit` → `MPL Total Limit 100%`.** Fill blank `MPL Sublimit` cells with `0`, then
      rename the column to `MPL Total Limit 100%`. It stays where it is. It does **not** get the
      step 8 limit cleanup or sign alignment, so it keeps whatever sign NetSuite sent.
   b. **`Fortegra MPL %`** = a copy of `Fortegra %` (same text, for example `35.0%`).
   c. **`Fortegra MPL Limit`** = `Fortegra MPL %` × `MPL Total Limit 100%`.
   d. **`Total MPL Premium`.** Look up `Total Bound MPL Premium` from the MPL - Premium Breakdown
      report (key: `Coalition Policy Number` here, `Quote Coalition Policy Number` there; last
      matching row wins). Strip the `$` and commas and round to 2 decimals. Then:
      - `Fortegra MPL Limit` is **0**, or the policy isn't on the report → `0`
      - `Fortegra MPL Limit` is **positive** → the looked-up premium
      - `Fortegra MPL Limit` is **negative** → the looked-up premium made negative

      The sign comes from the MPL limit, not from `Total Bound Premium`.
   e. **`Fortegra Bound MPL Premium`** = `Total MPL Premium` × `Fortegra MPL %`. Not rounded.
   f. **`Fortegra Net MPL Premium`** = `Fortegra Bound MPL Premium` − (`Fortegra Bound MPL
      Premium` × `Coalition Commission%`), rounded to 2 decimals.
   g. **`Fortegra Cyber %`** = a copy of `Fortegra %`.
   h. **`Total Cyber Premium`** = `Total Bound Premium` − `Total MPL Premium`. Not rounded.
   i. **`Fortegra Bound Cyber Premium Less TRIA`** = (`Total Cyber Premium` × `Fortegra Cyber %`) −
      `Fortegra TRIA Premium`. Not rounded.
   j. **`Fortegra Net Cyber Premium`**: take the step 6i figure, add back `Fortegra TRIA Premium`,
      then subtract the commission, which is `Coalition Commission%` × (step 6i figure + `Fortegra
      TRIA Premium`). Round to 2 decimals. With no TRIA that's just 6i × (1 − commission).

   **Worked examples.**

   - **Most rows (no MPL).** `MPL Sublimit` is blank on almost every row, so `Fortegra MPL Limit` is
     0, all the MPL columns are 0 and the whole premium is cyber. Internal ID 9943036: `Total Bound
     Premium` 932.00, `Fortegra %` 35.0%, `Coalition Commission%` 32.0% → `Total Cyber Premium`
     932.00, `Fortegra Bound Cyber Premium Less TRIA` 326.20, `Fortegra Net Cyber Premium` 326.20 −
     104.38 = 221.82 (the same as `Fortegra Net Premium`).
   - **An MPL policy the report shows at $0.00 (what happened in October 2026).** Internal ID
     10524625 (`US Cyber MPL SME`, `Issuance`): `Total Bound Premium` 22,509.00, `Fortegra %`
     35.0%, `MPL Sublimit` 5,000,000 → `MPL Total Limit 100%` 5,000,000, `Fortegra MPL Limit`
     1,750,000. The MPL report lists `C-4MJT-010142-CYBER-2026` at `$0.00`, so `Total MPL Premium`,
     `Fortegra Bound MPL Premium` and `Fortegra Net MPL Premium` are 0, `Total Cyber Premium` is
     22,509.00, `Fortegra Bound Cyber Premium Less TRIA` is 7,878.15 and `Fortegra Net Cyber
     Premium` is 7,878.15 − 2,521.008 = 5,357.14. All five October MPL policies came out like this
     (see step 12).
   - **An MPL policy with premium on the report** (made-up numbers; there were none in October
     2026). `Total Bound Premium` 10,000.00, `Fortegra %` 35.0%, `Coalition Commission%` 32.0%,
     `MPL Sublimit` 1,000,000, MPL report `$1,500.00`, no TRIA:
     `Fortegra MPL Limit` 350,000 → `Total MPL Premium` 1,500.00 → `Fortegra Bound MPL Premium`
     525.00 → `Fortegra Net MPL Premium` 525.00 − 168.00 = 357.00. `Total Cyber Premium`
     8,500.00 → `Fortegra Bound Cyber Premium Less TRIA` 2,975.00 → `Fortegra Net Cyber Premium`
     2,975.00 − 952.00 = 2,023.00. If the same policy had `MPL Sublimit` −1,000,000 (a reversal),
     `Fortegra MPL Limit` would be −350,000 and `Total MPL Premium` −1,500.00.
   - **With TRIA** (made-up). Same as above but `Fortegra TRIA Premium` 30.00:
     `Fortegra Bound Cyber Premium Less TRIA` = 2,975.00 − 30.00 = 2,945.00. Commission = 0.32 ×
     (2,945.00 + 30.00) = 952.00. `Fortegra Net Cyber Premium` = 2,945.00 − 952.00 + 30.00 =
     2,023.00.

7. **Overwrite `LOB Code`.** Build it from `Insurance Program` (not case-sensitive) and
   `Excess Layer`:

   | `Insurance Program` | program part |
   |---|---|
   | `Large Market` | `Large Market` |
   | `Middle Market Program` | `Middle Market` |
   | `SMB Program` | `SME` |
   | `US Cyber MPL SME` | `Cyber Liability` |
   | `US Cyber MPL Excess SME` | `Cyber Liability` |
   | `US Cyber MPL Excess MM` | `Middle Market` |

   `Excess Layer` 0 → `Primary`; anything else → `Excess`. The code is
   `Coalition-<program part> <Primary/Excess>`, for example `Coalition-SME Primary` or
   `Coalition-Middle Market Excess`. Any other program gets `ERROR`. October 2026 had
   `Coalition-SME Primary` (6,454), `Coalition-SME Excess` (146), `Coalition-Middle Market Primary`
   (83), `Coalition-Middle Market Excess` (69), `Coalition-Large Market Primary` (10),
   `Coalition-Cyber Liability Primary` (8) and `Coalition-Large Market Excess` (8).

8. **Clean the 44 limit columns, and add a `Fortegra` copy of each.** The columns:

   ```
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Breach Response Costs,
   Crisis Management and Public Relationship, Ransomware and Cyber Extortion,
   Business Interruption And Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
   Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
   Court Attendance Sublimit, Criminal Reward Sublimit, Funds Transfer Liability Sublimit,
   Invoice Manipulation Sublimit, Phishing/Impersonation Repair,
   Proof of Loss Preparation Expenses Sublimit, Reputational Harm Loss, Total Limit,
   Fortegra Limit of Liability, SIR, Breach Response Separate Limit, DBI Security Failure,
   DBI Voluntary Shutdown, DBI Systems Failure, Contingent Business Interruption (CBI),
   CBI Security Failure, CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
   CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy, Per Event Limit,
   Data Recovery and Computer Replacement Costs
   ```

   The first 29 come from the export. The last 15 (from `Breach Response Separate Limit` on) come
   from the STM Limits Report (step 1). `MPL Sublimit` isn't on the list (step 6a), and neither is
   `Non-IT Vendor CBI`.

   On each one, **in place** (these stay the 100% limits):

   1. Empty / blank cells become `0`.
   2. Strip out `$` signs and thousands commas. Text values of `none`, `no` or `-` become `0`.
   3. Take the **absolute value** and drop any decimals (cut them off, don't round), so `10000.0`
      becomes `10000`.
   4. **Sign alignment.** Give the cell the same sign as that row's `Total Bound Premium`: negative
      when the premium is negative, positive otherwise (a premium of exactly 0 counts as positive).

   Then add a **new column** `Fortegra <limit name>` = the cleaned 100% value × `Fortegra %` read
   as a decimal. Add them at the far right, after `Fortegra Net Cyber Premium`, in the list order
   above. **Skip `Fortegra Limit of Liability`** (it would be `Fortegra Fortegra Limit of
   Liability`; the script drops it), so that's 43 new columns, ending with `Fortegra Data Recovery
   and Computer Replacement Costs`. Don't round them (a 1,000,000 limit at 35.0% is 350,000).

   Examples from October 2026:

   - Internal ID 9943036 (positive premium): `Network and Information Security` 1,000,000 stays
     1,000,000; `Fortegra Network and Information Security` is 350,000.
   - Internal ID 10192078 (`Cancellation - Pro-Rated`, −$1,032.00, 35.0%):
     `Data Recovery and Computer Replacement Costs` −2,000,000 stays −2,000,000;
     `Fortegra Data Recovery and Computer Replacement Costs` is −700,000.
   - A policy with no Data Recovery value on the STM Limits Report goes out as `0` and `0` (872
     October rows).

   The 2 October rows with blank `Total Limit`, `Fortegra Limit of Liability` and `SIR` went out as
   `0`.

9. **Apply the Master File filter.** Keep only the rows whose `Internal ID` passes the Master gate
   in the Reports section. October 2026: 6,778 of 288,177 rows.

10. **Save as Excel** (`.xlsx`), no index / row-number column, under the file name in the Overview.
    Column order: the 96 export columns in export order (with `MPL Total Limit 100%` where
    `MPL Sublimit` was), then the 21 Surplus 3.0 columns (step 1), then the 9 MPL / Cyber columns
    (step 6), then the 43 `Fortegra <limit>` columns (step 8). 169 in all.

## By-hand steps on the sent copy

The script stops at step 10. The copy in the Day 10 folder
(`2026-10/Day 10/FortegraAccountCurrent - October - 2026.10.xlsx`) has two edits on top of the
script's file. Everything else is identical. September 2026 had the same two edits.

11. **Fill `Non-IT Vendor CBI` blanks with `0`.** The script doesn't clean this column, and the STM
    Limits Report has it blank on most rows. In October 2026, 6,721 of 6,778 cells were blank and
    were set to `0` on the sent copy. (The other 57 come across as `0` already.)

12. **Enter the MPL premium where the MPL report shows $0.00.** Find the rows where
    `MPL Total Limit 100%` isn't 0 but `Total MPL Premium` came out 0. In October 2026 that was five
    `US Cyber MPL SME` issuances (Internal IDs 10524625, 10574242, 10750451, 10776654, 10807654).
    On each:

    1. Type the policy's MPL premium (100%) into `Total MPL Premium`. **Where these figures come from
       isn't recorded in the code or the run inputs.** The MPL - Premium Breakdown report had
       `$0.00` for all five.
    2. Redo steps 6e-6j for that row, **rounding each result to 2 decimals** before using it in the
       next one:
       `Fortegra Bound MPL Premium` = `Total MPL Premium` × `Fortegra %`;
       `Fortegra Net MPL Premium` = that × (1 − `Coalition Commission%`);
       `Total Cyber Premium` = `Total Bound Premium` − `Total MPL Premium`;
       `Fortegra Bound Cyber Premium Less TRIA` = `Total Cyber Premium` × `Fortegra %` −
       `Fortegra TRIA Premium`; `Fortegra Net Cyber Premium` as in step 6j.

    `Fortegra Bound Premium`, `Fortegra Net Premium` and `Coalition Commission $` don't change.

    For example, Internal ID 10524625 (22,509.00 at 35.0%, 32.0% commission) was given a
    `Total MPL Premium` of 2,934.981. Then `Fortegra Bound MPL Premium` is 1,027.24,
    `Fortegra Net MPL Premium` 698.52, `Total Cyber Premium` 19,574.02,
    `Fortegra Bound Cyber Premium Less TRIA` 6,850.91 and `Fortegra Net Cyber Premium` 4,658.62.

    > Note: on the October sent copy, `Fortegra %` on those five rows ended up as a number (`0.35`)
    > instead of the text `35.0%`. That's a side effect of editing the row. Keep it as `35.0%`.

In September 2026 the sent copy also had `Policy Effective Date` turned into real dates on every row,
and `Run-Off` / `Anyone Claim (Unlimited Reinstatements)` set to `No` on two rows where the STM
Limits Report had them blank. Neither was repeated in October, so don't do them.

## Optional sanity checks

The otc script doesn't validate this file. The finance-tools Fortegra validation does, and these
held on every row of the October 2026 file. Read the `%` text as a decimal and allow $0.02 on each:

- `Fortegra Bound Premium` = `Total Bound Premium` × `Fortegra %`
- `Fortegra Net Premium` = `Fortegra Bound Premium` × (1 − `Coalition Commission%`)
- `Coalition Commission $` = `Fortegra Bound Premium` × `Coalition Commission%`
- `Fortegra Bound Premium`, `Fortegra Net Premium`, `Fortegra Bound Premium Less TRIA`,
  `Coalition Commission $`, `Fortegra Bound Cyber Premium Less TRIA` and `Fortegra Net Cyber
  Premium` are never blank, and `Surplus 3.0` is always `Yes` or `No`.
- `Coalition Commission%` matches the
  [OTC Commission Rate sheet](https://docs.google.com/spreadsheets/d/1yHG90_XFwbneIrGhwgpDMNjelcn2BK90j36lu5BEijo/edit?gid=1587427731#gid=1587427731):
  **30.0%** for policies effective before 1/1/2025, **32.0%** from 1/1/2025. October 2026 had one
  `30.0%` row and 6,777 at `32.0%`, all matching.

These columns come from NetSuite; you don't build them. On rows with no MPL premium, `Fortegra Net
Cyber Premium` also equals `Fortegra Net Premium`.

# Renames and Deletions

## Renames

- `MPL Sublimit` → `MPL Total Limit 100%` (step 6a). That's the only one.

Earlier versions of this page renamed `SIR / Attachment Point` to `SIR` and the `Run-Off` columns to
`Run Off [Y/N]` / `Run Off Start Date` / `Run Off End Date`. The export already calls it `SIR`, and
the script keeps `Run-Off`, `Run-Off Start Date` and `Run-Off End Date` as they are.

## Deletions

- No columns are deleted. (`Fortegra Fortegra Limit of Liability` is never kept; see step 8.)
- Rows: everything the Master gate filters out (step 9).

Earlier versions of this page deleted `Quote Coalition Policy Number`, `Internal ID.1` and
`Reputational Harm Loss.1`. None of them is in the Fortegra file.

## Output

```
FortegraAccountCurrent - <Month> - <YYYY>.<MM>.xlsx     <- 169 columns
```

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv` to
Downloads. Its `Fortegra` column holds the sum of `Fortegra Bound Premium` (first row) and the
count of `Internal ID` (second row) for this file. For October 2026 that was **13,967,100.33** and
**6,778** (`Day 10 Control - 2026-11-06.csv`). September 2026 was 13,228,396.97 and 6,244.

- The by-hand edits (steps 11-12) don't move either figure.
- The control file is written at the very end of the route. If a later carrier fails, no new
  control file is written, and an older one from the same day may be left in place. In that case,
  total `Fortegra Bound Premium` and count `Internal ID` on your file yourself.
- Only flag a premium variance greater than **$0.05**.

**The single-carrier route.** `/bdx/fortegra/us` builds the same file from the Master File chosen
with `/bdx/select/master` (a POST that uploads the Master File name). It names the month **without** a leading zero, so a September build
there writes `FortegraAccountCurrent - September - 2026.9.xlsx`. Rename it to `2026.09` if you use
it.

# Current Pending / Known Gaps

- **MPL premium for new MPL policies.** In both September and October 2026 every MPL policy in the
  file showed `$0.00` on the MPL - Premium Breakdown report, so the script put the whole premium in
  cyber and the MPL figures were typed in by hand (step 12). Where those figures come from should be
  written down, or the report fixed so the script picks them up.
- **`Non-IT Vendor CBI`.** The script brings it across but doesn't clean it, so it goes out mostly
  blank unless step 11 is done.
- **`DELETED` IDs in the `C-XXXX` format** get the wrong pieces removed (step 5).
- **`MPL Total Limit 100%`** isn't cleaned or sign-aligned like the other limits, and it decides the
  sign of `Total MPL Premium` (step 6d). A reversal whose MPL limit came in positive would get a
  positive MPL premium.


# Running it in pipeui

Report in pipeui: **`Fortegra AC`** (Day 10), built from otc's `FortegraBDX` on 2026-12-09.
Set it up once with `uv run finance-tools allianz-intl-bdx setup --country fortegra` (re-runnable; it
only changes what's missing). Each month: download the exports into Downloads (pipeui's watch folder
loads them), load the month's Cyber Masterfile (the `Master` report), then **Data → Fortegra AC → Outputs → Build output files**.
`uv run finance-tools allianz-intl-bdx check --month <YYYY-MM> --country fortegra` builds the same files
and diffs them with what was sent.

**Inputs:** the NetSuite export (search 6282, ~290k rows), the Master's **transformed** output
(`Master *`, on `Internal ID`), STM Limits (`Lim *`, on `Internal ID`) and `MPL - Premium Breakdown`
(look 3551, `MPL *`, on `Coalition Policy Number`). The export is too big for a Python step in
pipeui's 30-second limit, so a SQL filter (`Master Fortegra Quota Share` > 0) cuts it to the month
first.

**Steps** (function set `Fortegra US BDX`): `fortegra_master_gate` (US subsidiary; drops the `Master *`
columns) → `fortegra_premiums` (binder edits, soft deletes → Endorsement, DELETED IDs lose their UUID,
MPL / Cyber split and net premiums, LOB Code, limits plus `Fortegra <limit>` × share) →
`carrier_ac_formats`.

**Outputs:** `FortegraAccountCurrent - <Month> - <YYYY>.<MM>.xlsx` (169 columns) and
`Fortegra US Control - <YYYY-MM>.csv`.

> **Parity.** October 2026: every cell of 6,778 rows × 169 columns matches otc. The send differs on
> 5 MPL premiums typed in by hand. November 2026: 5,848 rows match. 6 MPL premiums differ: the send
> used a hand MPL pull, and MPL - Premium Breakdown had no premium for those policies.
> - otc dropped a DELETED ID's pieces by position, which cut the policy number of a
>   `C-…-CEPSME-2026-DELETED-<uuid>-…` ID. pipeui drops only the UUID, as the November send did.
> - A policy listed twice in MPL - Premium Breakdown gets no MPL premium. otc takes its last row.
