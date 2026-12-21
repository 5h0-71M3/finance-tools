# MSIG Australia BDX Process

# Overview

MSIG, Australia book, reported under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`. This is a **Day 10** monthly
deliverable, and it is **one** Excel file. This page builds it in the **105-column layout** of the
re-sent `MSIGAccountCurrentResults - September 2026 (Updated).xlsx`. October 2026 actually went out
in the narrower otc layout, so see **Which layout MSIG has actually received** below:

```
MSIGAccountCurrentResults - <YYYY>.<MM>.xlsx
```

`<YYYY>.<MM>` is the Account Current month you are building. By default that is the month of
**today minus 15 days**. If you build on 2026-11-10, that lands on 2026-10-26, so the file is
`MSIGAccountCurrentResults - 2026.10.xlsx`. Save it without a row-number / index column.

A small control file goes alongside it: `MSIG Control - <YYYY-MM>.csv` (e.g.
`MSIG Control - 2026-10.csv`).

**Which build this page follows.** The file is built in **pipeui** (finance-tools), and this page
follows that build. The older otc Day 10 route still builds the file in the old, much narrower
layout under a different name (`MSIGAccountCurrentResults - October 2026.xlsx`). The differences
are listed at the end, in **Running it in pipeui**. If you build by hand, build the pipeui version.

**Which layout MSIG has actually received.** Going by the files in each month's
`Account Current/<YYYY-MM>/Day 10` folder:

- **September 2026**: first the narrow otc layout, `MSIGAccountCurrentResults - September 2026.xlsx`
  (58 columns, 1,076 rows). Then the 105-column re-send,
  `MSIGAccountCurrentResults - September 2026 (Updated).xlsx`, the layout this page builds. On the
  58 columns they share, the two files are identical.
- **October 2026**: **the narrow otc layout, not the 105.** The only October file in Day 10 is
  `MSIGAccountCurrentResults - October 2026.xlsx`: 1,095 rows and 60 columns, with no index
  column. That is otc's 58 columns (the 49 Netsuite columns, then the nine exemption flags), plus
  `GICS Code` and `Industry` added on the end by hand. pipeui's 105-column
  `MSIGAccountCurrentResults - 2026.10.xlsx` was built (Downloads, 2026-11-09) but is not in the
  Day 10 folder. On the 60 columns the two share, they match except for 15 exemption flag cells
  on 11 policies. The sent file says `Yes` and pipeui says `No`, because of the Policy Query /
  Endorsement Query difference in **Differences from the otc build**, item 3.

So check with the team which layout is going out before you build. The two files carry the same
rows and the same totals (`Base Premium Amount` 845,953.18 over 1,095 rows for October 2026).

**Quota share, in one line.** The premium columns from Netsuite (`Sum Insured / Policy Limits`,
`Excess`, `Annual Gross Written Premium`, `Base Premium Amount` and the rest) **already come at
MSIG's share** — leave them. Only two groups get multiplied by `MSIG Quota Share`: the 18 state
stamp duty / GWP columns (step 11) and the 28 sublimits (step 12).

# Reports

There is one spine and six lookups, plus the Master File. Five of the lookups matter, and they are
all on **`Internal ID`** or **`Coalition Policy Number`**. The sixth (Endorsements) is still joined
in pipeui but unused. The key names differ on some of the right-hand reports, so each one is spelled
out below.

pipeui keeps one row per key in every report it loads. By hand you don't get that for free, so
**check every right-hand report for duplicate keys before you look anything up.** A duplicate will
double an Account Current row in a join, and an Xlookup will quietly take the first match.

## Netsuite

- **[MSIG AUS Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=9357&whence=)**
  (saved search 9357, exports as `MSIGAUSAccountCurrentResults<N>.csv`) — the spine. It is the full
  history, not just the month; the Master File cuts it down to the month (step 6). The first 49
  columns of the deliverable are this search's columns, under the same names.

  It also carries `MSIG Quota Share`, as a decimal (`0.25`). That is the share used in steps 11 and
  12, and then it is dropped. Newer exports also carry `GICS Code` and `Industry` — those get
  **overwritten** from the STM Transaction Report in step 16.

- **STM Limits Report** (saved search 8180, exports as `DataQualityLimitsSTMResults<N>.csv`) —
  supplies the 100% sublimits and `Enhanced Waiting Period (Y/N)`. Key column: **`Internal ID`** on
  both sides. Columns used — the right-hand names in the step 12 table, plus
  `Enhanced Waiting Period (Y/N)`.

- **STM Transaction Report** (saved search 6275, exports as
  `DataQualityDailyTransactionCheckAllTransactionsSTMResults<N>.csv`) — supplies industry and
  policy detail. Key column: **`Internal ID`** on both sides. Columns used:

  ```
  GICS Code, IBC Code, Industry, ERP Tail Date, Extended Reporting Period, Excess Layer,
  Insured State
  ```

  It is a very large export (hundreds of thousands of rows, ~170 columns). Cut it down to
  `Internal ID` plus these seven before you do anything else.

- **Allianz AUS AC (UK format)** (saved search 8187, exports as
  `AllianzAUSAccountCurrentUKFormatResults<N>.csv`) — supplies the insured and broker addresses.
  Despite the name, it carries every Australian transaction, MSIG's included. Key column:
  **`Internal ID`** on both sides. Columns used:

  ```
  Insured Address Line 1, Insured Address Line 2, Insured City, Insured Primary URL,
  Insured Zip Code, Broker Address, Broker City, Broker State, Broker Zip Code
  ```

## Looker Reports

- **Endorsement Query** (Looker; exports as `Endorsement Query_<YYYY-MM-DD>-<HHMM>.csv`) — supplies
  the nine stamp duty exemption flags:

  ```
  REVENUE_AU_NSW_PERCENTAGE_EXEMPT, REVENUE_AU_VIC_PERCENTAGE_EXEMPT,
  REVENUE_AU_QLD_PERCENTAGE_EXEMPT, REVENUE_AU_WA_PERCENTAGE_EXEMPT,
  REVENUE_AU_SA_PERCENTAGE_EXEMPT, REVENUE_AU_ACT_PERCENTAGE_EXEMPT,
  REVENUE_AU_TAS_PERCENTAGE_EXEMPT, REVENUE_AU_NT_PERCENTAGE_EXEMPT,
  REVENUE_AU_OVERSEAS_PERCENTAGE_EXEMPT
  ```

  Also used for the prep: `CARRIER_BDX_FILE`, `COALITION_POLICY_NUMBER`,
  `TRANSACTION_CREATION_DATE`. This report is one row per transaction, so it has to be cut down to
  one row per policy first (step 1). Then, for the lookup, go from the Account Current's
  **`Coalition Policy Number`** against the query's **`COALITION_POLICY_NUMBER`** (trimmed of
  spaces). The key names are different on the two sides.

  The query has **no Issuance rows** — only soft deletes, endorsements, cancellations and
  reinstatements. A policy that has only been issued will not be found, and goes out as `No` on all
  nine flags (step 14).

  **Make sure the export has the nine `REVENUE_AU_*` columns.** Not every pull of this look does.
  `Endorsement Query_2026-11-02-1254.csv` is the wide multi-carrier pull, and it has none of them.
  The one that ties out October 2026 is `Endorsement Query_2026-10-08-1409.csv`, which is
  MSIG Australia only and carries all nine. If the newest export doesn't have them, use the newest
  one that does.

  > Note: the Looker look ID for this report is not recorded anywhere in the code. The otc build
  > lists it as "TODO add Looker link".

- **Policy Query** (Looker; exports as `Policy Query_<YYYY-MM-DD>-<HHMM>.csv`) — **otc only.** The
  otc build now reads the newest `Policy Query*` export for the nine flags instead of the
  Endorsement Query. pipeui does not use it, and neither does this page. It carries the same nine
  `REVENUE_AU_*` columns, plus `CARRIER_BDX_FILE` and `COALITION_POLICY_NUMBER`. It is dated by
  `POLICY_TRANSACTION_AT`, not `TRANSACTION_CREATION_DATE`, and unlike the Endorsement Query it
  **does** have Issuance rows. `Policy Query_2026-11-09-1609.csv` is all MSIG Australia: 15,322 rows,
  13,768 of them Issuance. (`Policy Query_2026-10-30-1344.csv` is an Allianz-only pull with no MSIG
  rows. Check `CARRIER_BDX_FILE` before you use one.)

  > Note: the Looker look ID for this report is not recorded in the code either.

- **MSIG Australia Risk BDX** (Looker; exports as `MSIG Australia Risk BDX <YYYY-MM-DD>T<HHMM>.xlsx`)
  — supplies `N Employees` and `Company Revenue`. Prep it first (step 2). For the lookup, go from the
  Account Current's **`Coalition Policy Number`** against the Risk BDX's **`Policy Number`**
  (trimmed). The key names are different on the two sides.

  **Pull it fresh for the month, and use the `.xlsx`.** pipeui's October 2026 file was built on the
  2026-10-09 export, which predates most of October's policies. That left `N Employees` and
  `Company Revenue` blank on about 810 of the 1,095 rows that the 2026-11-10 export fills in. The
  same look also downloads as `.csv`, but there `Company Revenue` comes as text with thousands commas
  (`10,000,000`). Use the `.xlsx`, or turn those into numbers first.

  > Note: the Looker look ID for this report is not recorded in the code either.

- **Endorsements** (Looker look 3073, exports as `Endorsements <YYYY-MM-DD>T<HHMM>.csv`) — pipeui
  still has this joined (`Endorsement UUID (endts only)` against `Endorsement Uuid`), but nothing in
  the agreed layout uses it any more. It only fed `Transaction Description`, which MSIG dropped.
  **Skip it by hand.**

## Master File

- **Master File** for the reporting month — the `Master` tab of the Cyber MasterFile workbook
  (`Masterfile-Cyber-<M>.<YYYY>-<date>.xlsx`) in that month's Account Current folder. From it you
  need, per `Internal ID`: `MSIG Quota Share`, `Policy Subsidiary` and
  `Subsidiary [Agency Customer]`. Prep it in step 3, look it up on **`Internal ID`** on both sides,
  and use it as a **row filter** in step 6.

# Formatting

Work through these in order. Steps 1-3 are prep on the right-hand reports. Steps 4-5 are the
lookups, step 6 is the Master filter, and steps 7 onwards format what is left.

1. **Prep the Endorsement Query down to one row per policy.**

   1. Keep only rows where `CARRIER_BDX_FILE` is exactly `MSIG Australia`.
   2. Drop rows where **all nine** `REVENUE_AU_*` columns are blank. About half the rows (mostly soft
      deletes) are blank, and if you leave them in they will wipe out an earlier real value.
   3. Trim spaces off `COALITION_POLICY_NUMBER`.
   4. Sort by `TRANSACTION_CREATION_DATE`, oldest first, and keep the **last** row for each
      `COALITION_POLICY_NUMBER` — the latest transaction that carries exemption values.

2. **Prep the Risk BDX.** Trim spaces off `Policy Number`, drop rows where it is blank, and keep
   the **first** row for each `Policy Number`. Keep `Policy Number`, `N Employees` and
   `Company Revenue`. If the export is missing one of those two columns, it goes out blank.

3. **Prep the Master tab.** One row per `Internal ID` (keep the first), with two values:

   - `MSIG Quota Share`, as a number.
   - **Subsidiary**: `Policy Subsidiary`, trimmed. Where that is blank, use the
     `Subsidiary [Agency Customer]` of the first Master row with the same `Internal ID`. (On an
     older Master with no `Policy Subsidiary` column, use `Subsidiary [Agency Customer]`.)

4. **Look up the four `Internal ID` reports** onto the Account Current, all on **`Internal ID`** on
   both sides: the STM Limits Report, the STM Transaction Report, the Allianz AUS AC (UK format), and
   the prepped Master tab. Bring across the columns listed for each in Reports.

5. **Look up the two `Coalition Policy Number` reports**: the prepped Endorsement Query
   (`Coalition Policy Number` against `COALITION_POLICY_NUMBER`) and the prepped Risk BDX
   (`Coalition Policy Number` against `Policy Number`).

6. **Apply the Master filter — keep the month's MSIG rows.** Keep only rows where **both**:

   - the Master's `MSIG Quota Share` is greater than 0 (blank, or not found on the Master, counts as
     0), **and**
   - the Master's subsidiary from step 3 ends with `Coalition AUS` — i.e.
     `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`

   Everything else goes. pipeui does this before the formatting; the result is the same either way.

7. **`Transaction Type` — the soft delete pass.** This file has no `Transaction Description`.
   `Transaction Type` holds the description, and the sign comes from
   **`Annual Gross Written Premium`**. Only cells that read literally `soft delete` change:

   - `Annual Gross Written Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, 0 or blank) → `Endorsement`

   `Issuance`, `Endorsement`, `Cancellation - Flat`, `Cancellation - Pro-Rated` and
   `Reinstatement` are left alone.

