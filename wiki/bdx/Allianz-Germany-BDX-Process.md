# Allianz Germany BDX Process

# Overview

Allianz, Germany entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH` — exactly that value, **not**
its Denmark / France / Sweden children, which each have their own file. This is a **Day 5** monthly
deliverable: one Excel file.

```
AllianzDEAccountCurrentResults-<Month name> <YYYY>.xlsx
```

The month and year come from **today minus 15 days**, not from today. If you build on 2026-11-05,
that lands on 2026-10-21, so the file is `AllianzDEAccountCurrentResults-October 2026.xlsx`. The
month is spelled out in full. Save it without a row-number / index column.

> **Note:** These steps follow **otc** (`AllianzGermanyBDX`, run from the Day 5 route). otc is the
> committed production build. finance-tools pipeui has a newer port (November 2026, not yet
> committed) that does the same formatting but also splits the file into three books and fills a
> few things the sent files had been fixing by hand. See
> [Running it in pipeui](#running-it-in-pipeui) for what it does differently.

# Reports

## Netsuite

- **[Allianz Germany Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=9002&whence=)**
  (saved search 9002, exports as `AllianzGERAccountCurrentResults<number>.csv`). This is the spine
  of the file. Every other report gets looked up onto it, and its column order becomes the delivered
  column order. The current export has **88 columns**. It has **no** `System Improvement Sublimit`
  or `Business Interruption Sublimit` columns of its own. Those come from Looker.

## Looker Reports

- **[Germany report for Allianz](https://thecoalitionworkshop.looker.com/looks/4440?toggle=fil,vis)**
  (look 4440). It now exports as `Germany report for Allianz (incl. Premium) <timestamp>`, because
  the look was renamed in October 2026. It supplies the EU tax columns and the two sublimits. The
  route notes say: *add Denmark to the search if Denmark is missing*, because the same export also
  feeds Denmark, France, Sweden and the UK Branch.

  Only these **21 columns** are used. Everything else in the export is ignored, including
  `Si Tax Amount (Local)` (Slovenia) and all the `.. Premium Amount` columns. Each one is renamed
  as it comes across:

  | Looker column | Goes out as |
  |---|---|
  | `Netsuite ID` | `Netsuite ID` (the lookup key, deleted at the end) |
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
  **`Internal ID`** to the Looker's **`Netsuite ID`**. The key has a different name on each side.

  Watch for duplicates. If a `Netsuite ID` appears more than once, the script duplicates the
  Account Current row. An Xlookup would just take the first match. Check for duplicate
  `Netsuite ID` values before you do the lookup. The 2026-11-04 export had none.

  > **Note:** The script was changed (uncommitted, November 2026) to read the `(Local)` column
  > names above. For Germany only, it skips that column pick if the Looker is missing any of them,
  > but the very next step still needs `AT Tax Amount` and the rest, so in practice an export with
  > the old names (without `(Local)`) fails either way. Make sure you have the `(Local)` export.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  that month's Account Current folder (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`).

  This is **not** a column lookup. It is a **row filter that you apply last** (step 9). On the
  Master tab, keep only the rows where **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Germany GmbH`.

  The row's subsidiary is its `Policy Subsidiary`. Where `Policy Subsidiary` is blank or `0`, use
  that row's `Subsidiary [Agency Customer]` instead. This fallback was added 2026-11-09. Older
  Masterfiles that only have `Subsidiary [Agency Customer]` use that column.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **Blank out `Total Earned Premium` and `Total Unearned Premium`.** Keep both headers and clear
   every value under them. They go out empty.

2. **Look up the Germany report for Allianz** on `Internal ID` → `Netsuite ID`, bringing across the
   21 columns in the Reports table and renaming them as shown. Rows with no match come across blank.

3. **Clean the 18 tax columns** (`AT Tax Amount` through `SK Tax Amount`). On each one:

   1. Blank cells become `0`, so a row with no Looker match gets `0` in every tax column.
   2. Strip out `$` signs and thousands commas.
   3. **Keep the decimals.** These are money, not limits.
   4. **Sign alignment.** Take the absolute value, then make it negative when that row's
      `Total Bound Premium` is negative. A premium of exactly 0 leaves the tax positive.

   Do not touch the two sublimit columns here. They get cleaned with the limits in step 5.

4. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything that is not `soft delete` is left exactly as it is. There is **no** binder edit pass
   on this file.

5. **Clean the 33 limit columns.** These are the limit columns the script finds on this file:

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

   (`Phising Sublimit` is spelled that way in the NetSuite report. Leave it.)

   On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas. The Looker sublimits arrive as
      text like `500,000`, which becomes `500000`.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes
      `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   The row's premium decides the sign, not the sign the limit arrived with. Because the `-` cleanup
   in part 3 replaces minus signs, a text `-5,000` becomes `05000` and then takes the premium's sign.

   **No quota share is applied to any limit.** The limits go out as NetSuite has them.

   The script also looks for seven other names that are not on this file (`Breach Response Costs
   Sublimit`, `Crisis Management and Public`, `Business Interruption And Extra`,
   `Proof of Loss Preparation Expenses Sublimit`, `Phishing Sublimit`, `Breach Response Costs`,
   `System Integrity Restoration`) and skips them without a message. Do not add them.

