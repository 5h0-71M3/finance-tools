# Aspen BDX Process

# Overview

Aspen, US entity (**Coalition, Inc**). This is a **Day 10** monthly deliverable: one Excel file.

```
AspenAccountCurrent (v2) - YYYY.MM.xlsx
```

The year and month in the filename come from **today minus 15 days**, not from today. If you build
on 2026-11-09, that lands on 2026-10-25, so the file is `AspenAccountCurrent (v2) - 2026.10.xlsx`.
Save it without a row-number / index column.

**Which Aspen build this page covers.** There are two Aspen builds in the script, and both still
run:

- **Aspen V2 ("balance" file)** — the one on this page. It has its own run, separate from the rest of
  Day 10 (the Day 10 notes say "Aspen has their own ROUTE TO PROCESS FROM"), and it writes the
  `(v2)` file above plus its own control file. This is the build that has been kept up to date: the
  Surplus 3.0 limits and the `Data Recovery and Computer Replacement Costs` limit were tied to it in
  October 2026.
- **Aspen V1** — still runs inside the standard Day 10 run and writes
  `AspenAccountCurrent - YYYY.MM.xlsx` (no `(v2)`). It is a much simpler file. See
  "The V1 file" at the end of this page.

> Note: the code runs both and does not say which file is sent to Aspen. Everything about the V2
> run (its own route, the extra reports it needs, the recent limit work) says V2 is the live one.
> Confirm with the team before you send V1.

**What makes V2 different.** Aspen gets **limit balances**, not the limit on each transaction. The
script builds a running total of the limits for each policy, transaction by transaction, out of the
NetSuite STM transaction report, and writes those running totals over the limits on the Account
Current file. Steps 1-10 build those running totals; steps 11-25 are the normal BDX formatting.

That running total is taken **twice** (step 8). That is what the script delivers, so it is what
your file has to say — read step 8 before you start.

# Reports

## Netsuite

- **[Aspen Account Current Balance Update](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=9625&whence=)**
  (saved search 9625, exports as `AspenAccountCurrentBalanceUpdateResults`) — the spine of the file.
  Every other report gets looked up onto it, and it supplies every column on the delivered file
  except the ones listed in steps 11, 14, 18 and 19. Two things to know about the raw export:
  **`Internal ID` is exported twice** (columns 1 and 4), and so is **`Reputational Harm Loss`**.
  Use the first copy of each; the second copies are not delivered.

- **STM transaction report** (exports as
  `DataQualityDailyTransactionCheckAllTransactionsSTMResults`) — every transaction on every policy,
  inception to date. This is what the limit balances are built from (steps 1-10). Columns used:

  ```
  Internal ID, --Coalition Policy Number--, -------------Transaction ID-------------,
  Description, Module, Endorsement Number, Binder Edit, Binder Edit/Soft Delete Complete,
  Soft Delete, Extended Reporting Period, Aspen Quota Share, Tria Accepted (Yes / No),
  and the limit columns listed in step 5
  ```

  Some headers appear **twice** in this export (`Endorsement Number`, `Carrier Policy Number Module`,
  `Enhanced Privacy`). Use the first copy of each.

  Note that the policy number and transaction ID headers really are written with the runs of dashes
  (`--Coalition Policy Number--`, `-------------Transaction ID-------------`).

  > Note: no saved-search link for this report is recorded in the code.

- **STM Limits Report** (exports as `DataQualityLimitsSTMResults`) — looked up onto the STM
  transaction report (step 4). For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column
  is **`Internal ID`** on both sides.

  Only bring across the columns the transaction report **does not already have**. Where both reports
  have a column (the limit columns, `Surplus 3.0`, `Binder Edit`, `SIR` and so on), the transaction
  report's value is the one that is used. In practice the two columns that matter from this report
  are:

  - **`Total Bound Premium`** — the transaction report only has `TBP`. The limit signs in step 5
    follow *this* column, the Limits Report's `Total Bound Premium`.
  - **`Data Recovery and Computer Replacement Costs`** — the transaction report does not carry it
    at all; this report is its only source.

  > Note: no saved-search link for this report is recorded in the code.

## Looker Reports

