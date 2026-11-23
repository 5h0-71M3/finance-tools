# Vantage BDX Process

# Overview

This page covers Vantage's monthly account current (BDX), a **Day 3** deliverable. pipeui builds
it and writes one CSV:

```
VantageAccountCurrentResults<YYYY><MM>.csv
```

For example, `VantageAccountCurrentResults202609.csv` for September 2026. The sent file is filed
under `Account Current/<YYYY-MM>/Day 3`. A corrected resend is saved as
`VantageAccountCurrentResults<YYYYMM> (Updated).csv`.

The month's rows are the transactions that the month's Master tab gives Vantage a share of. Every
limit is the STM Limits Report's 100% limit scaled to Vantage's quota share.

> Note: the otc script builds Vantage in its **Day 1** route (`/day1`) and writes an Excel file
> with a different name (see [otc script vs pipeui](#otc-script-vs-pipeui)). pipeui and the
> folder the file is sent from both call it Day 3.

The steps below build the file pipeui writes. pipeui was checked against the July and September
2026 files that were sent. Where the otc script does something different, the step has a "Note
(otc script)".

# Reports

## Netsuite

- **[Vantage Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6490&whence=)**
  (saved search 6490, exports as `STMVantageAccountCurrentResults<n>.csv`). This is the spine of
  the file. pipeui loads the **full history** from it, and the Master File gate (step 1) cuts that
  down to the month's rows. It carries the premium, commission, broker, insured and industry
  columns, plus `Aggregate Total Limit`, `Total Limit`, `Vantage Limit of Liability`,
  `SIR / Attachment Point` and `Enhanced Waiting Period (Y/N)`. It doesn't carry the per-coverage
  limit columns. Those come from the STM Limits Report.

- **[STM Limits Report](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8180&whence=)**
  (saved search 8180, exports as `DataQualityLimitsSTMResults<n>.csv`). It supplies every coverage
  limit at 100%, plus `Surplus 3.0`, `Anyone Claim (Unlimited Reinstatements)`, `Run-Off`,
  `Run-Off Start Date` and `Run-Off End Date`.

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column is **`Internal ID`** on
  both sides. Bring across these columns:

  ```
  Network and Information Security, Breach Response, Regulatory Fines and Penalties,
  Multimedia Content, PCI Fines and Assessments, Breach Response Costs Sublimit,
  Crisis Management and Public Relationship, Ransomware and Cyber Extortion,
  Business Interruption and Extra Expense, Digital Asset Restoration,
  Funds Transfer Fraud, Reputation Repair, BI/PD - First Party, BI/PD - Third Party, Pollution,
  Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
  Reputational Harm Loss, MPL Sublimit, Invoice Manipulation Sublimit,
  Phishing/Impersonation Repair, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
  Court Attendance Sublimit, Surplus 3.0, Proof of Loss Preparation Expenses Sublimit,
  Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
  DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
  CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
  CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
  Per Event Limit, Anyone Claim (Unlimited Reinstatements), Non-IT Vendor CBI,
  Run-Off, Run-Off Start Date, Run-Off End Date, Data Recovery and Computer Replacement Costs
  ```

## Looker Reports

- **[Antares (Modded for Cyber)](https://thecoalitionworkshop.looker.com/looks/4136)** (look 4136,
  exports as `Antares (Modded for Cyber) <YYYY-MM-DDTHHMM>.csv`). It supplies `Employee Count` and
  `Attachment Point`. For the lookup, go from the Account Current's **`External ID`** against the
  Antares report's **`Transaction ID`**. The key names are different on the two sides. The columns
  used are `Quote N Employees` and `Excess Attachment Point`.

  > Note (otc script): before the lookup, the otc script drops Antares rows with a blank
  > `Quote N Employees` and removes exact duplicate rows. pipeui joins the export as loaded, keyed
  > on `Transaction ID`. If a `Transaction ID` appears twice in your export, de-duplicate it before
  > the lookup, or the Account Current row will be duplicated.

- **[Endorsement Report](https://thecoalitionworkshop.looker.com/looks/3073)** (look 3073, exports
  as `Endorsements <YYYY-MM-DDTHHMM>.csv`). It supplies `Package Key`. For the lookup, go from the
  Account Current's **`Endorsement UUID (endts only)`** against the endorsement report's
  **`Endorsement Uuid`**. The column used is `Config`.

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder. pipeui
  loads it as the **`Allianz US Master`** report. Allianz US, Vantage and MSIG Australia share
  that report.

  It's a **row filter**, not a column lookup. Look up `Vantage Quota Share` by **`Internal ID`**
  (Master) against **`Internal ID`** (Account Current). Keep the rows where it's greater than 0.

  > Note (otc script): the otc script also requires the Master row's subsidiary to be
  > `ProForma : GAAP : MGA Consolidation : Coalition, Inc`. It uses `Policy Subsidiary`, falling
  > back to `Subsidiary [Agency Customer]` where that's blank or `0`. pipeui's Vantage gate checks
  > the quota share only.

# Formatting

Work through these in order.

1. **Keep the month's rows.** Keep only the Account Current rows whose `Internal ID` is on the
   Master sheet with a `Vantage Quota Share` greater than 0. Read the quota share as a number:
   `$`, `,`, `%` and spaces are ignored, and blank counts as 0. Everything else is out.

2. **Dates.** Write the date-time columns as `m/d/yy h:mm`, with no leading zeros on the month,
   day or hour. For example, `9/30/26 0:00`. Leave a cell that won't read as a date as it is. Dates
   that pipeui loaded as plain dates go out as `m/d/yy`.

   > Note: pipeui's transforms list `parse_datetime_column` as a per-column step on the report but
   > don't say which columns it's attached to. The otc script reformats `Date Created`,
   > `Policy Effective Date`, `Policy Expiration Date`, `Transaction Effective Date`,
   > `Transaction Effective (Bind) Date`, `Account Current Month End`, `Current Month End` and
   > `Retroactive Short Date`.

3. **Zip codes.** `Insured Zip Code` and `Broker Zip Code` need a leading 0 and the full 5 digits.
   For example, `531` becomes `00531`. Keep only the first run of digits in the cell.

4. **Percentages.** `Vantage Quota Share %`, `Coalition Commission %` and `Broker Commission %` go
   out with two decimal places and a `%` sign, for example `5.00%`.

   > Note: pipeui lists `format_percentage_column`, `format_zip_column` and
   > `aspen_fix_string_to_limit` as per-column steps on this report. They aren't defined in the
   > finance-tools code, and `vantage-bdx setup` doesn't attach them, so they must already be on
   > the report in your pipeui. The otc helper rounds to a **whole percent** before it adds the
   > two decimals: `32.10%` goes out as `32.00%`. In otc that rounded share is also what the limits
   > are multiplied by in step 6.

5. **`Transaction Description`.** Two passes, in this order.

   **Soft deletes.** Only cells that read exactly `soft delete` change:

   - `Total Bound Premium` **negative** → `Cancellation - Flat`
   - anything else (positive, or 0) → `Endorsement`

   **Binder edits.** Split the **`External ID`** on `-` and look at the last segment. If it is
   exactly `BE1`, `BE3` or `BE5` **and** the description isn't already `Endorsement`:

   - `Total Bound Premium` **negative** → `Cancellation - Flat`
   - `Total Bound Premium` **positive** → `Reinstatement`
   - exactly 0 → leave it

   Leave `Transaction Type` and `External ID` exactly as NetSuite sent them. Unlike Allianz US,
   there's no New/Renewal rewrite and no DELETED clean-up here.

   > Note (otc script): the otc script turns **every** `soft delete` into `Endorsement`, even when
   > the premium is negative. pipeui turns a negative soft delete into `Cancellation - Flat`. The
   > binder edit pass is the same in both.

6. **Limits at Vantage's share.** Do this on each of these 43 limit columns (STM Limits names):

   ```
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Breach Response Costs Sublimit,
   Crisis Management and Public Relationship, Ransomware and Cyber Extortion,
   Business Interruption and Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
   Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
   Reputational Harm Loss, Proof of Loss Preparation Expenses Sublimit,
   Invoice Manipulation Sublimit, Phishing/Impersonation Repair,
   Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit,
   MPL Sublimit, Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
   DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
   CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
   CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
   Per Event Limit, Non-IT Vendor CBI, Data Recovery and Computer Replacement Costs
   ```

   1. Blank, `-`, `none` and `no` (whole-cell values, any case) become `0`.
   2. Strip `$`, commas, `%` and spaces. A value in parentheses, like `(1,000)`, is negative.
   3. **Keep the sign the cell already has.** A `-250000` stays negative. There's no alignment to
      `Total Bound Premium`.
   4. Multiply by `Vantage Quota Share %` as a decimal (`5.00%` → `0.05`).
   5. **Don't round.** A $1 limit at 5% goes out as `0.05`.

   For example, at a 5.00% share, `1000000` → `50000`, blank → `0`, `-250000` → `-12500` and
   `$1,000` → `50`.

   `Surplus 3.0`, `Anyone Claim (Unlimited Reinstatements)` and the three `Run-Off` columns aren't
   scaled. They pass through as they came in.

   > Note (otc script): the otc script turns any STM value that isn't already a number into `0`
   > before it scales. It then rounds every limit down to a whole number and gives it the sign of
   > `Total Bound Premium`. It does that to the 43 columns above and also to `Aggregate Total Limit`,
   > `Total Limit`, `Vantage Limit of Liability`, `SIR / Attachment Point` and
   > `Enhanced Waiting Period (Y/N)`. That last one is a Yes/No column, so otc sends it as `0`.

7. **`Employee Count`, `Attachment Point` and `SIR`.** From the Antares lookup:

   - **`Employee Count`** = `Quote N Employees`, as it reads (an employee band such as `1-25`).
     Blank when there's no Antares match.
   - **`Attachment Point`** = `Excess Attachment Point`, cleaned like a limit (blank / `-` → 0,
     `$` and commas stripped), × `Vantage Quota Share %`. For example, `$5,000,000` at 5% →
     `250000`.
   - **`SIR`** (the Account Current's `SIR / Attachment Point`, see the step 12 rename) → set to
     `0` on any row where `Attachment Point` isn't 0. Otherwise keep it.

   > Note (otc script): otc rounds `Attachment Point` to a whole number and gives it the sign of
   > `Total Bound Premium` before scaling, so on a negative-premium row it's negative. pipeui keeps
   > Antares's sign.

8. **`Module`.** Overwrite it with the version suffix of `Full Policy`: the digits after the `-`
   in a value shaped like letters, digits, `-`, digits. `CCP1097926-03` → `3`, `CMP1026304-05` →
   `5`. Anything else, including `C-4LPE-042725-CEPMM-2026` and a blank, → `0`.

   > Note (otc script): otc sends NetSuite's own `Module` unchanged.

9. **`Package Key`.** Build it from the endorsement report's `Config` JSON (singular "Key"; that's
   how Vantage has always received it):

   1. If `package_keys` has entries, join them with `, `. If the key is there but empty, use
      `endorsement_replacement`. If it isn't there at all, leave it blank.
   2. If `erp` is present, add `, erp` to the end.
   3. If `cancellation_date` is present, overwrite the whole value with `cancellation`.

   **Keep** the $0 `endorsement_replacement` rows. Unlike Allianz US, Vantage doesn't drop them.

10. **Yes/No columns.** Columns that pipeui loaded as true/false go out as `Yes` / `No`, except
    `TCPA`, which goes out as `TRUE` / `FALSE`.

11. **`Sequence`.** Number the rows 1, 2, 3 … N, top to bottom. Do this **last**, after every step
    that removes rows. otc doesn't send this column.

12. **Rename these columns:**

    | From | To |
    |---|---|
    | `SIR / Attachment Point` | `SIR` |
    | `Breach Response Costs Sublimit` | `Breach Response Costs` |
    | `Ransomware and Cyber Extortion` | `Cyber Extortion` |
    | `Business Interruption and Extra Expense` | `Business Interruption And Extra Expense` |
    | `Proof of Loss Preparation Expenses Sublimit` | `Proof of Loss Preparation Expenses` |
    | `Phishing/Impersonation Repair` | `Phising Sublimit` |
    | `Run-Off` | `Run Off [Y/N]` |
    | `Run-Off Start Date` | `Run Off Start Date` |
    | `Run-Off End Date` | `Run Off End Date` |

    `Phising Sublimit` is spelled that way on purpose. Leave it.

    > Note: the pipeui rename list doesn't include `SIR / Attachment Point` → `SIR`. But the
    > step 7 function (`vantage_antares_fields`) reads a column already named `SIR`, and the step 13
    > list asks for `SIR`. So in pipeui the rename has to happen **before** the function set, for
    > example as a step added by hand in the Report Builder. `vantage-bdx setup` doesn't add it. The
    > otc script does this rename.

13. **Column order.** Keep exactly these 124 columns, in this order, and delete everything else:

    ```
    Internal ID, External ID, Insured Name, Policy Type, Policy Number, Module, Full Policy,
    Coalition Policy Number, Policy Effective Date, Policy Expiration Date, Transaction Effective Date,
    Date Created, Transaction Type, Transaction Description, Transaction Effective (Bind) Date,
    Aggregate Total Limit, Total Limit, Vantage Quota Share %, Vantage Limit of Liability, SIR,
    Total Bound Premium, Vantage Bound Premium, Total Earned Premium, Total Unearned Premium,
    Coalition Commission %, Vantage $ Commission To Coalition, Vantage Net Premium, Total TRIA,
    Vantage TRIA, Tria Accepted (Yes / No), Broker, Broker Address, Broker City, Broker State,
    Broker Zip Code, Broker Commission %, Broker Reported License Number,
    Reported License Entity / Individual, Coalition Secondary Review, Carrier Referral,
    Account Current Month End, Current Month End, Policy Status Indicator, Comments,
    Insured Address Line 1, Insured Address Line 2, Insured City, Insured State, Insured Zip Code,
    Revenue, Gross Profit / Net Revenue, Industry, GICS Code, Network and Information Security,
    Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments, Breach Response,
    Breach Response Costs, Crisis Management and Public Relationship, Cyber Extortion,
    Business Interruption And Extra Expense, Enhanced Waiting Period (Y/N), Digital Asset Restoration,
    Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
    Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud, TCPA,
    Primary Insurance, Reputational Harm Loss, Insurance Program, Market, Retroactive Date,
    NJ Transaction Number, Renewal of Policy, Currency, Retroactive Short Date,
    Extended Reporting Period, ERP Tail Date, Country, Primary Carrier,
    Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit, Phising Sublimit,
    Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit,
    MPL Sublimit, Excess Layer, Surplus 3.0, Breach Response Separate Limit, DBI Security Failure,
    DBI Voluntary Shutdown, DBI Systems Failure, Contingent Business Interruption (CBI),
    CBI Security Failure, CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
    CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
    Per Event Limit, Account Domain Names, Employee Count, NAICS Industry Code, Industry Classification,
    Anyone Claim (Unlimited Reinstatements), Non-IT Vendor CBI, Package Key, Run Off [Y/N],
    Run Off Start Date, Run Off End Date, Attachment Point, Data Recovery and Computer Replacement Costs,
    Sequence
    ```

    Columns this list drops include `Endorsement UUID (endts only)`, `Binder Edit`,
    `Binder Edit/Soft Delete Complete`, `Soft Delete`, `Endorsement Number` and everything the
    lookups brought across that isn't on the list.

14. **Save as CSV**, no index column, as `VantageAccountCurrentResults<YYYY><MM>.csv`.

# Renames and Deletions

## Renames

The nine renames in step 12. `Package Keys` from the endorsement report goes out as
**`Package Key`** (singular).

## Deletions

- Every row not on the Master sheet with a Vantage share (step 1).
- Every column not on the step 13 list.

## Output

`VantageAccountCurrentResults<YYYY><MM>.csv`: CSV, no index column, 124 columns ending in
`Sequence`.

## Anything else

**Tie out.** The otc Day 1 control file (`Day 1 Control - <today>.csv`) holds the sum of
`Vantage Bound Premium` and the count of `Internal ID`. pipeui's Vantage output has no control file
set up. Only differences over $0.05 matter.

**`Vantage Bound Premium`, `Vantage Net Premium`, `Vantage $ Commission To Coalition` and
`Vantage TRIA`** come straight from the NetSuite export. Neither script recalculates them.

# Running it in pipeui

**Report:** **`STMVantageAccountCurrentResults256`** on existing setups, or **`Vantage AC`** when
`pipeui-register-bdx` creates it. `vantage-bdx setup` finds it either way, by name or by the
`STMVantageAccountCurrentResults<n>` file pattern.

**One-time setup** (with PipeUI running, in a second terminal):

```text
uv run finance-tools pipeui-register-bdx      # registers the Day 1 and Day 5 inputs, incl. the Master
uv run finance-tools allianz-us-bdx setup     # points the shared Master report at the "Master" sheet
uv run finance-tools vantage-bdx setup
```

`vantage-bdx setup` stops with `No pipeui report for 'Allianz US Master'` if the Master report
hasn't been registered. The Master is registered under the `day5` route, not `day1`.

`vantage-bdx setup` can be run again safely. It:

- attaches `allianz_master_columns` to the Master report, if it isn't there yet. That step carries
  `Master Vantage Quota Share`.
- fixes the `Antares (Modded for Cyber)` report's file pattern if it was saved with bare
  parentheses, which had stopped the watch folder loading Antares exports.
- joins the Master report on `Internal ID` = `Master Internal ID`.
- removes any `date_range` filter, because the Master gate now picks the month's rows.
- attaches the **`Vantage BDX`** function set in this order: `vantage_master_gate`,
  `vantage_relabel_transactions`, `vantage_apply_limits`, `vantage_antares_fields`,
  `vantage_module`, `vantage_package_key`, `allianz_us_formats`, `vantage_sequence`.
- attaches the `rename` and `select_columns` steps (steps 12-13).
- saves the output `VantageAccountCurrentResults{YYYY}{MM}.csv`.

> Note: the transforms file says the report also joins STM Limits (`Internal ID` = `Internal ID`),
> Antares (`External ID` = `Transaction ID`) and Endorsements (`Endorsement UUID (endts only)` =
> `Endorsement Uuid`), and has the per-column steps from steps 2-4. `vantage-bdx setup` doesn't
> create any of those. It expects them to already be on the report.

**Sources to load each month:** the Vantage Account Current (search 6490), STM Limits Report,
`Antares (Modded for Cyber)`, Endorsements, and the month's Masterfile from Google Drive. The watch
folder loads new exports from `~/Downloads` automatically.

**Monthly run:** **Data → STMVantageAccountCurrentResults256 (or Vantage AC) → Outputs → Build
output files**. It writes one file to `output_dir` (`~/Downloads` by default):

| Output | File | Format |
|---|---|---|
| Vantage | `VantageAccountCurrentResults<YYYY><MM>.csv` | CSV |

**Check against what was sent** (optional):

```text
uv run finance-tools vantage-bdx check --month 2026-09
```

This builds the month and compares it with the sent file in `Account Current/<month>/Day 3`. It
uses the `(Updated).csv` resend if there is one, then the plain `.csv`, then the `.xlsx`. Rows are
matched on `Internal ID`. `Sequence` isn't compared row by row, because the sent file's row order
isn't NetSuite's. The check only confirms it counts 1..N.

**Validations.** These are the Vantage checks, ported from the old `VantageValidation`:

| Check | Columns |
|---|---|
| `transaction_id_is_nan` | `External ID` |
| `validate_carrier_bound_premium` (table version) | `Total Bound Premium`, `Vantage Bound Premium`, `Vantage Quota Share` |
| `validate_carrier_net_premium` | `Total Bound Premium`, `Vantage Net Premium`, `Coalition Commission %`, `Vantage Quota Share %` |
| `validate_carrier_commission_to_coalition` | `Vantage Bound Premium`, `Coalition Commission %`, `Vantage $ Commission To Coalition` |
| `validate_limit_signature_matches_tbp` | `Total Bound Premium`, `Aggregate Total Limit` |
| `carrier_tria_zero_if_total_is_zero` | `Total TRIA`, `Vantage TRIA` |
| `earned_unearned_field_is_zero` | `Total Earned Premium`, `Total Unearned Premium` |
| `vantage_commission_rate_matches_google_sheet` (30% through 12/31/2024, 35% from 1/1/2025) | `Policy Effective Date`, `Coalition Commission %` |
| `surplus_3_0_filled` | `Surplus 3.0` |

The premium checks allow a $0.02 variance.

> Note: `vantage-bdx setup` doesn't attach these checks. You attach them in the app. The table
> version of `validate_carrier_bound_premium` reads a column named `Vantage Quota Share` (no `%`).
> The Account Current has `Vantage Quota Share %`, and the Master's share is joined as
> `Master Vantage Quota Share`, so the check may not find its column on this report. The other
> checks that need more than one column won't run until pipeui can bind more than one column per
> validation.

## otc script vs pipeui

The otc script has a `VantageBDX` class (`src/carrier/bdx.py`, run from the otc `/day1` route).
These are the differences:

| # | What | otc script (`VantageBDX`) | pipeui (`Vantage BDX` set) |
|---|---|---|---|
| 1 | Cadence / route | Day 1 route | Day 3 |
| 2 | Output | `VantageAccountCurrentResults<YYYY><MM><YYYY-MM-DD>.xlsx` (the month, then the date 15 days ago, for example `VantageAccountCurrentResults2026092026-09-17.xlsx`) | `VantageAccountCurrentResults<YYYY><MM>.csv` |
| 3 | Master gate | Vantage share > 0 **and** US subsidiary (`Policy Subsidiary`, falling back to agency) | Vantage share > 0 only |
| 4 | Negative soft delete | `Endorsement` | `Cancellation - Flat` |
| 5 | Limit sign | forced to the sign of `Total Bound Premium` | kept as the cell had it |
| 6 | Limit rounding | whole numbers, after scaling | not rounded |
| 7 | Non-numeric STM value (for example `$1,000` text) | `0` | parsed (`1000`) |
| 8 | `Aggregate Total Limit`, `Total Limit`, `Vantage Limit of Liability`, `SIR` | whole numbers with the premium's sign | as exported |
| 9 | `Enhanced Waiting Period (Y/N)` | `0` (run through the limit clean-up) | as exported |
| 10 | Percent columns | rounded to a whole percent, then `xx.00%` | per-column step on the report (see step 4) |
| 11 | `Attachment Point` sign | premium's sign | Antares's sign |
| 12 | Antares rows | blank `Quote N Employees` and exact duplicates dropped | joined as loaded |
| 13 | `Module` | NetSuite's value | derived from `Full Policy` |
| 14 | `Sequence` | not sent | row number 1..N |
| 15 | Yes/No cells | as exported | `Yes`/`No`, `TCPA` `TRUE`/`FALSE` |
| 16 | Control file | `Day 1 Control - <today>.csv` (`Vantage` column) | none set up |

The two agree on: the STM limits scaled by `Vantage Quota Share %`, the binder edit relabel,
`Package Key` from `Config` with $0 replacements kept, `Employee Count` from `Quote N Employees`,
`SIR` zeroed where there's an `Attachment Point`, and the renames and column order. Apart from
`Sequence`, the otc column list is the same as pipeui's.