6. **Move the two sublimits.** Put `System Improvement Sublimit` and then
   `Business Interruption Sublimit` straight after `Systems Integrity Restoration`, in front of
   `AT Tax Amount`. In the final file they are columns 88 and 89.

7. **Delete `Total Limit` and `Netsuite ID`.** `Total Limit` was cleaned in step 5 and is then
   dropped anyway.

8. **No percentage, date or premium reformatting.** `Allianz Quota Share %` and
   `Coalition Commission %` go out as NetSuite exports them (e.g. `100.0%`). Dates stay as
   NetSuite's text (e.g. `09-01-24`), so don't let Excel turn them into real dates. `Total Bound Premium`,
   `Allianz Bound Premium`, `Allianz Commission to Coalition` and `Allianz Net Premium` are not
   touched.

9. **Apply the Master File filter.** Do this last, after all the formatting above. The two
   conditions and the `Internal ID` matching are described in the Master File section of Reports.

10. **Save as `.xlsx`**, with no index column, under the filename from the Overview.

# Renames and Deletions

## Renames

The 21 Looker columns are renamed as they come across (table in Reports). There are no other
renames.

## Deletions

- `Total Limit` and `Netsuite ID` (step 7).
- The values (not the headers) of `Total Earned Premium` and `Total Unearned Premium` (step 1).
- Every Looker column not in the table.
- Everything filtered out by the Master File gate (step 9).

