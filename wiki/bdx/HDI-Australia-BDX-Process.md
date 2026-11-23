# HDI Australia BDX Process

# Overview

HDI, Australia book, reported under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`. This is a **Day 10** monthly
deliverable, and it goes out as **two** Excel files, built from two different Netsuite pulls:

```
HDIAUSAccountCurrent - <Month> <YYYY>.xlsx            <- AUS format
HDIAUSCanadaFormatAccountCurrent - <YYYY>.<MM>.xlsx   <- the same book, in the HDI Canada layout
```

Both take their month from **today minus 15 days**, not from today, but they write it differently.
If you build on 2026-11-10, that lands on 2026-10-26, so the files are
`HDIAUSAccountCurrent - October 2026.xlsx` and `HDIAUSCanadaFormatAccountCurrent - 2026.10.xlsx`.
Save both without a row-number / index column.

- **AUS format** — built from its own saved search (`HDIAUSAccountCurrentResults`). It has the
  Australian premium layout: GST, stamp duty, and premium split by state. Covered in Part A.
- **Canada format** — the Australia rows of the **HDI Canada** pull (`HDICanadaResults`). That
  search holds both books. Rows where `Market` is `AUSTRALIA` come here, and everything else is the
  HDI Canada file (see `HDI-BDX-Process.md`). It is formatted exactly the way the HDI Canada file
  is. Covered in Part B.

**Quota share — read this before you touch a limit.** The HDI saved searches **already apply the
HDI quota share** to the limits and coverages. Do **not** multiply any limit, coverage,
`Sum Insured / Policy Limits` or `Excess` by the quota share again. The script only cleans,
zero-fills and signs them.

The one place a quota share *is* applied is the AUS format's **state stamp duty and state GWP
columns** (Part A step 7). Those are premium / tax columns, not limits, and they are handled separately.
Don't mix the two up.

**What changed recently.** Both files now run inside the Day 10 route. The AUS format file was a
standalone script before. Its Master File filter now uses the **Coalition AUS** subsidiary (it used
to filter on the Canada subsidiary). The script now also **stops** when `Stamp Duty Total` comes
out of Netsuite as text (Part A step 5), instead of writing a broken `Gross Premium Amount`.

> Note: a pipeui version of both files is being built in finance-tools. It is not committed yet,
> and it writes `Coalition - HDI Australia - <Month> <YYYY> BDX Report.csv` and
> `Coalition - HDI Australia (Canada Format) - <Month> <YYYY> BDX Report.csv`. This page documents
> the otc Day 10 build.

# Reports

## Netsuite

- **[HDI Australia Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?scrollid=10442&searchid=10442&refresh=&whence=)**
  (saved search 10442, exports as `HDIAUSAccountCurrentResults<N>.csv`) — the spine of the **AUS
  format** file. Its column order becomes the delivered column order (minus `HDI Quota Share`,
  which is deleted in Part A step 8). Columns the build touches:

  ```
  Transaction Type, Annual Gross Written Premium, Base Premium Amount, Stamp Duty Total,
  Annual GST, Premium GST, Gross Premium Amount, HDI Quota Share,
  Australia NSW SD, Australia QLD SD, Australia ACT SD, Australia VIC SD, Australia NT SD,
  Australia SA SD, Australia WA SD, Australia TAS SD, Australia Overseas SD,
  GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
  GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium
  ```

  `HDI Quota Share` arrives as a decimal (`0.25`), not a percentage.

- **[HDI Canada Results](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=7943&whence=)**
  (saved search 7943, exports as `HDICanadaResults<N>.csv`) — the spine of the **Canada format**
  file. Keep only the rows where `Market` is `AUSTRALIA` (Part B step 1). This is the **same export** the
  HDI Canada file uses, so you pull it once and split it.

  `Internal ID` is exported twice. The second copy is `Internal ID.1`, and it gets deleted (Part B step 3).

There are **no lookups** on either file — no Looker reports and no STM Limits Report. The only other
source is the Master File, and that is a row filter, not a lookup.

## Master File

- **Master File** for the reporting month — the `Master` tab of the Cyber MasterFile workbook in
  that month's Account Current folder (e.g. `2026-10`). If that month's folder does not have it, the
  script falls back to the previous month's folder.

  **Both** files use the same filter, and it is the **last** thing you do (Part A step 9 and Part B step 5). On the
  Master tab, keep only the rows where **both**:

  - `HDI Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`

  For "the row's subsidiary", use `Policy Subsidiary`. Where `Policy Subsidiary` is blank or `0`,
  use `Subsidiary [Agency Customer]` from the same row instead. (If the Master tab only has one of
  the two columns, use that one.)

  Take the `Internal ID` values off those rows, and keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

## Part A — AUS format (`HDIAUSAccountCurrent`)

Work on the `HDIAUSAccountCurrentResults` export, in this order.

1. **`Transaction Type` — the soft delete pass.** This export has no `Transaction Description`
    column. Here `Transaction Type` holds the description, and the sign comes from
    **`Annual Gross Written Premium`**, not `Total Bound Premium`. Only cells that read literally
    `soft delete` change:

    - `Annual Gross Written Premium` is **negative** → `Cancellation - Flat`
    - anything else (positive, or exactly 0) → `Endorsement`

    Everything else (`Issuance`, `Endorsement`, `Cancellation - Flat`,
    `Cancellation - Pro-Rated`, `Reinstatement`) is left alone.

2. **Limits — nothing to do on this export.** The script runs its limit cleanup only on columns
    with names like `Aggregate Total Limit` or `Network and Information Security`, and none of those
    are on the AUS format export. `Sum Insured / Policy Limits` and `Excess` are not in its list.
    Leave them exactly as Netsuite sends them, and **do not** multiply them by the quota share.

3. **`Annual GST`** = `Annual Gross Written Premium` × 10%, rounded to 2 decimals. This
    overwrites whatever Netsuite put in the column.

4. **`Premium GST`** = `Base Premium Amount` × 10%, rounded to 2 decimals. This also overwrites.

5. **Check `Stamp Duty Total` is a number on every row.** If any filled cell is not a number — the
    November 2026 export had `ERROR: Invalid Expression` in every row — **stop**. The script stops
    here too, and tells you to fix the formula in Netsuite saved search 10442 and re-export. Do not
    type stamp duty in by hand. Blank cells are not an error at this step.

6. **`Gross Premium Amount`** = `Base Premium Amount` + `Premium GST` (from step 4) +
    `Stamp Duty Total`, rounded to 2 decimals. **Then** round `Stamp Duty Total` itself to
    2 decimals. Do it in that order, because the gross uses the unrounded stamp duty. For example,
    base 363.00, GST 36.30 and stamp duty 34.104 give a gross of 433.40, and the stamp duty then
    shows as 34.10.

7. **The 18 state columns: sign them, then take HDI's share.** These are premium / tax columns,
    not limits:

    ```
    Australia NSW SD, Australia QLD SD, Australia ACT SD, Australia VIC SD, Australia NT SD,
    Australia SA SD, Australia WA SD, Australia TAS SD, Australia Overseas SD,
    GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
    GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium
    ```

    On each one:

    1. Blank cells become `0`. Strip out `$` signs and commas. Keep the decimals.
    2. Take the absolute value, and make it negative when that row's
       `Annual Gross Written Premium` is negative.
    3. Multiply by that row's `HDI Quota Share` (as a decimal, e.g. `0.25`).
    4. Round to 2 decimals.

    For example, `GWP NSW Premium` of 435.60 on a 0.25 share becomes 108.90. A row with
    `Annual Gross Written Premium` of -200 and `Australia VIC SD` of 8, on the same 0.25 share,
    becomes -2.00.

    This is the **only** quota share multiplication on either HDI Australia file.

8. **Delete `HDI Quota Share`.** It is used in Part A step 7 and then dropped. It does not go out.

9. **Apply the Master File filter** (see Reports). Last step, after all the formatting.

10. **Save as Excel** (`.xlsx`), no index column, as `HDIAUSAccountCurrent - <Month> <YYYY>.xlsx`.

## Part B — Canada format (`HDIAUSCanadaFormatAccountCurrent`)

Work on the `HDICanadaResults` export, in this order. Steps 2-4 are exactly the HDI Canada
formatting.

1. **Keep the Australia rows.** Keep only the rows where `Market` is exactly `AUSTRALIA`. The match
    is exact and case-sensitive. The values you will see in this column are `CANADA`, `AUSTRALIA`
    and `EXCESS`. `CANADA`, `EXCESS` and blanks all belong to the HDI Canada file, not here.

2. **`Transaction Description` — the soft delete pass.** Only cells that read literally
    `soft delete` change:

    - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
    - anything else (positive, or exactly 0) → `Endorsement`

3. **Delete `Internal ID.1`** (the duplicate `Internal ID`).

4. **Clean the limit columns — no quota share.** These are the limit columns on the export that
    the script cleans:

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

    On each one:

    1. Empty / blank cells become `0`.
    2. Strip out `$` signs and thousands commas. Text `none` and `no` become `0`.
    3. Convert to a whole number, no decimals — `10000.0` becomes `10000`.
    4. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
       `Total Bound Premium` — negative premium, negative limit; otherwise positive.

    **Do not multiply by `HDI Quota Share %`.** The saved search has already done it. The last 13
    (from `Data Recovery and Computer Replacement Costs` down) are the Surplus 3.0 coverages. They
    used to go out blank, and now they get this same cleanup.

5. **Apply the Master File filter** (see Reports). Last step, after all the formatting.

6. **Save as Excel** (`.xlsx`), no index column, as
    `HDIAUSCanadaFormatAccountCurrent - <YYYY>.<MM>.xlsx`.

# Renames and Deletions

## Renames

There are **no renames** on either file. Columns go out under the Netsuite names, in the Netsuite
order.

## Deletions

- AUS format: `HDI Quota Share` (Part A step 8).
- Canada format: `Internal ID.1` (Part B step 3), and every row whose `Market` is not `AUSTRALIA`
  (Part B step 1).
- Both: the rows dropped by the Master File filter.

## Output

Two files, Excel, no index column. The month comes from today minus 15 days.

```
HDIAUSAccountCurrent - <Month> <YYYY>.xlsx            <- e.g. HDIAUSAccountCurrent - October 2026.xlsx
HDIAUSCanadaFormatAccountCurrent - <YYYY>.<MM>.xlsx   <- e.g. HDIAUSCanadaFormatAccountCurrent - 2026.10.xlsx
```

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv`, which
has a column for each file:

- `HDI AUS` — the AUS format file: sum of `Base Premium Amount` and count of `Internal ID`.
- `HDI - AUS` — the Canada format file: sum of `HDI Bound Premium` and count of `Internal ID`.

The two names are almost the same, so read the header carefully. Only flag a premium variance greater than **$0.05**; anything smaller is rounding.

**If the AUS format file is skipped.** If the AUS format build fails (the `Stamp Duty Total` check
in Part A step 5 is the usual cause), the Day 10 route prints `Skipped HDI AUS: <reason>`, leaves the `HDI AUS`
control column blank, and carries on. The Canada format file is not protected that way: if it fails,
the Day 10 run stops there.