- **[Endorsement Report](https://thecoalitionworkshop.looker.com/looks/3073)** (look 3073; exports
  as `Endorsements <date>`) — supplies `Package Keys`, `Endorsement Created At Date` and the
  delivered `Transaction ID`. For the lookup, go from the Account Current report's
  **`Endorsement UUID (endts only)`** against the endorsement report's **`Endorsement Uuid`**. The
  key names are different on the two sides.

  `Package Keys` is **not** a column in this export — you build it yourself out of the `Config`
  column before you do the lookup (step 15).

  Watch for duplicates: if an `Endorsement Uuid` appears more than once in the export, the lookup
  will duplicate the Account Current row and inflate both premium and policy counts. Check for
  duplicate UUIDs before you do the lookup.

  Make sure you have the plain `Endorsements` export, not `Endorsements Type` — they are different
  looks with similar names.

- **[Breach Response Report](https://thecoalitionworkshop.looker.com/looks/4252?toggle=det,fil)**
  (look 4252; exports as `Breach Response <date>`) — used for `Has Breach Response`. Columns used:
  `Quote Coalition Policy Number` and `Endorsement Label`. For the lookup, go from the Account
  Current report's **`Coalition Policy Number`** against the breach report's
  **`Quote Coalition Policy Number`**. The same duplicate warning applies: a policy number that
  appears twice in this export duplicates the row.

- **[Endorsements Type](https://thecoalitionworkshop.looker.com/looks/4970)** (look 4970; exports
  as `Endorsements Type <date>`) — the script will not run without it, but **nothing from it reaches
  the delivered file**. It is joined onto the transaction report by policy number and then dropped.
  Working by hand, you can skip it.

## Reports the script loads but does not use

The script opens these two files and stops if they are missing, but no value from either one ends
up in the file. Working by hand, you can skip both.

- **`Aspen Endorsement Limit Changes`** (Looker).
- **`All Master Log - Not Reported`** — the masters report run out of finance-tools. The code that
  used it to correct transaction descriptions is switched off.

## Master File

- **Master File** for the reporting month — the `master` tab of the MasterFile workbook in that
  month's Account Current folder (e.g. `2026-10`). If that folder has no Master File, the script
  uses the month before.

  This is **not** a column lookup. It is a **row filter that you apply last** (step 24). On the
  Master tab, keep only the rows where **both**:

  - `Aspen Quota Share` is greater than 0, **and**
  - the row's subsidiary is `ProForma : GAAP : MGA Consolidation : Coalition, Inc`

  For the subsidiary, read **`Policy Subsidiary`**. Where `Policy Subsidiary` is blank or `0`, use
  `Subsidiary [Agency Customer]` from the same row instead. (If the Master tab only has one of the
  two columns, use that one.)

  Take the `Internal ID` values off those rows, and then keep only the BDX rows whose
  `Internal ID` appears in that list.

# Formatting

## Part 1 — build the limit balances (on the STM transaction report)

Do steps 1-10 on the STM transaction report, not on the Account Current file.

1. **Add the sort helper columns.** The running totals only work if each policy's transactions are
   in the right order, so the order has to be rebuilt exactly. For every row, work these out from
   the `-------------Transaction ID-------------` (call it the transaction ID):

   - **Policy Index** and **Mod Index.** Split the transaction ID on `-` and keep only the segments
     that are all digits. Take the **last** of those. Policy Index is its **first** digit, Mod Index
     is its **last** digit. For `CCP1007056-08-CA-1001-E` the all-digit segments are `08` and
     `1001`, so Policy Index is `1` and Mod Index is `1`. For `CCP1007056-08-CA-1000-RN` they are
     `1` and `0`. If there is no all-digit segment, both are `1`.
   - **Binder Edit Weight.** Look at the last `-` segment of the transaction ID.
     - `Binder Edit/Soft Delete Complete` = `Yes` **and** `Binder Edit` = `Yes`, and the segment ends
       in `BE` followed by an **odd** digit (`BE1`, `BE3`...) → `0.01`
     - `Binder Edit/Soft Delete Complete` = `Yes` **and** `Binder Edit` is not `Yes` → `0.02`
     - anything else → `0`
   - **Soft Delete Weight.** `0.03` when `Soft Delete` = `Yes` **and** the last segment is exactly
     `RND`, `ND`, `SD` or `ED` (any case). Otherwise `0`.
   - **Description Weight**, off `Description`: `Issuance` 0, `Endorsement` 1,
     `Cancellation - Flat` 2, `Cancellation - Pro-Rated` 2, `Reinstatement` 3, `soft delete` 0.03,
     anything else 0. **Except** on rows whose last segment is `RND`, `ND`, `SD` or `ED` — use the
     description being deleted instead: `RND` → `Reinstatement` (3), `ND` → `Issuance` (0),
     `ED` → `Endorsement` (1), `SD` → 0.
   - **Weight Index** = Binder Edit Weight + Soft Delete Weight + Description Weight +
     (`Endorsement Number` ÷ 100) + (Mod Index ÷ 10). Treat a blank `Endorsement Number` as 0.

2. **Sort.** Fill blank `Module` and blank `Endorsement Number` with 0, then sort ascending on, in
   this order: `--Coalition Policy Number--`, `Module`, Policy Index, `Endorsement Number`,
   Weight Index, Mod Index.

3. **Endorsements Type — no action.** The script joins it here and drops it again (see Reports).

4. **Look up the STM Limits Report** on `Internal ID`, bringing across only the columns the
   transaction report does not already have — in particular `Total Bound Premium` and
   `Data Recovery and Computer Replacement Costs`. A transaction with no row in the Limits Report
   comes across blank.

5. **Clean the 42 limit columns, then multiply by the Aspen quota share.**

   ```
   Aggregate Total Limit, SIR, Network and Information Security, Breach Response,
   Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments,
   Breach Response Costs, Crisis Management and Public Relationship,
   Business Interruption And Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - First Party, BI/PD - Third Party, Pollution,
   Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
   Reputational Harm Loss, MPL Sublimit, Invoice Manipulation Sublimit,
   Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit,
   Proof of Loss Preparation Expenses, Breach Response Separate Limit, DBI Security Failure,
   DBI Voluntary Shutdown, DBI Systems Failure, Contingent Business Interruption (CBI),
   CBI Security Failure, CBI System Failure, CBI Voluntary Shutdown,
   CBI Non IT Security Failure, CBI Non IT System Failure, Missed Bid, Corrective Action Plan,
   Enhanced Privacy, Per Event Limit, Data Recovery and Computer Replacement Costs
   ```

   On each one:

   1. Empty / blank cells become `0`.
   2. Strip out spaces, `$` signs, thousands commas and underscores. Anything that is still not a
      number becomes `0`.
   3. Convert to a whole number by **dropping** the decimals (not rounding).
   4. **Sign alignment.** Take the absolute value, then make it negative when the row's
      `Total Bound Premium` (the one from the Limits Report, step 4) is negative. Zero, positive or
      blank premium → positive.
   5. Multiply by `Aspen Quota Share`. In this export it is already a decimal (`.1` for 10%) — do
      not divide by 100. A blank quota share counts as 0.

   So a 1,000,000 aggregate limit on a 10% policy becomes 100,000 here.

   `Cyber Extortion` and `Phishing Sublimit` are **not** in this list. The transaction report calls
   those coverages `Ransomware and Cyber Extortion` and `Phishing/Impersonation Repair`, and the
   script never maps them across — see step 11.

6. **`Tria Accepted (Yes / No)` → 1 / 0.** `yes` (any case) is 1, anything else is 0.

7. **First running total.** For each policy (`--Coalition Policy Number--`), going down the sorted
   order, replace each of the 42 limit columns and the TRIA 1/0 column with the running total of
   that column up to and including the current row.

8. **Second running total — the double count.** Now keep only the rows where `Aspen Quota Share` is
   greater than 0. On those rows, take a running total per policy **again**, this time of the step 7
   results, on **41** of the columns: every limit column **except**
   `Data Recovery and Computer Replacement Costs`. The TRIA column is not re-totalled either.

   Worked through on a real policy at 10%, with a 1,000,000 aggregate limit on the issuance and
   an endorsement that changes no limits:

   | | Raw `Aggregate Total Limit` | After step 5 | After step 7 | After step 8 (delivered) |
   |---|---|---|---|---|
   | Issuance | 1,000,000 | 100,000 | 100,000 | **100,000** |
   | Endorsement | 0 | 0 | 100,000 | **200,000** |

   And a policy that was issued and then cancelled:

   | | Raw `Aggregate Total Limit` | After step 5 | After step 7 | After step 8 (delivered) |
   |---|---|---|---|---|
   | Issuance | 1,000,000 | 100,000 | 100,000 | **100,000** |
   | Cancellation - Pro-Rated | -1,000,000 | -100,000 | 0 | **100,000** |

   So an endorsement goes out with double the issuance limits, and a cancellation goes out with the
   limits it cancelled, not 0. `SIR` behaves the same way (a 25,000 SIR at 10% shows 2,500 on the
   issuance and 5,000 on the next endorsement).

   `Data Recovery and Computer Replacement Costs` only gets the single running total from step 7.
   On the cancelled policy above, with a blank Data Recovery on the issuance and -1,000,000 on the
   cancellation, it goes out as 0 and **-100,000**.

   > Note: the second running total looks like a double count, but it is what the script does and
   > what Aspen has been receiving. Do not "fix" it by hand, or your file will not tie out.

9. **The ERP adjustment.** This only touches policies that end in an Extended Reporting Period
   after a cancellation. Using the sorted order from step 2, and **ignoring rows where
   `Binder Edit` is not `No`**, look at each policy's list of transactions:

   - the **last** transaction has `Extended Reporting Period` = `Yes`, **and**
   - the **second-to-last** transaction's `Description` is `Cancellation - Flat` or
     `Cancellation - Pro-Rated`

   For those policies only, redo step 8 with that cancellation row's 41 limit values set to 0, and
   take the result **for the ERP row only**. The cancellation row itself keeps its step 8 values,
   and so does every other row on the policy. The effect is that the ERP row carries a limit balance
   as if the cancellation had not happened. `Data Recovery and Computer Replacement Costs` is not
   part of this adjustment.

10. **`Tria Accepted (Yes / No)` back to text.** Where the running TRIA total from step 7 is 0 the
    value is `No`; anything else is `Yes`. In other words, a transaction reads `Yes` if it or any
    earlier transaction on the policy had TRIA accepted.

## Part 2 — the Account Current file

11. **Write the balances over the Account Current file.** For every Account Current row whose
    `Internal ID` is in your step 8 rows (the Aspen-share rows), replace these columns with the
    balance values from Part 1:

    ```
    Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
    PCI Fines and Assessments, Breach Response, Breach Response Costs,
    Crisis Management and Public Relationship, Business Interruption And Extra Expense,
    Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
    BI/PD - First Party, Pollution, Systems Integrity Restoration, Computer Replacement,
    Technology E&O, Service Fraud, Reputational Harm Loss, Invoice Manipulation Sublimit,
    Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit,
    Proof of Loss Preparation Expenses, MPL Sublimit, Aggregate Total Limit,
    Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
    DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
    CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
    CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
    Per Event Limit, Data Recovery and Computer Replacement Costs, Tria Accepted (Yes / No)
    ```

    Then:

    - **`SIR / Attachment Point`** = the balance `SIR` from Part 1. An Account Current row that is
      not in Part 1 is left **blank** here.
    - **`Cyber Extortion` and `Phishing Sublimit` go out blank** on every row found in Part 1. The
      balance step never fills them (step 5), and the blank overwrites whatever the Account Current
      had. Leave them blank.
    - The Account Current export has no `Data Recovery and Computer Replacement Costs` column, so a
      row that is **not** in Part 1 gets `0` in it.
    - Every other column on a row that is not in Part 1 keeps its Account Current value, uncleaned.

    These columns always keep their Account Current values: `Total Limit`,
    `Aspen Limit of Liability`, `Enhanced Waiting Period (Y/N)`, `TCPA`, `Primary Insurance` and
    `Surplus 3.0`.

12. **Rename `Coalition Indicator Y/N` to `Excess Indicator`.** Keep the raw values for now — steps
    20 and 21 use them.

13. **`Transaction Type`.** Where `Renewal of Policy` is blank, the type is `New`. Where it is
    filled, the type is `Renewal`. This **overwrites** whatever Netsuite put in the column.

14. **`Transaction Description` — no relabelling.** Unlike most carrier files, V2 does **not** turn
    `soft delete` into `Endorsement` / `Cancellation - Flat`, and does not relabel binder edits. The
    descriptions go out exactly as the Account Current export has them, `soft delete` included.

15. **Build the four `Config` columns on the endorsement report.** Do this on the endorsement
    export, before the lookup. The `Config` cell is JSON. In this order, because the last two steps
    overwrite the first:

    1. `Package Keys` — if `package_keys` is present and has at least one entry, join those entries
       with `, `. If the `package_keys` key is present but empty, the value is the literal
       `endorsement_replacement`. If the key is absent entirely, leave it blank.
    2. `Coverage Instances Keys` — join the `changed_coverage_instances` entries with `, `, or blank
       if there are none.
    3. `ERP Keys` — TRUE if `erp` is present, otherwise FALSE.
    4. `Cancellation Keys` — TRUE if `cancellation_date` is present, otherwise FALSE.
    5. **Then** where `ERP Keys` is TRUE, append `, erp` to `Package Keys`.
    6. **Then** where `Cancellation Keys` is TRUE, overwrite `Package Keys` with exactly
       `cancellation`.

16. **Look up the endorsement report** on the key described in Reports
    (`Endorsement UUID (endts only)` against `Endorsement Uuid`). Bring across `Package Keys`,
    `Endorsement Created At Date` and `Transaction ID`.

    **The delivered `Transaction ID` is the endorsement report's, not the Account Current's.** Both
    reports have a `Transaction ID` column; the script keeps the Looker one under that name and
    throws the Account Current one away. So `Transaction ID` is blank on every row the endorsement
    lookup did not find — which is every issuance. That is expected.

17. **Drop the zero-premium endorsement replacements.** Remove rows where `Total Bound Premium` is
    exactly 0 **and** `Package Keys` reads exactly `endorsement_replacement`. It has to be that exact
    value — a row reading `endorsement_replacement, erp` stays.

18. **Premium columns.** On `Total Bound Premium`, `Aspen Bound Premium`,
    `Aspen $ Commission to Coalition`, `Aspen Net Premium`, `Total TRIA` and `Aspen TRIA`: blank
    becomes 0, then round to 2 decimals. Nothing else — no sign changes and no quota share
    multiplication on these.

19. **Dates.** Convert `Policy Effective Date`, `Policy Expiration Date`,
    `Transaction Effective Date`, `Transaction Effective (Bind) Date`, `Account Current Month End`,
    `Current Month End` and `Retroactive Short Date` to a plain date with **no time**. Netsuite
    exports these as e.g. `10-15-2026 1:00 pm` or `10/15/26`; both become the date October 15, 2026,
    with no time part. A value that is not in one of those shapes is left as it is.

20. **`Has Breach Response`.** Look up the Breach Response report (key in Reports). `Yes` when the
    breach report's `Endorsement Label` is exactly `Breach Response Separate Limit Endorsement`;
    otherwise — including when the policy is not in the report — `No`.

21. **`Insurance Program` and `Excess Indicator`.** Using the raw `Excess Indicator` values from
    step 12:

    - `Insurance Program`: where `Excess Indicator` is exactly 0, leave it. Otherwise put `Excess `
      in front of it — `SMB Program` becomes `Excess SMB Program`. One exception: that would make
      `Excess US Cyber MPL Excess MM`, which instead becomes `Excess US Cyber MPL SME`.
    - **Then** `Excess Indicator`: greater than 0 → `Yes`, otherwise `No`.

    Do `Insurance Program` first — once `Excess Indicator` is `Yes`/`No` you have lost the number.

22. **Put the columns in this exact order, and delete everything else.** This file has a fixed
    layout of 104 columns; any column not in this list is not delivered (that includes
    `Date Created`, `External ID`, `Endorsement UUID (endts only)` and the Account Current's own
    `Transaction ID`).

    ```
    Internal ID, Insured Name, Coalition Policy Number, Policy Effective Date,
    Policy Expiration Date, Transaction Effective Date, Transaction Type, Transaction Description,
    Transaction Effective (Bind) Date, Aggregate Total Limit, Total Limit, Aspen Quota Share %,
    Aspen Limit of Liability, SIR / Attachment Point, Total Bound Premium, Aspen Bound Premium,
    Coalition Commission %, Aspen $ Commission to Coalition, Aspen Net Premium, Total TRIA,
    Aspen TRIA, Tria Accepted (Yes / No), Broker, Broker Address, Broker City, Broker State,
    Broker Zip Code, Broker Reported License Number, Reported License Entity / Individual,
    Account Current Month End, Current Month End, Policy Status Indicator, Comments,
    Insured Address Line 1, Insured Address Line 2, Insured City, Insured State, Insured Zip Code,
    Revenue, Gross Profit / Net Revenue, Industry, GICS Code, Network and Information Security,
    Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments, Breach Response,
    Breach Response Costs, Crisis Management and Public Relationship, Cyber Extortion,
    Business Interruption And Extra Expense, Enhanced Waiting Period (Y/N),
    Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
    BI/PD - First Party, Pollution, Systems Integrity Restoration, Computer Replacement,
    Technology E&O, Service Fraud, TCPA, Primary Insurance, Reputational Harm Loss, MPL Sublimit,
    Insurance Program, Market, Retroactive Date, NJ Transaction Number, Renewal of Policy, Currency,
    Retroactive Short Date, Extended Reporting Period, ERP Tail Date, Country,
    Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit, Phishing Sublimit,
    Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Binder Edit,
    Endorsement Created At Date, Transaction ID, Package Keys, Has Breach Response,
    Court Attendance Sublimit, Excess Indicator, Surplus 3.0, Breach Response Separate Limit,
    DBI Security Failure, DBI Voluntary Shutdown, DBI Systems Failure,
    Contingent Business Interruption (CBI), CBI Security Failure, CBI System Failure,
    CBI Voluntary Shutdown, CBI Non IT Security Failure, CBI Non IT System Failure, Missed Bid,
    Corrective Action Plan, Enhanced Privacy, Per Event Limit,
    Data Recovery and Computer Replacement Costs
    ```

23. **No other formatting.** Zip codes, `Aspen Quota Share %` and `Coalition Commission %` go out as
    the Account Current export has them (the percentages arrive as text like `10.0%` and `38.0%`).

24. **Apply the Master File filter.** This is the last thing you do. The two conditions and the
    `Internal ID` matching are described in the Master File section of Reports.

25. **Save as Excel** (`.xlsx`), with no index / row-number column, under the filename from the
    Overview.

# Renames and Deletions

## Renames

- `Coalition Indicator Y/N` → `Excess Indicator` (step 12), and its values become `Yes` / `No`
  (step 21).
- The delivered `Transaction ID` is the **endorsement report's** `Transaction ID`, not the Account
  Current's (step 16).

## Deletions

- The second `Internal ID` and the second `Reputational Harm Loss` from the raw export.
- The rows dropped in step 17 (zero premium + `endorsement_replacement`).
- Every column not in the step 22 list.
- Everything filtered out by the Master File gate in step 24.

## Output

One file, Excel, no index column. The year and month are those of today minus 15 days.

```
AspenAccountCurrent (v2) - YYYY.MM.xlsx
```

## Tie out against the control file

The V2 run writes its own control file, `Aspen V2 - <today>.csv` (e.g. `Aspen V2 - 2026-11-09.csv`),
with one `Aspen` column:

- `Bound Premium` — the sum of `Aspen Bound Premium` on the delivered file
- `Count` — the count of `Internal ID` on the delivered file

Your by-hand file should match both. Only chase a premium difference if it is **more than $0.05**.

The V1 file has its own `Aspen` row in `Day 10 Control - <today>.csv`. Do not tie the V2 file to that
row — it is the V1 file's total.

## Anything else

**Data Recovery depends on the Limits Report.** `Data Recovery and Computer Replacement Costs`
comes only from the STM Limits Report. Where an earlier transaction on a policy has no Data Recovery
value in that report (or no row at all), it adds 0 to the balance — that is why a cancellation can
show a negative Data Recovery balance (step 8).

**Cancellations show positive limits.** Because of step 8, cancellations and soft deletes normally
go out with a positive limit balance even though their premium is negative. That is expected on
this file.

## The V1 file (for reference)

V1 (`AspenAccountCurrent - YYYY.MM.xlsx`, same today-minus-15-days rule) is built from a different
export, **[Aspen Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8421&whence=)**
(saved search 8421, `AspenAccountCurrentResults`). The short version of how it differs from V2:

- **No running balances, no STM reports.** Each limit is cleaned on its own row (blank → 0, strip
  `$`/commas, `-`/`none`/`no` → 0, whole number, sign of `Total Bound Premium`) and is **not**
  multiplied by the quota share. Only 25 Netsuite limits are cleaned; there are no Surplus 3.0
  columns and no Data Recovery.
- **Descriptions are relabelled.** `soft delete` becomes `Cancellation - Flat` (negative premium) or
  `Endorsement`, and binder edits whose `External ID` ends in `BE1`/`BE3`/`BE5` become
  `Cancellation - Flat` / `Reinstatement` by premium sign.
- The same endorsement lookup (Package Keys, zero-premium `endorsement_replacement` drop), the same
  premium rounding and date conversion, and the same `Has Breach Response` lookup as V2.
- **No fixed column order** and no `Insurance Program` / `Excess Indicator` changes — the layout is
  whatever the export gives, less the endorsement and breach-report working columns.
- The same Master File gate (`Aspen Quota Share` > 0, Coalition, Inc).
