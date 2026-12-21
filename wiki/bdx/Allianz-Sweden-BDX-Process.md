# Allianz Sweden BDX Process

# Overview

Allianz, Sweden entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : Sweden`. This is a **Day 10**
monthly deliverable: one Excel file.

```
AllianzSEAccountCurrentResults-<Month name> <YYYY>.xlsx
```

The month and year come from **today minus 15 days**, not from today. If you build on 2026-11-12,
that lands on 2026-10-28, so the file is `AllianzSEAccountCurrentResults-October 2026.xlsx`. The
month is spelled out in full. Save it without a row-number / index column.

Sweden is built like Germany and Denmark, with three differences. Its NetSuite search is much
narrower (72 columns, with no earned/unearned, broker or `Total Limit` columns). It does not blank
anything. And its limit list leaves `Phising Sublimit` alone.

> **Note:** Until commit `4bcc95a` (2026-10-09), the script filtered Sweden on the **Denmark**
> subsidiary, so Sweden transactions were dropped. Any Sweden file built before that date is
> suspect.

> **Note:** These steps follow **otc** (`AllianzSwedenBDX`, run from the Day 10 route). otc is the
> committed production build. finance-tools pipeui has a newer port (November 2026, not yet
> committed). See [Running it in pipeui](#running-it-in-pipeui).

# Reports

## Netsuite

- **[Allianz Sweden Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=9851&whence=)**
  (saved search 9851, exports as `AllianzSwedenAccountCurrentResults<number>.csv`). This is the
  spine of the file. The current export has **72 columns**. It has no `Total Limit`, no
  `Total Earned Premium` / `Total Unearned Premium`, no broker columns, and no sublimit columns.

## Looker Reports

- **[Germany report for Allianz](https://thecoalitionworkshop.looker.com/looks/4440?toggle=fil,vis)**
  (look 4440). It now exports as `Germany report for Allianz (incl. Premium) <timestamp>`. This is
  the same export Germany, Denmark, France and the UK Branch use.

  Only these **21 columns** are used, renamed as they come across. Everything else is ignored,
  including `Si Tax Amount (Local)` (Slovenia):

  | Looker column | Goes out as |
  |---|---|
  | `Netsuite ID` | `Netsuite ID` (the lookup key, deleted at the end) |
  | `At Tax Amount (Local)`, `Be …`, `Bg …`, `Cy …`, `De …`, `Dk …`, `Es …`, `Fi …`, `Fr …`, `Gr …`, `Hu …`, `Ie …`, `It …`, `Lu …`, `Mt …`, `Nl …`, `Pt …`, `Sk Tax Amount (Local)` | `AT Tax Amount`, `BE Tax Amount`, … `SK Tax Amount` (country code in capitals, `(Local)` dropped) |
  | `System Improvement Sublimit (Local)` | `System Improvement Sublimit` |
  | `Business Interruption Sublimit (Local)` | `Business Interruption Sublimit` |

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), go from the Account Current's
  **`Internal ID`** to the Looker's **`Netsuite ID`**. Check for duplicate `Netsuite ID` values
  first. The script would duplicate the Account Current row.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  the Account Current folder for the month (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`). If the Day 10 run cannot find the Masterfile there, it falls back
  to the previous month's folder.

  This is a **row filter that you apply last** (step 7). On the Master tab, keep only the rows where
  **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : Sweden`.

  The row's subsidiary is its `Policy Subsidiary`. Where that is blank or `0`, use that row's
  `Subsidiary [Agency Customer]` instead.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **Nothing gets blanked.** Germany, Denmark and France blank `Total Earned Premium` /
   `Total Unearned Premium`. Sweden's search doesn't have those columns, and the blanking line is
   switched off in the Sweden code. Skip this.

2. **Look up the Germany report for Allianz** on `Internal ID` → `Netsuite ID`, bringing across the
   21 columns in the Reports table and renaming them as shown. Rows with no match come across blank.

3. **Clean the 18 tax columns** (`AT Tax Amount` through `SK Tax Amount`). On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs and thousands commas.
   3. **Keep the decimals.**
   4. **Sign alignment.** Take the absolute value, then make it negative when that row's
      `Total Bound Premium` is negative. A premium of exactly 0 leaves the tax positive.

4. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else is left as it is. There is no binder edit pass.

5. **Clean the 31 limit columns:**

   ```
   Aggregate Total Limit, Allianz Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Cyber Extortion, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Systems Integrity Restoration, Computer Replacement, Technology E&O,
   Service Fraud, Court Attendance Sublimit, Criminal Reward Sublimit,
   Funds Transfer Liability Sublimit, Invoice Manipulation Sublimit, Reputational Harm Loss,
   Crisis Management and Public Relationship, Business Interruption And Extra Expense,
   Proof of Loss Preparation Expenses, MPL Sublimit, Breach Response Cost,
   Business Interruption Sublimit, System Improvement Sublimit
   ```

   On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas. The Looker sublimits arrive as
      text like `500,000`.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the sign of that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   **`Phising Sublimit` is not on Sweden's list.** It goes out exactly as NetSuite has it, so a
   blank stays blank instead of becoming `0`. Sweden's list has `Phishing/Impersonation Repair`
   instead, which isn't on this search. Don't "fix" this. It is how the script builds the file.

   **No quota share is applied to any limit.**

6. **Move the two sublimits, then delete `Netsuite ID`.** The script puts
   `System Improvement Sublimit` and `Business Interruption Sublimit` at fixed positions 89 and 90,
   counting `Netsuite ID`. Because Sweden's search is narrow, that lands them **between
   `MT Tax Amount` and `NL Tax Amount`**. After you delete `Netsuite ID` they are columns 88 and 89.
   It looks odd, but the September 2026 send has them there too, so reproduce it. Sweden keeps
   nothing else to drop: there is no `Total Limit` to delete.

7. **Apply the Master File filter.** Do this last. The two conditions and the matching are in the
   Master File section of Reports.

8. **No percentage, date or premium reformatting.** Percentages go out as NetSuite exports them
   (e.g. `100.0%`). Dates stay as NetSuite's `mm-dd-yy` text. The Allianz premium and commission
   columns are not touched.

9. **Save as `.xlsx`**, with no index column, under the filename from the Overview.

# Renames and Deletions

## Renames

The 21 Looker columns are renamed as they come across (table in Reports). There are no other
renames.

## Deletions

- `Netsuite ID` (step 6).
- Every Looker column not in the table.
- Everything filtered out by the Master File gate (step 7).

## Final column order (92 columns)

```
Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Module, Full Policy,
Coalition Policy Number, Policy Effective Date, Policy Expiration Date, Transaction Effective Date,
Transaction Type, Transaction Description, Transaction Effective (Bind) Date, Aggregate Total Limit,
Allianz Quota Share %, Allianz Limit of Liability, SIR / Attachment Point, Total Bound Premium,
Allianz Bound Premium, Coalition Commission %, Allianz Commission to Coalition, Allianz Net Premium,
Comments, Insured Address Line 1, Insured Address Line 2, Insured City, Insured State,
Insured Zip Code, Revenue, Gross Profit / Net Revenue, Industry, GICS Code,
Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market, Renewal of Policy, Currency,
Retroactive Date, Retroactive Short Date, Extended Reporting Period, ERP Tail Date, Country,
Excess Layer, Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
PCI Fines and Assessments, Breach Response, Crisis Management and Public Relationship,
Cyber Extortion, Business Interruption And Extra Expense, Digital Asset Restoration,
Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
Computer Replacement, Technology E&O, Service Fraud, Reputational Harm Loss,
Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit, Phising Sublimit,
Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit,
MPL Sublimit, Breach Response Cost, Systems Integrity Restoration, AT Tax Amount, BE Tax Amount,
BG Tax Amount, CY Tax Amount, DE Tax Amount, DK Tax Amount, ES Tax Amount, FI Tax Amount,
FR Tax Amount, GR Tax Amount, HU Tax Amount, IE Tax Amount, IT Tax Amount, LU Tax Amount,
MT Tax Amount, System Improvement Sublimit, Business Interruption Sublimit, NL Tax Amount,
PT Tax Amount, SK Tax Amount
```

This order is not enforced. It falls out of the NetSuite export and the fixed-position move in
step 6, so if the search gains or loses columns, the sublimits move.

## Output

One `.xlsx`, no index column: `AllianzSEAccountCurrentResults-<Month> <YYYY>.xlsx`.

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv`. Its
`Allianz - Sweden` row holds the sum of `Allianz Bound Premium` and the count of `Internal ID`.