8. **`Insured GST Status`** goes out as `T` or `F`. `T` / `TRUE` → `T`, `F` / `FALSE` → `F`, anything
   else blank.

9. **`Annual GST`** = `Annual Gross Written Premium` × 10%, and **`Premium GST`** =
   `Base Premium Amount` × 10%. Both are rounded to 2 decimals and overwrite what Netsuite sent.
   Treat a blank premium as 0.

10. **`Gross Premium Amount`** = `Base Premium Amount` + `Premium GST` (from step 9) +
    `Stamp Duty Total`, rounded to 2 decimals. Treat blanks as 0. **Then** round
    `Stamp Duty Total` itself to 2 decimals — the gross uses the unrounded stamp duty.

    For example: `Annual Gross Written Premium` and `Base Premium Amount` both 363.00, and
    `Stamp Duty Total` 34.104, give `Annual GST` 36.30, `Premium GST` 36.30,
    `Gross Premium Amount` 433.40, and a `Stamp Duty Total` of 34.10.

11. **The 18 state columns: sign them, then take MSIG's share.**

    ```
    Australia NSW SD, Australia QLD SD, Australia ACT SD, Australia VIC SD, Australia NT SD,
    Australia SA SD, Australia WA SD, Australia TAS SD, Australia Overseas SD,
    GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
    GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium
    ```

    On each one: blank becomes 0, strip `$` and commas, take the absolute value, make it negative
    when the row's `Annual Gross Written Premium` is negative, multiply by the row's
    `MSIG Quota Share` (from the Account Current, as a decimal), and round to 2 decimals.

    For example, on a 0.25 share, `GWP NSW Premium` 435.60 → 108.90 and `Australia VIC SD` 70.28 →
    17.57. On a 0.5 share with a negative premium, `GWP NSW Premium` 30.00 → -15.00.