## Final column order (107 columns)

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
MT Tax Amount, NL Tax Amount, PT Tax Amount, SK Tax Amount
```

The order is the NetSuite export's order, plus the Looker columns, after steps 6-7. It is not
enforced. If the saved search changes, the layout changes with it and nothing will flag that.

## Output

One `.xlsx`, no index column: `AllianzDEAccountCurrentResults-<Month> <YYYY>.xlsx`.

## Anything else

**Tie out against the control file.** The Day 5 run writes `Day 5 Control - <today>.csv`. Its
`Allianz - Germany` row holds the sum of `Allianz Bound Premium` and the count of `Internal ID` for
this file.

# Running it in pipeui

Report in PipeUI: **`Allianz Germany AC`** (Day 5). Run it from **Data → Allianz Germany AC → Outputs
→ Build output files**. Set it up once with `uv run finance-tools allianz-intl-bdx setup`.

**Inputs:** the NetSuite export (search 9002). The month's Masterfile, joined raw on
`Internal ID`. The `BDX Policy List`, which supplies `Insurance Program` / `Multi-National Policy`
when the Masterfile doesn't have them.
`Policy Query` (Snowflake), joined on `Coalition Policy Number`, for the 18 EU taxes and the
System Improvement / Business Interruption sublimits. It replaced the `Germany report for Allianz`
Looker on 2026-12-03.

**Steps** (function set `Allianz Germany BDX`): `allianz_deu_master_gate` → `allianz_intl_relabel` →
`allianz_eu_tax_columns` → `allianz_eu_fill_limits` → `allianz_blank_earned_premium` →
`allianz_intl_book` → `allianz_eu_formats`, then a column select.

**Outputs:** four `.xlsx` files, one per book, and a control file:

```
Allianz_Germany_AccountCurrentResults - <M>.<YYYY> - Runoff.xlsx
Allianz_Germany_AccountCurrentResults - <M>.<YYYY> - Sub1bn.xlsx
Allianz_Germany_AccountCurrentResults - <M>.<YYYY> - 1bn+.xlsx
Allianz_Germany_AccountCurrentResults - <M>.<YYYY> - IIP1bn+.xlsx
Allianz Germany Control - <YYYY-MM>.csv      (sum of Allianz Bound Premium)
```

The book is set by the first rule that fits. **IIP1bn+** is a `Multi-National Policy` = Yes,
whatever its date. **Runoff** means `Policy Effective Date` is before 9/1/2026. Otherwise it is
**1bn+** when `Insurance Program` is `Large Market` and **Sub1bn** when it is anything else,
including blank. `Insurance Program` comes from the Master, else the export's own column, else the
Policy List; `Multi-National Policy` from the Master, else the Policy List. `Arch Segment` isn't used.

**Validations:** `CARRIER_VALIDATIONS.md` lists the Germany/Denmark set:
`allianz_commission_rate_matches_google_sheet`, `validate_carrier_bound_premium`,
`validate_carrier_net_premium`, `validate_carrier_commission_to_coalition`,
`validate_limit_signature_matches_tbp`, `transaction_id_is_nan`. The setup command does not attach
them, so you attach them in the app. The multi-column ones (bound / net / commission / limit) will
not run until pipeui can bind more than one column per validation.

> **Note: differences between otc and pipeui.**
> - **Taxes and sublimits come from Policy Query** (since 2026-12-03), not the Looker. Each
>   transaction gets its own Policy Query row (`External ID` = `NETSUITE_TRANSACTION_ID`) when that
>   row's `PREMIUM` ties to `Total Bound Premium`. Endorsements and cancellations aren't in Policy
>   Query, so they get the policy's row with a premium, and each tax is scaled by
>   `Total Bound Premium` ÷ `PREMIUM`. Checked against every October 2026 EU send: the only
>   differences were hand edits (Sweden 10057672, Slovenia).
> - **Sublimit check.** Setup attaches `allianz_sublimits_within_aggregate_limit`: each sublimit must
>   be no more than `Aggregate Total Limit`. A $0 transaction passes.
> - **The file is split.** pipeui writes four books, Runoff / Sub1bn / 1bn+ / IIP1bn+, under new names. otc
>   writes one file. The October 2026 send (11/6) went out split.
> - **Slovenia.** pipeui adds an `SL Tax Amount` column at the end. Policy Query has no Slovenian
>   tax, so it is **blank** for now (the user's call, 2026-12-03); fill it by hand if a policy has
>   one. otc ignores Slovenia, so its file is 107 columns and pipeui's is 108.
> - **Zero-premium rows.** pipeui forces every tax column to `0` where `Total Bound Premium` is 0.
>   otc keeps whatever its Looker lookup has, signed positive. In October 2026, four Germany rows had the
>   Looker repeat the policy's tax on a $0 transaction.
> - **Formats.** pipeui writes dates back as `mm-dd-yy` text (`Retroactive Short Date` as
>   `m/d/yyyy`). Yes/no columns it read as booleans go out as `Yes` / `No`, except `TCPA`, which stays
>   TRUE/FALSE. otc passes the export's text through untouched.
> - **Gate.** pipeui keeps each `Internal ID` once and sorts by `Internal ID`. otc keeps every
>   Account Current row whose `Internal ID` passes.
> - **Commission check.** `allianz_commission_rate_matches_google_sheet` tests the **Allianz US**
>   rates: 30% before 11/1/2024, 31% after. Nothing in either codebase gives a Germany-specific
>   rate, so treat a failure there as something to check, not proof of an error.