# Running it in pipeui

Report in PipeUI: **`Allianz Sweden AC`** (Day 10). Run it from **Data → Allianz Sweden AC → Outputs →
Build output files**. Set it up once with `uv run finance-tools allianz-intl-bdx setup`.

**Inputs:** the NetSuite export (search 9851), the month's Masterfile (joined raw on
`Internal ID`), the `BDX Policy List` (for `Insurance Program` / `Multi-National Policy` when the Master lacks them), `Policy Query` (Snowflake), joined on `Coalition Policy Number`, for the 18 EU taxes and the
System Improvement / Business Interruption sublimits. It replaced the `Germany report for Allianz`
Looker on 2026-12-03.

**Steps** (function set `Allianz Sweden BDX`): `allianz_swe_master_gate` → `allianz_intl_relabel` →
`allianz_eu_tax_columns` → `allianz_sweden_fill_limits` → `allianz_intl_book` →
`allianz_eu_formats`, then a column select. There is no earned-premium blanking step, same as otc.

**Outputs:** four `.xlsx` books and a control file:

```
Allianz_Sweden_AccountCurrentResults - <M>.<YYYY> - Runoff.xlsx
Allianz_Sweden_AccountCurrentResults - <M>.<YYYY> - Sub1bn.xlsx
Allianz_Sweden_AccountCurrentResults - <M>.<YYYY> - 1bn+.xlsx
Allianz_Sweden_AccountCurrentResults - <M>.<YYYY> - IIP1bn+.xlsx
Allianz Sweden Control - <YYYY-MM>.csv      (sum of Allianz Bound Premium)
```