12. **The 28 sublimits: STM limit × MSIG's share, under MSIG's names.** For each MSIG column below,
    take the STM Limits Report column on the right, clean it, and multiply by the row's
    `MSIG Quota Share`.

    | MSIG column (goes out) | STM Limits Report column (source) |
    |---|---|
    | BI/PD - First Party | BI/PD - First Party |
    | BI/PD - Third Party | BI/PD - Third Party |
    | Breach Response | Breach Response |
    | **Breach Response Cost** | **Breach Response Costs Sublimit** |
    | **Business Interruption And Extra Expense** | **Business Interruption and Extra Expense** |
    | Computer Replacement | Computer Replacement |
    | Court Attendance Sublimit | Court Attendance Sublimit |
    | Criminal Reward Sublimit | Criminal Reward Sublimit |
    | Crisis Management and Public Relationship | Crisis Management and Public Relationship |
    | **Cyber Extortion** | **Ransomware and Cyber Extortion** |
    | Digital Asset Restoration | Digital Asset Restoration |
    | Funds Transfer Fraud | Funds Transfer Fraud |
    | Funds Transfer Liability Sublimit | Funds Transfer Liability Sublimit |
    | Invoice Manipulation Sublimit | Invoice Manipulation Sublimit |
    | MPL Sublimit | MPL Sublimit |
    | Multimedia Content | Multimedia Content |
    | Network and Information Security | Network and Information Security |
    | PCI Fines and Assessments | PCI Fines and Assessments |
    | **Phising Sublimit** | **Phishing/Impersonation Repair** |
    | Pollution | Pollution |
    | **Proof of Loss Preparation Expenses** | **Proof of Loss Preparation Expenses Sublimit** |
    | Regulatory Fines and Penalties | Regulatory Fines and Penalties |
    | Reputation Repair | Reputation Repair |
    | Reputational Harm Loss | Reputational Harm Loss |
    | Service Fraud | Service Fraud |
    | **System Integrity Restoration** | **Systems Integrity Restoration** |
    | TCPA | *(none — always 0)* |
    | Technology E&O | Technology E&O |

    The rows in bold are the ones where the name changes. `Phising Sublimit` is MSIG's spelling —
    keep it. `TCPA` is US-only cover and is not on the STM report, so it is `0` on every row.

    The cleanup for each source value:

    1. Blank, `-`, `none` and `no` become `0`.
    2. Strip `$`, commas, `%` and spaces. A value in brackets, like `(100)`, is negative.
    3. **Keep the sign the STM report has.** Unlike most carriers, this file does **not** re-sign
       limits off the premium.
    4. **Do not** drop decimals. Multiply by `MSIG Quota Share` and leave the result as it falls —
       $1,000,000 on a 0.25 share is 250,000; $250,000 is 62,500.

    Where the STM-named column differs from MSIG's name, the STM column is **removed**, not kept
    alongside. If an STM column is not there at all, the MSIG column is `0`.

