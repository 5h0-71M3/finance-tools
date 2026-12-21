# Allianz France BDX Process

# Overview

Allianz, France entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : France`. This is a **Day 10**
monthly deliverable: one Excel file.

```
AllianzFRAccountCurrentResults-<Month name> <YYYY>.xlsx
```

The month and year come from **today minus 15 days**, not from today. If you build on 2026-11-12,
that lands on 2026-10-28, so the file is `AllianzFRAccountCurrentResults-October 2026.xlsx`. The
month is spelled out in full. Save it without a row-number / index column.

France is the one Allianz international file with a **fixed column order**. The script picks an
exact list of 109 columns in a set order, whatever order the NetSuite search hands over (step 7).
The Allianz UK Branch of GmbH file is built with this same France code.

> **Note:** Until commit `4bcc95a` (2026-10-09), the script filtered France on the **Denmark**
> subsidiary, so France transactions were dropped. Any France file built before that date is
> suspect.

> **Note:** These steps follow **otc** (`AllianzFranceBDX`, run from the Day 10 route). otc is the
> committed production build. finance-tools pipeui has a newer port (November 2026, not yet
> committed) that does the same formatting but also splits the file into three books and fills in
> France's own 9% tax. See [Running it in pipeui](#running-it-in-pipeui).

# Reports

## Netsuite

- **[Allianz France Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=10174&whence=)**
  (saved search 10174, exports as `AllianzFranceAccountCurrentResults<number>.csv`). This is the
  spine of the file. The current export has **89 columns**. Unlike Germany, it carries
  `Allianz Total Taxes & Levies`, and it spells the limits `Proof of Loss Preparation Expenses
  Sublimit`, `Phishing/Impersonation Repair` and `Breach Response Costs Sublimit`.

## Looker Reports

- **[Germany report for Allianz](https://thecoalitionworkshop.looker.com/looks/4440?toggle=fil,vis)**
  (look 4440). It now exports as `Germany report for Allianz (incl. Premium) <timestamp>`. This is
  the same export Germany, Denmark, Sweden and the UK Branch use.

  Only these **21 columns** are used, renamed as they come across. Everything else is ignored,
  including `Si Tax Amount (Local)` (Slovenia):

  | Looker column | Goes out as |
  |---|---|
  | `Netsuite ID` | `Netsuite ID` (the lookup key; it is not in the final column list, so it drops out in step 7) |
  | `At Tax Amount (Local)` | `AT Tax Amount` |
  | `Be Tax Amount (Local)` | `BE Tax Amount` |
  | `Bg Tax Amount (Local)` | `BG Tax Amount` |
  | `Cy Tax Amount (Local)` | `CY Tax Amount` |
  | `De Tax Amount (Local)` | `DE Tax Amount` |
  | `Dk Tax Amount (Local)` | `DK Tax Amount` |
  | `Es Tax Amount (Local)` | `ES Tax Amount` |
  | `Fi Tax Amount (Local)` | `FI Tax Amount` |
  | `Fr Tax Amount (Local)` | `FR Tax Amount` |
  | `Gr Tax Amount (Local)` | `GR Tax Amount` |
  | `Hu Tax Amount (Local)` | `HU Tax Amount` |
  | `Ie Tax Amount (Local)` | `IE Tax Amount` |
  | `It Tax Amount (Local)` | `IT Tax Amount` |
  | `Lu Tax Amount (Local)` | `LU Tax Amount` |
  | `Mt Tax Amount (Local)` | `MT Tax Amount` |
  | `Nl Tax Amount (Local)` | `NL Tax Amount` |
  | `Pt Tax Amount (Local)` | `PT Tax Amount` |
  | `Sk Tax Amount (Local)` | `SK Tax Amount` |
  | `System Improvement Sublimit (Local)` | `System Improvement Sublimit` |
  | `Business Interruption Sublimit (Local)` | `Business Interruption Sublimit` |

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), go from the Account Current's
  **`Internal ID`** to the Looker's **`Netsuite ID`**. Check for duplicate `Netsuite ID` values
  first. The script would duplicate the Account Current row.

  The Looker does **not** carry France's own tax for a French policy, and otc does not add it. See
  the pipeui note.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  the Account Current folder for the month (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`). If the Day 10 run cannot find the Masterfile there, it falls back
  to the previous month's folder.

  This is a **row filter that you apply last** (step 9). On the Master tab, keep only the rows where
  **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : France`.

  The row's subsidiary is its `Policy Subsidiary`. Where that is blank or `0`, use that row's
  `Subsidiary [Agency Customer]` instead.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **Blank out `Total Earned Premium` and `Total Unearned Premium`.** Keep both headers and clear
   every value under them.

2. **Look up the Germany report for Allianz** on `Internal ID` → `Netsuite ID`, bringing across the
   21 columns in the Reports table and renaming them as shown. Rows with no match come across blank.

3. **Clean the 18 tax columns** (`AT Tax Amount` through `SK Tax Amount`). On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs and thousands commas.
   3. **Keep the decimals.**
   4. **Sign alignment.** Take the absolute value, then make it negative when that row's
      `Total Bound Premium` is negative. A premium of exactly 0 leaves the tax positive.

   `Allianz Total Taxes & Levies` comes from NetSuite and is **not** touched.

4. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else is left as it is. There is no binder edit pass.

5. **Clean the 32 limit columns:**

   ```
   Aggregate Total Limit, Total Limit, Allianz Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Breach Response Costs Sublimit, Cyber Extortion,
   Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
   BI/PD - First Party, Pollution, Systems Integrity Restoration, Computer Replacement,
   Technology E&O, Service Fraud, Proof of Loss Preparation Expenses Sublimit,
   Court Attendance Sublimit, Criminal Reward Sublimit, Funds Transfer Liability Sublimit,
   Invoice Manipulation Sublimit, Reputational Harm Loss,
   Crisis Management and Public Relationship, Business Interruption And Extra Expense,
   MPL Sublimit, Business Interruption Sublimit, System Improvement Sublimit
   ```

   On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas. The Looker sublimits arrive as
      text like `500,000`.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the sign of that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   **`Phishing/Impersonation Repair` is not on the list.** It goes out exactly as NetSuite has it,
   so a blank stays blank. pipeui does the same.

   **No quota share is applied to any limit.** `Total Limit` is cleaned and, unlike Germany and
   Denmark, it **stays** in the file.

6. **No percentage, date or premium reformatting.** Percentages go out as NetSuite exports them
   (e.g. `100.0%`). Dates stay as NetSuite's `mm-dd-yy` text. The Allianz premium and commission
   columns are not touched.

7. **Put the columns in the fixed order and drop everything else.** Rebuild the sheet with exactly
   these 109 columns, in this order. Anything not on the list, including `Netsuite ID`, is dropped.
   If any of these is missing from your sheet, stop: the script errors out on a missing column
   rather than leaving it blank.

   ```
   Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Module, Full Policy,
   Coalition Policy Number, Policy Effective Date, Policy Expiration Date,
   Transaction Effective Date, Transaction Type, Transaction Description,
   Transaction Effective (Bind) Date, Aggregate Total Limit, Total Limit, Allianz Quota Share %,
   Allianz Limit of Liability, SIR / Attachment Point, Total Bound Premium,
   Allianz Bound Premium, Allianz Total Taxes & Levies, Total Earned Premium,
   Total Unearned Premium, Coalition Commission %, Allianz Commission to Coalition,
   Allianz Net Premium, Broker, Broker Address, Broker City, Broker State, Broker Zip Code,
   Broker Reported License Number, Reported License Entity / Individual,
   Coalition Secondary Review, Carrier Referral, Account Current Month End, Current Month End,
   Policy Status Indicator, Comments, Insured Address Line 1, Insured Address Line 2,
   Insured City, Insured State, Insured Zip Code, Revenue, Gross Profit / Net Revenue, Industry,
   GICS Code, Network and Information Security, Regulatory Fines and Penalties,
   Multimedia Content, PCI Fines and Assessments, Breach Response,
   Crisis Management and Public Relationship, Cyber Extortion,
   Business Interruption And Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
   Computer Replacement, Technology E&O, Service Fraud, Reputational Harm Loss,
   Proof of Loss Preparation Expenses Sublimit, Invoice Manipulation Sublimit,
   Phishing/Impersonation Repair, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
   Court Attendance Sublimit, MPL Sublimit, Breach Response Costs Sublimit,
   Systems Integrity Restoration, Business Interruption Sublimit, System Improvement Sublimit,
   Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market, Retroactive Date,
   Renewal of Policy, Currency, Retroactive Short Date, Extended Reporting Period,
   ERP Tail Date, Country, Primary Carrier, Excess Layer, AT Tax Amount, BE Tax Amount,
   BG Tax Amount, CY Tax Amount, DE Tax Amount, DK Tax Amount, ES Tax Amount, FI Tax Amount,
   FR Tax Amount, GR Tax Amount, HU Tax Amount, IE Tax Amount, IT Tax Amount, LU Tax Amount,
   MT Tax Amount, NL Tax Amount, PT Tax Amount, SK Tax Amount
   ```

8. **Then move the two sublimits.** After the reorder, the script moves
   `System Improvement Sublimit` to column 89 (counting from 1) and then
   `Business Interruption Sublimit` to column 90. Moving the second one shifts the first back one,
   so they end up split around `Primary Carrier`:

   ```
   … ERP Tail Date, Country, System Improvement Sublimit, Primary Carrier,
   Business Interruption Sublimit, Excess Layer, AT Tax Amount, …
   ```

   That split is correct, and the September 2026 send has it. See the final column order below.

9. **Apply the Master File filter.** Do this last. The two conditions and the matching are in the
   Master File section of Reports.

10. **Save as `.xlsx`**, with no index column, under the filename from the Overview.

# Renames and Deletions

## Renames

The 21 Looker columns are renamed as they come across (table in Reports). There are no other
renames.

## Deletions

- Every column not on the step 7 list, including `Netsuite ID`.
- The values of `Total Earned Premium` and `Total Unearned Premium` (step 1).
- Everything filtered out by the Master File gate (step 9).

## Final column order (109 columns)

```
Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Module, Full Policy,
Coalition Policy Number, Policy Effective Date, Policy Expiration Date, Transaction Effective Date,
Transaction Type, Transaction Description, Transaction Effective (Bind) Date, Aggregate Total Limit,
Total Limit, Allianz Quota Share %, Allianz Limit of Liability, SIR / Attachment Point,
Total Bound Premium, Allianz Bound Premium, Allianz Total Taxes & Levies, Total Earned Premium,
Total Unearned Premium, Coalition Commission %, Allianz Commission to Coalition,
Allianz Net Premium, Broker, Broker Address, Broker City, Broker State, Broker Zip Code,
Broker Reported License Number, Reported License Entity / Individual, Coalition Secondary Review,
Carrier Referral, Account Current Month End, Current Month End, Policy Status Indicator, Comments,
Insured Address Line 1, Insured Address Line 2, Insured City, Insured State, Insured Zip Code,
Revenue, Gross Profit / Net Revenue, Industry, GICS Code, Network and Information Security,
Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments, Breach Response,
Crisis Management and Public Relationship, Cyber Extortion, Business Interruption And Extra Expense,
Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
BI/PD - First Party, Pollution, Computer Replacement, Technology E&O, Service Fraud,
Reputational Harm Loss, Proof of Loss Preparation Expenses Sublimit, Invoice Manipulation Sublimit,
Phishing/Impersonation Repair, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
Court Attendance Sublimit, MPL Sublimit, Breach Response Costs Sublimit,
Systems Integrity Restoration, Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market,
Retroactive Date, Renewal of Policy, Currency, Retroactive Short Date, Extended Reporting Period,
ERP Tail Date, Country, System Improvement Sublimit, Primary Carrier,
Business Interruption Sublimit, Excess Layer, AT Tax Amount, BE Tax Amount, BG Tax Amount,
CY Tax Amount, DE Tax Amount, DK Tax Amount, ES Tax Amount, FI Tax Amount, FR Tax Amount,
GR Tax Amount, HU Tax Amount, IE Tax Amount, IT Tax Amount, LU Tax Amount, MT Tax Amount,
NL Tax Amount, PT Tax Amount, SK Tax Amount
```

## Output

One `.xlsx`, no index column: `AllianzFRAccountCurrentResults-<Month> <YYYY>.xlsx`.

## Anything else

**Tie out against the control file.** The Day 10 run writes `Day 10 Control - <today>.csv`. Its
`Allianz - France` row holds the sum of `Allianz Bound Premium` and the count of `Internal ID`.

# Running it in pipeui

Report in PipeUI: **`Allianz France AC`** (Day 10). Run it from **Data → Allianz France AC → Outputs →
Build output files**. Set it up once with `uv run finance-tools allianz-intl-bdx setup`.

**Inputs:** the NetSuite export (search 10174), the month's Masterfile (joined raw on
`Internal ID`), the `BDX Policy List` (for `Insurance Program` / `Multi-National Policy` when the Master lacks them), `Policy Query` (Snowflake), joined on `Coalition Policy Number`, for the 18 EU taxes and the
System Improvement / Business Interruption sublimits. It replaced the `Germany report for Allianz`
Looker on 2026-12-03.

**Steps** (function set `Allianz France BDX`): `allianz_fra_master_gate` → `allianz_intl_relabel` →
`allianz_eu_tax_columns` → `allianz_fra_french_tax` → `allianz_france_fill_limits` →
`allianz_blank_earned_premium` → `allianz_intl_book` → `allianz_eu_formats`, then a column select
that gives the same 109 columns in the same order as above.

**Outputs:** four `.xlsx` books and a control file:

```
Allianz_France_AccountCurrentResults - <M>.<YYYY> - Runoff.xlsx
Allianz_France_AccountCurrentResults - <M>.<YYYY> - Sub1bn.xlsx
Allianz_France_AccountCurrentResults - <M>.<YYYY> - 1bn+.xlsx
Allianz_France_AccountCurrentResults - <M>.<YYYY> - IIP1bn+.xlsx
Allianz France Control - <YYYY-MM>.csv      (sum of Allianz Bound Premium)
```

The first rule that fits decides the book. **IIP1bn+** is a `Multi-National Policy` = Yes, whatever
its date. **Runoff** means `Policy Effective Date` is before 9/1/2026. After that, **1bn+** is
`Insurance Program` = `Large Market` and **Sub1bn** is everything else, including blank.
`Arch Segment` isn't used.

**Validations:** `CARRIER_VALIDATIONS.md` only covers Day 5 carriers, so it lists **no** check set
for France, and the setup command attaches none.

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
> - **French tax.** pipeui fills France's own tax: on a row where every tax column is 0 and the
>   premium is not 0, `FR Tax Amount` = 9% × `Total Bound Premium`, rounded to the cent. Its notes
>   say the sends were filled that way by hand: all 7 September 2026 rows, and 2 of 3 August 2026
>   rows. otc leaves those rows at 0. If you build by hand from the otc steps, expect to have to
>   add this.
> - **Zero-premium rows** get `0` in every tax column in pipeui.
> - **Formats.** pipeui writes dates as `mm-dd-yy` text (`Retroactive Short Date` as `m/d/yyyy`) and
>   yes/no booleans as `Yes` / `No` (`TCPA` stays TRUE/FALSE). otc passes the export's text through.
> - **Gate.** pipeui keeps each `Internal ID` once and sorts by it.
> - The sent September 2026 file later had a `Segment` column added by hand (October 28).
>   Neither build produces it.