The first rule that fits decides the book. **IIP1bn+** is a `Multi-National Policy` = Yes, whatever
its date. **Runoff** means `Policy Effective Date` is before 9/1/2026. After that, **1bn+** is
`Insurance Program` = `Large Market` and **Sub1bn** is everything else, including blank.
`Arch Segment` isn't used. (The October 2026 send matches this rule; the old Arch Segment rule put
two extra rows on 1bn+.)

**Validations:** `CARRIER_VALIDATIONS.md` only covers Day 5 carriers, so it lists **no** check set
for Sweden, and the setup command attaches none.

> **Note: differences between otc and pipeui.**
> - **Taxes and sublimits come from Policy Query** (since 2026-12-03), not the Looker. Each
>   transaction gets its own Policy Query row (`External ID` = `NETSUITE_TRANSACTION_ID`) when that
>   row's `PREMIUM` ties to `Total Bound Premium`. Endorsements and cancellations aren't in Policy
>   Query, so they get the policy's row with a premium, and each tax is scaled by
>   `Total Bound Premium` ÷ `PREMIUM`. Checked against every October 2026 EU send: the only
>   differences were hand edits (Sweden 10057672, Slovenia).
> - **Sublimit check.** Setup attaches `allianz_sublimits_within_aggregate_limit`: each sublimit must
>   be no more than `Aggregate Total Limit`. A $0 transaction passes.
> - **The file is split** into Runoff / Sub1bn / 1bn+ / IIP1bn+ under new names. otc writes one file.
> - **Zero-premium rows** get `0` in every tax column in pipeui. otc keeps the Looker's value.
> - **Formats.** pipeui writes dates as `mm-dd-yy` text (`Retroactive Short Date` as `m/d/yyyy`) and
>   yes/no booleans as `Yes` / `No` (`TCPA` stays TRUE/FALSE). otc passes the export's text through.
> - **Gate.** pipeui keeps each `Internal ID` once and sorts by it.
> - Columns, column order and the `Phising Sublimit` pass-through are the same in both: 92 columns.