13. **`Enhanced Waiting Period (Y/N)`** (from the STM Limits Report) goes out as `Yes` or `No`.
    `Yes` / `TRUE` / `Y` → `Yes`; `No` / `FALSE` / `N` → `No`; **blank or anything else → `No`**.

14. **The nine `REVENUE_AU_*_PERCENTAGE_EXEMPT` flags** go out as `Yes` or `No`, with the same
    mapping as step 13. A policy that the Endorsement Query lookup did not find is `No` on all nine
    — "no exemption on file" means not exempt.

15. **`N Employees` and `Company Revenue`** — straight from the Risk BDX lookup. Not found → blank.

16. **The STM Transaction Report columns.** Write the looked-up values into `GICS Code`,
    `IBC Code`, `Industry`, `ERP Tail Date`, `Extended Reporting Period`, `Excess Layer` and
    `Insured State`. This **overwrites** the Account Current's own `GICS Code` and `Industry` where
    the export has them. Then:

    - `GICS Code` and `IBC Code` are **whole numbers stored as text**: `40102010.0` → `40102010`,
      `6413.0` → `6413`. Blank stays blank.
    - `Extended Reporting Period` → `Yes` / `No`, same mapping as step 13 (blank → `No`).
    - `Excess Layer` → a whole number: `0.0` → `0`, `1.0` → `1`. Blank stays blank.

