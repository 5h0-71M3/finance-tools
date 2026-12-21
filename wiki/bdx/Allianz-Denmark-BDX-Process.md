# Allianz Denmark BDX Process

# Overview

Allianz, Denmark entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : Denmark`. This is a
**Day 5** monthly deliverable: one Excel file.

```
AllianzDenmarkAccountCurrentResults-<Month name> <YYYY>.xlsx
```

The month and year come from **today minus 15 days**, not from today. If you build on 2026-11-05,
that lands on 2026-10-21, so the file is
`AllianzDenmarkAccountCurrentResults-October 2026.xlsx`. The month is spelled out in full. Save it
without a row-number / index column.

Denmark is built almost exactly like Germany. The one real difference is that Denmark's NetSuite
search already carries the two sublimit columns, and that changes what the Looker lookup does (see
step 2).

> **Note:** These steps follow **otc** (`AllianzDenmarkBDX`, run from the Day 5 route). otc is the
> committed production build. finance-tools pipeui has a newer port (November 2026, not yet
> committed) that does the same formatting but also splits the file into three books and fills in
> Denmark's own 1.1% tax. See [Running it in pipeui](#running-it-in-pipeui).

# Reports

## Netsuite

- **[Allianz Denmark Account Current v2](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=10110&whence=)**
  (saved search 10110, exports as `AllianzDenmarkAccountCurrentv2Results<number>.csv`). This is the
  spine of the file. Use the **v2** search. The older Denmark search (9850,
  `AllianzDenmarkAccountCurrentResults`) is still listed in the route notes, but the Day 5 build
  does not read it. The current v2 export has **90 columns**. Its last two are
  `System Improvement Sublimit` and `Business Interruption Sublimit`. In the 2026-11-04 export both
  were empty on every row.

## Looker Reports

- **[Germany report for Allianz](https://thecoalitionworkshop.looker.com/looks/4440?toggle=fil,vis)**
  (look 4440). It now exports as `Germany report for Allianz (incl. Premium) <timestamp>`. This is
  the same export Germany uses. The route notes say: *add Denmark to the search if Denmark is
  missing.*

  The script picks these **21 columns** and renames them. Everything else in the export is ignored,
  including `Si Tax Amount (Local)` (Slovenia):

  | Looker column | Comes across as |
  |---|---|
  | `Netsuite ID` | `Netsuite ID` (the lookup key, deleted at the end) |
  | `At Tax Amount (Local)` … `Sk Tax Amount (Local)` (18 columns) | `AT Tax Amount` … `SK Tax Amount` — the two-letter country code in capitals, `(Local)` dropped |
  | `System Improvement Sublimit (Local)` | `System Improvement Sublimit_looker` (see step 2) |
  | `Business Interruption Sublimit (Local)` | `Business Interruption Sublimit_looker` (see step 2) |

  The 18 tax columns are AT, BE, BG, CY, DE, DK, ES, FI, FR, GR, HU, IE, IT, LU, MT, NL, PT, SK.

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), go from the Account Current's
  **`Internal ID`** to the Looker's **`Netsuite ID`**. Check for duplicate `Netsuite ID` values
  first. The script would duplicate the Account Current row, where an Xlookup only takes the first
  match.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  that month's Account Current folder (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`).

  This is a **row filter that you apply last** (step 9), not a column lookup. On the Master tab,
  keep only the rows where **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH : Denmark`.

  The row's subsidiary is its `Policy Subsidiary`. Where that is blank or `0`, use that row's
  `Subsidiary [Agency Customer]` instead.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **Blank out `Total Earned Premium` and `Total Unearned Premium`.** Keep both headers and clear
   every value under them.

2. **Look up the Germany report for Allianz** on `Internal ID` → `Netsuite ID`. Bring across
   `Netsuite ID`, the 18 tax columns, and the two Looker sublimits.

   **The sublimit name clash.** The NetSuite report already has `System Improvement Sublimit` and
   `Business Interruption Sublimit`. The script keeps the **NetSuite** columns under those names
   and brings the Looker's in with a suffix, as `System Improvement Sublimit_looker` and
   `Business Interruption Sublimit_looker`, at the far right of the file. Do the same. Everything
   below (cleaning, moving) works on the **NetSuite** sublimits. The two `_looker` columns are
   never cleaned and go out exactly as the Looker has them (text like `500,000`, or blank).

   > **Note:** So the populated Looker sublimit values only reach the file through the `_looker`
   > columns, and the cleaned `System Improvement Sublimit` / `Business Interruption Sublimit`
   > columns come out as `0` whenever NetSuite has them blank, which was every row in the
   > 2026-11-04 export. That looks unintended, but it is what the script ships. pipeui does the
   > same for the named columns but drops the `_looker` pair (see the pipeui section).

3. **Clean the 18 tax columns** (`AT Tax Amount` through `SK Tax Amount`). On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs and thousands commas.
   3. **Keep the decimals.**
   4. **Sign alignment.** Take the absolute value, then make it negative when that row's
      `Total Bound Premium` is negative. A premium of exactly 0 leaves the tax positive.

   The Looker does **not** carry Denmark's own tax for a Danish policy, and otc does not add it. A
   Danish policy with no other tax comes out with `0` in every tax column. See the pipeui note.

4. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else is left as it is. There is no binder edit pass.

5. **Clean the 33 limit columns:**

   ```
   Aggregate Total Limit, Total Limit, Allianz Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Cyber Extortion, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Systems Integrity Restoration, Computer Replacement, Technology E&O,
   Service Fraud, Court Attendance Sublimit, Criminal Reward Sublimit,
   Funds Transfer Liability Sublimit, Invoice Manipulation Sublimit, Reputational Harm Loss,
   Crisis Management and Public Relationship, Business Interruption And Extra Expense,
   Proof of Loss Preparation Expenses, Phising Sublimit, MPL Sublimit, Breach Response Cost,
   Business Interruption Sublimit, System Improvement Sublimit
   ```

   (`Phising Sublimit` is spelled that way in the report. Leave it. The last two are the
   **NetSuite** sublimits, not the `_looker` ones.)

   On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the sign of that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   **No quota share is applied to any limit.**

6. **Move the two sublimits.** Put `System Improvement Sublimit` and then
   `Business Interruption Sublimit` straight after `Systems Integrity Restoration`, in front of
   `AT Tax Amount`. In the final file they are columns 88 and 89. The two `_looker` columns stay at
   the far right.

7. **Delete `Total Limit` and `Netsuite ID`.**

8. **No percentage, date or premium reformatting.** Percentages go out as NetSuite exports them
   (e.g. `100.0%`). Dates stay as NetSuite's `mm-dd-yy` text. The Allianz premium and commission
   columns are not touched.

9. **Apply the Master File filter.** Do this last. The two conditions and the matching are in the
   Master File section of Reports.

10. **Save as `.xlsx`**, with no index column, under the filename from the Overview.

# Renames and Deletions

## Renames

The Looker columns are renamed as they come across (table in Reports), and the two Looker
sublimits get the `_looker` suffix (step 2). There are no other renames.

## Deletions

- `Total Limit` and `Netsuite ID` (step 7).
- The values of `Total Earned Premium` and `Total Unearned Premium` (step 1).
- Every Looker column not in the table.
- Everything filtered out by the Master File gate (step 9).

## Final column order (109 columns)

```
Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Module, Full Policy,
Coalition Policy Number, Policy Effective Date, Policy Expiration Date, Transaction Effective Date,
Transaction Type, Transaction Description, Transaction Effective (Bind) Date, Aggregate Total Limit,
Allianz Quota Share %, Allianz Limit of Liability, SIR / Attachment Point, Total Bound Premium,
Allianz Bound Premium, Total Earned Premium, Total Unearned Premium, Coalition Commission %,
Allianz Commission to Coalition, Allianz Net Premium, Broker, Broker Address, Broker City,
Broker State, Broker Zip Code, Broker Reported License Number, Reported License Entity / Individual,
Coalition Secondary Review, Carrier Referral, Account Current Month End, Current Month End,
Policy Status Indicator, Comments, Insured Address Line 1, Insured Address Line 2, Insured City,
Insured State, Insured Zip Code, Revenue, Gross Profit / Net Revenue, Industry, GICS Code,
Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market, Retroactive Date,
Renewal of Policy, Currency, Retroactive Short Date, Extended Reporting Period, ERP Tail Date,
Country, Primary Carrier, Excess Layer, Network and Information Security,
Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments, Breach Response,
Crisis Management and Public Relationship, Cyber Extortion, Business Interruption And Extra Expense,
Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
BI/PD - First Party, Pollution, Computer Replacement, Technology E&O, Service Fraud,
Reputational Harm Loss, Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit,
Phising Sublimit, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
Court Attendance Sublimit, MPL Sublimit, Breach Response Cost, Systems Integrity Restoration,
System Improvement Sublimit, Business Interruption Sublimit, AT Tax Amount, BE Tax Amount,
BG Tax Amount, CY Tax Amount, DE Tax Amount, DK Tax Amount, ES Tax Amount, FI Tax Amount,
FR Tax Amount, GR Tax Amount, HU Tax Amount, IE Tax Amount, IT Tax Amount, LU Tax Amount,
MT Tax Amount, NL Tax Amount, PT Tax Amount, SK Tax Amount,
System Improvement Sublimit_looker, Business Interruption Sublimit_looker
```

The order follows the NetSuite export and is not enforced.

## Output

One `.xlsx`, no index column: `AllianzDenmarkAccountCurrentResults-<Month> <YYYY>.xlsx`.

## Anything else

**Tie out against the control file.** The Day 5 run writes `Day 5 Control - <today>.csv`. Its
`Allianz - Denmark` row holds the sum of `Allianz Bound Premium` and the count of `Internal ID`.

# Running it in pipeui

Report in PipeUI: **`Allianz Denmark AC`** (Day 5). It reads the v2 search
(`AllianzDenmarkAccountCurrentv2Results`). Run it from **Data → Allianz Denmark AC → Outputs → Build
output files**. Set it up once with `uv run finance-tools allianz-intl-bdx setup`.

**Inputs:** the NetSuite v2 export, the month's Masterfile (joined raw on `Internal ID`), the
`BDX Policy List` (for `Insurance Program` / `Multi-National Policy` when the Master lacks them), `Policy Query` (Snowflake), joined on `Coalition Policy Number`, for the 18 EU taxes and the
System Improvement / Business Interruption sublimits. It replaced the `Germany report for Allianz`
Looker on 2026-12-03.

**Steps** (function set `Allianz Denmark BDX`): `allianz_dnk_master_gate` → `allianz_intl_relabel` →
`allianz_eu_tax_columns` → `allianz_dnk_danish_tax` → `allianz_eu_fill_limits` →
`allianz_blank_earned_premium` → `allianz_intl_book` → `allianz_eu_formats`, then a column select.

**Outputs:** four `.xlsx` books and a control file:

```
Allianz_Denmark_AccountCurrentResults - <M>.<YYYY> - Runoff.xlsx
Allianz_Denmark_AccountCurrentResults - <M>.<YYYY> - Sub1bn.xlsx
Allianz_Denmark_AccountCurrentResults - <M>.<YYYY> - 1bn+.xlsx
Allianz_Denmark_AccountCurrentResults - <M>.<YYYY> - IIP1bn+.xlsx
Allianz Denmark Control - <YYYY-MM>.csv      (sum of Allianz Bound Premium)
```

The first rule that fits decides the book. **IIP1bn+** is a `Multi-National Policy` = Yes, whatever
its date. **Runoff** means `Policy Effective Date` is before 9/1/2026. After that, **1bn+** is
`Insurance Program` = `Large Market` and **Sub1bn** is everything else, including blank.
`Arch Segment` isn't used.

**Validations:** the same Germany/Denmark set in `CARRIER_VALIDATIONS.md`
(`allianz_commission_rate_matches_google_sheet`, bound / net / commission premium checks, limit
signature, `transaction_id_is_nan`). The setup command doesn't attach them, so attach them in the
app. The multi-column ones won't run until pipeui supports multi-column binding.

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
> - **Danish tax.** pipeui fills Denmark's own tax: on a row where every tax column is 0 and the
>   premium is not 0, `DK Tax Amount` = 1.1% × `Total Bound Premium`, rounded to the cent. Its notes
>   say every Denmark send was filled that way by hand: August and September 2026 in
>   `DK Tax Amount`, though October 2026 put it under `DE Tax Amount`. otc leaves those rows at 0.
>   If you build by hand from the otc steps, expect to have to add this.
> - **No `_looker` columns.** pipeui's file is 107 columns, without
>   `System Improvement Sublimit_looker` / `Business Interruption Sublimit_looker`. Like otc, it
>   keeps NetSuite's own sublimit values in the named columns.
> - **Zero-premium rows** get `0` in every tax column in pipeui.
> - **Formats.** pipeui writes dates as `mm-dd-yy` text (`Retroactive Short Date` as `m/d/yyyy`) and
>   yes/no booleans as `Yes` / `No` (`TCPA` stays TRUE/FALSE).
> - **Gate.** pipeui keeps each `Internal ID` once and sorts by it.
> - **Commission check.** The Allianz commission validation tests the Allianz **US** rates
>   (30% / 31% around 11/1/2024). Treat a failure as something to check, not proof of an error.