17. **The nine address columns** — straight from the Allianz AUS AC (UK format) lookup. Format
    `Insured Zip Code` as **text** so Northern Territory postcodes keep their leading zero (`0828`,
    not `828`).

18. **Dates as `MM-DD-YY` text.** `Policy Effective Date`, `Policy Expiration Date`,
    `Transaction Effective Date` and `ERP Tail Date` go out as text in `MM-DD-YY` form —
    `2026-07-01` → `07-01-26`. A value already in that form stays as it is. Blank stays blank. A
    value that is not a date at all is left as it is.

19. **Put the columns in MSIG's order and drop everything else.** Exactly the 105 columns listed in
    **Renames and Deletions**, in that order. Anything not on the list is deleted.

20. **Save as Excel** (`.xlsx`), no index column, under the filename from the Overview.

# Renames and Deletions

## Renames

- The six sublimit renames marked in bold in step 12 (STM name → MSIG name), e.g.
  `Ransomware and Cyber Extortion` → `Cyber Extortion`.
- Nothing else is renamed. The exemption flags go out under the Endorsement Query's own
  `REVENUE_AU_*` names.

## Deletions

- Every row that fails the Master filter (step 6).
- Every column not in the list below — including `MSIG Quota Share`, the renamed STM source
  columns, and everything else the lookups brought across.

## The 105 columns, in order

```
Internal ID, Insured Name, Trading As, Client ID, Coalition Policy Number,
Policy Effective Date, Policy Expiration Date, Policy Product Type, Policy Product Class,
Transaction Type, Transaction Effective Date, Sum Insured / Policy Limits, Excess,
State of Risk, Risk Postcode, Annual Gross Written Premium, Gross Commission, Annual GST,
Australia NSW SD, Australia QLD SD, Australia ACT SD, Australia VIC SD, Australia NT SD,
Australia SA SD, Australia WA SD, Australia TAS SD, Australia Overseas SD,
Distribution Channel, Payment Terms, Broker Name, Broker ABN, Insured ABN,
Insured GST Status, Policy Type, Gross Premium Amount, Base Premium Amount, Premium GST,
Stamp Duty Total, Broker ID, Commission / Brokerage Amount,
GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium,
REVENUE_AU_NSW_PERCENTAGE_EXEMPT, REVENUE_AU_VIC_PERCENTAGE_EXEMPT,
REVENUE_AU_QLD_PERCENTAGE_EXEMPT, REVENUE_AU_WA_PERCENTAGE_EXEMPT,
REVENUE_AU_SA_PERCENTAGE_EXEMPT, REVENUE_AU_ACT_PERCENTAGE_EXEMPT,
REVENUE_AU_TAS_PERCENTAGE_EXEMPT, REVENUE_AU_NT_PERCENTAGE_EXEMPT,
REVENUE_AU_OVERSEAS_PERCENTAGE_EXEMPT,
BI/PD - First Party, BI/PD - Third Party, Breach Response, Breach Response Cost,
Business Interruption And Extra Expense, Computer Replacement, Court Attendance Sublimit,
Criminal Reward Sublimit, Crisis Management and Public Relationship, Cyber Extortion,
Digital Asset Restoration, Funds Transfer Fraud, Funds Transfer Liability Sublimit,
Invoice Manipulation Sublimit, MPL Sublimit, Multimedia Content,
Network and Information Security, PCI Fines and Assessments, Phising Sublimit, Pollution,
Proof of Loss Preparation Expenses, Regulatory Fines and Penalties, Reputation Repair,
Reputational Harm Loss, Service Fraud, System Integrity Restoration, TCPA, Technology E&O,
N Employees, Company Revenue, Enhanced Waiting Period (Y/N), ERP Tail Date, Excess Layer,
Extended Reporting Period, Insured Address Line 1, Insured Address Line 2, Insured City,
Insured Primary URL, Insured State, Insured Zip Code, Broker Address, Broker City,
Broker State, Broker Zip Code, GICS Code, IBC Code, Industry
```

That is the 49 Netsuite columns, then the nine exemption flags, then the 28 sublimits, then the
size, cover, address and industry fields.

## Output

```
MSIGAccountCurrentResults - <YYYY>.<MM>.xlsx   <- the BDX, 105 columns, no index column
MSIG Control - <YYYY-MM>.csv                   <- Base Premium Amount total and row count
```

## Anything else

**Tie out against the control file.** `MSIG Control - <YYYY-MM>.csv` holds the total of
`Base Premium Amount` and the row count for the file. Your by-hand file should match both. Only flag
a premium variance greater than **$0.05**. For October 2026 that is 845,953.18 over 1,095 rows. The
otc `MSIG` column in `Day 10 Control - 2026-11-06.csv` shows the same figures.

**Use the exports from before the build.** The month's exports are the newest ones from before you
build. October 2026's pipeui file came from `MSIGAUSAccountCurrentResults55.csv` (2026-11-06),
`DataQualityLimitsSTMResults904.csv`,
`DataQualityDailyTransactionCheckAllTransactionsSTMResults0.csv`,
`AllianzAUSAccountCurrentUKFormatResults630.csv`, `Endorsement Query_2026-10-08-1409.csv`,
`MSIG Australia Risk BDX 2026-10-09T1616.xlsx` and the 10.2026 Cyber MasterFile. These steps, run
on exactly those files, match it on every row and every column.
`MSIGAUSAccountCurrentResults352.csv` came later (2026-11-10 10:47). It changes one `Client ID` and
adds `GICS Code` / `Industry`, which step 16 overwrites anyway, so nothing else moves.

# Running it in pipeui

## One-time setup

With pipeui running (`finance-tools pipeui`), run:

```
finance-tools msig-aus-bdx setup
```

It is safe to re-run; it only changes what is missing or different. It wires up, on the
`MSIG AUS AC` report:

- the six joins from Reports, plus the Master join, all left joins, ahead of the function set
- the `MSIG AUS BDX` function set, which runs `msig_master_gate` → `msig_relabel_transactions` →
  `msig_premium_formats` → `msig_apply_limits` → `msig_new_format_fields` (steps 6-18)
- a `select_columns` step with the 105 columns (step 19)
- the output file and the control file

## Sources

| pipeui report | Export it loads | Prep before the join | Join (left = Account Current) |
|---|---|---|---|
| MSIG AUS AC | `MSIGAUSAccountCurrentResults<N>.csv` (NS 9357) | — (the spine) | — |
| STM Limits Report | `DataQualityLimitsSTMResults<N>.csv` (NS 8180) | none, joined raw | `Internal ID` = `Internal ID` |
| Endorsements | `Endorsements <timestamp>.csv` (Looker 3073) | none, joined raw (unused) | `Endorsement UUID (endts only)` = `Endorsement Uuid` |
| STM Transaction Report | `DataQualityDailyTransactionCheckAllTransactionsSTMResults<N>.csv` (NS 6275) | select + rename to `Txn <field>` | `Internal ID` = `Txn Internal ID` |
| Allianz AUS AC (UK format) | `AllianzAUSAccountCurrentUKFormatResults<N>.csv` (NS 8187) | every column renamed to `Addr <field>` | `Internal ID` = `Addr Internal ID` |
| Endorsement Query | `Endorsement Query_<YYYY-MM-DD>-<HHMM>.csv` (Looker) | `msig_endorsement_exemptions` (step 1) | `Coalition Policy Number` = `EQ Coalition Policy Number` |
| MSIG Australia Risk BDX | `MSIG Australia Risk BDX <timestamp>.xlsx` (Looker) | `msig_risk_columns` (step 2) | `Coalition Policy Number` = `Risk Policy Number` |
| Allianz US Master | `Masterfile-Cyber-<M>.<YYYY>-<date>.xlsx`, Master tab (loaded with "replace", so only this month) | `allianz_master_columns` (step 3) | `Internal ID` = `Master Internal ID` |

The `Txn`, `Addr`, `EQ`, `Risk` and `Master` prefixes only exist inside pipeui, so nothing collides
with the Account Current's own columns. None of them reach the file. The STM Transaction Report is
cut down with built-in select/rename steps, not Python, because at its size a Python step runs past
pipeui's 30-second worker limit. The Allianz AUS AC (UK format) prep is shared with the Allianz
Australia UK-format build.

## Monthly run

Load each source's newest export, then in the pipeui page: **Data → MSIG AUS AC → Outputs → Build
output files**. That writes:

- `MSIGAccountCurrentResults - <YYYY>.<MM>.xlsx` — the deliverable
- `MSIG Control - <YYYY-MM>.csv` — `Base Premium Amount` total and count, labelled `MSIG`

## Checking a build against what was sent

```
finance-tools msig-aus-bdx check --month 2026-10
```

This builds the month through pipeui and diffs it, column by column, against the file that was sent
in `Account Current/<YYYY-MM>/Day 10`. It looks for `MSIGAccountCurrentResults - <Month> <YYYY>
(Updated).xlsx` first, then `MSIGAccountCurrentResults - <Month> <YYYY>.xlsx`. Before it compares,
it drops the sent file's index column and reads blank exemption flags as `No`, because older sends
left an untied policy blank. `--month` defaults to the month of today minus 15 days.

## Validations

**No validation set is wired for MSIG Australia.** `setup` does not attach one, and
`pipeui_functions/CARRIER_VALIDATIONS.md` only covers the Day 5 carriers. The legacy
`AustraliaValidation` in finance-tools says it is for "Allianz AUS and MSIG", but its MSIG run is
commented out.

The tie-out you do have is the control file. If you want a by-hand sanity check on a row, the
relationship from step 10 should hold: `Gross Premium Amount` = `Base Premium Amount` +
`Premium GST` + `Stamp Duty Total`. Only flag differences over **$0.05**.

## Tests

`tests/test_msig_aus_transforms.py` pins the rules on this page:

- the Master gate keeps only AUS rows with an MSIG share (step 6)
- soft deletes relabel off the sign of `Annual Gross Written Premium` (step 7)
- the GST / gross / stamp duty / state column worked example in steps 10-11, and `T` / `F`
- the Endorsement Query keeps the latest MSIG Australia row that carries values (step 1)
- the sublimit renames and the share math (`1000000` → `250000`, `TCPA` 0, `Enhanced Waiting
  Period (Y/N)` blank → `No`), with no STM-named duplicates left behind (steps 12-13)
- the step 14-18 formats (untied exemptions `No`, GICS / IBC as text, Excess Layer whole,
  `0828` kept, `MM-DD-YY` dates)
- the layout is exactly the 105 columns of the `(Updated)` file, in order
- the sent-file lookup prefers the `(Updated)` re-send

## Differences from the otc build

> Note: the otc Day 10 route (`MSIGBDX`) still builds MSIG Australia. Where it and pipeui disagree,
> this page follows pipeui. The differences:
>
> 1. **Layout.** otc sends the Netsuite search's columns as they come (minus `MSIG Quota Share`)
>    plus the nine exemption flags tacked on the end. That is 58 columns on the current 49-column
>    export. An export that also carries `GICS Code` and `Industry` gives 60, with those two
>    **before** the flags. (The October 2026 file as sent had them **after** the flags, because they
>    were added by hand.) It has none of the sublimits, size, cover, address, `IBC Code` or
>    `Insured State` columns. pipeui sends the fixed 105.
> 2. **Filename and index.** otc writes `MSIGAccountCurrentResults - <Month> <YYYY>.xlsx` (e.g.
>    `... - October 2026.xlsx`) **with** a row-number index column. That column was deleted by hand
>    before the September and October 2026 files were filed. pipeui writes
>    `MSIGAccountCurrentResults - <YYYY>.<MM>.xlsx` with no index.
> 3. **Exemption source.** otc's working copy now reads the newest **`Policy Query`** Looker
>    export (see Reports), not the Endorsement Query. It sorts by `POLICY_TRANSACTION_AT` when there
>    is no `TRANSACTION_CREATION_DATE`, and stops with a "Policy Query export is missing ..." error
>    if any needed column is missing. pipeui still reads the **`Endorsement Query`** export and
>    sorts on `TRANSACTION_CREATION_DATE` only. Because the Policy Query has Issuance rows, otc
>    finds policies that pipeui can't, and sends their flags as the Looker values instead of `No`.
>    That is the whole difference between the two October 2026 files on the shared columns: 15 flag
>    cells on 11 policies. Issuance rows have no `POLICY_TRANSACTION_AT`, and otc's sort puts blank
>    dates last, so where a policy's Issuance row carries values it wins over any dated row.
> 4. **Exemption values.** Both now send an untied policy as `No`. Committed otc left it blank; otc's
>    working copy fills `No` (`fillna("No")` on the nine flags after the lookup). otc passes the
>    Looker values through as they are, though. pipeui maps `Yes` / `TRUE` / `Y` → `Yes` and
>    everything else → `No`.
> 5. **Sublimits.** otc has no STM Limits join for MSIG Australia, and none of the limit names in its
>    cleanup list are on this export, so it sends no sublimits. pipeui sends the 28 in step 12, at
>    MSIG's share, keeping the STM sign rather than re-signing off premium.
> 6. **GICS Code / Industry.** otc passes through whatever the Account Current search has. pipeui
>    overwrites both from the STM Transaction Report, and formats GICS as text.
> 7. **Formatting.** pipeui writes dates as `MM-DD-YY` text and `Insured GST Status` as `T` / `F`.
>    otc writes what the export has.
> 8. **Blank premiums.** pipeui treats a blank `Stamp Duty Total` / `Base Premium Amount` as 0 in
>    the gross. In otc, a blank makes `Gross Premium Amount` blank.
> 9. **Master subsidiary.** otc treats a `Policy Subsidiary` of blank **or `0`** as missing, and
>    falls back to that same row's `Subsidiary [Agency Customer]`. pipeui only treats blank as
>    missing, and falls back to the first `Subsidiary [Agency Customer]` for that `Internal ID`. otc
>    matches the full subsidiary string; pipeui matches "ends with `Coalition AUS`".
> 10. **Control.** otc puts an `MSIG` column (sum of `Base Premium Amount`, count of `Internal ID`)
>     in `Day 10 Control - <today>.csv`. pipeui writes its own `MSIG Control - <YYYY-MM>.csv` with
>     the same two measures.
>
> The soft delete relabel (step 7), the GST and gross math (steps 9-10), and the state column math
> (step 11) are the same in both.
