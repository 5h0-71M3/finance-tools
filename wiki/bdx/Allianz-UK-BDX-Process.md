# Allianz UK BDX Process

# Overview

Allianz, UK entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition Risk Solutions Ltd.`. This is a
**Day 5** monthly deliverable, and it is **two** Excel files built from the same source in the same
pass, split on `Market`:

```
AllianzAccountUKCurrentResults - <M>.<YYYY> - Primary.xlsx
AllianzAccountUKCurrentResults - <M>.<YYYY> - Excess.xlsx
```

Note the word order, `AllianzAccount`**`UK`**`Current`. It is not the same as the NetSuite export
(`AllianzUKAccountCurrentResults`). The month is a plain number with **no leading zero**, and it
comes from **today minus 15 days**. If you build on 2026-11-05, that lands on 2026-10-21, so the
files are `AllianzAccountUKCurrentResults - 10.2026 - Primary.xlsx` and
`AllianzAccountUKCurrentResults - 10.2026 - Excess.xlsx`. A September build would be `9.2026`, not
`09.2026`.

This is a separate book from the **Allianz UK Branch of GmbH** (Day 10), even though both filter on
the same Coalition Risk Solutions Ltd. subsidiary. They come from different saved searches.

> **Note:** These steps follow **otc** (`AllianzUKBDX`, run from the Day 5 route). pipeui has
> **no** build for Allianz UK (see [Running it in pipeui](#running-it-in-pipeui)), so otc is the only
> implementation.

# Reports

## Netsuite

- **[Allianz UK Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6548&whence=)**
  (saved search 6548, exports as `AllianzUKAccountCurrentResults<number>.csv`). This is the spine of
  the file. Every other report gets looked up onto it. The current export has **88 columns**.

- **[STM Limits Report](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8180)**
  (saved search 8180, exports as `DataQualityLimitsSTMResults<number>.csv`). It supplies the
  Surplus 3.0 coverages. Only these **22 columns** are used. Ignore the rest of the file:

  ```
  Internal ID, Surplus 3.0, Breach Response Separate Limit,
  DBI Security Failure, DBI Voluntary Shutdown, DBI Systems Failure,
  Contingent Business Interruption (CBI), CBI Security Failure, CBI System Failure,
  CBI Voluntary Shutdown, CBI Non IT Security Failure, CBI Non IT System Failure,
  Missed Bid, Corrective Action Plan, Enhanced Privacy, Per Event Limit,
  Non-IT Vendor CBI, Anyone Claim (Unlimited Reinstatements),
  Run-Off, Run-Off Start Date, Run-Off End Date,
  Data Recovery and Computer Replacement Costs
  ```

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column is **`Internal ID`** on both
  sides. A policy with no limits row comes across blank on all 21 columns.

## Looker Reports

- **[Allianz UK - Customer Type](https://thecoalitionworkshop.looker.com/looks/5270)** (look 5270,
  exports as `Allianz UK - Customer Type <timestamp>`). This is the company size classification,
  added at the request of the Allianz UK contact. The export has five columns: a blank-headed
  row-number column, `Uk Company Classification`, `Transaction ID`, `Invoice ID` and
  `Invoice Number`. The classification values are `micro`, `small`, or blank. Most rows are blank.

  For the lookup, go from the Account Current's **`External ID`** to the Customer Type's
  **`Transaction ID`**. The key names are different on the two sides.

  > **Note:** The Customer Type export has thousands of rows with a **blank** `Transaction ID`
  > (8,244 in the 2026-11-04 export). The script joins blanks to blanks, so any Account Current row
  > with a blank `External ID` gets duplicated once for every blank `Transaction ID`. In the
  > 2026-11-04 data, 2 blank-`External ID` rows turned 26,814 rows into 43,300. Those copies only
  > survive into the file if their `Internal ID` passes the Master filter. An Xlookup will not do
  > this. If you build by hand, check for blank `External ID` rows that pass the Master filter, and
  > raise them rather than copying the script's duplication.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  that month's Account Current folder (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`).

  This is a **row filter that you apply after the formatting** (step 7), not a column lookup. On
  the Master tab, keep only the rows where **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition Risk Solutions Ltd.`.

  The row's subsidiary is its `Policy Subsidiary`. Where that is blank or `0`, use that row's
  `Subsidiary [Agency Customer]` instead.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

Work through these in order.

1. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything that is not `soft delete` is left exactly as it is. There is no binder edit pass on
   this file.

2. **Look up the Surplus 3.0 limits** on `Internal ID`, bringing across the 21 columns (after
   `Internal ID`) listed in Reports. They go on the right-hand end of the file, in that order.

3. **Clean the 45 limit columns.** These are the 31 limit columns from the Account Current:

   ```
   Aggregate Total Limit, Total Limit, Allianz Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Cyber Extortion, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Systems Integrity Restoration, Computer Replacement, Technology E&O,
   Service Fraud, Court Attendance Sublimit, Criminal Reward Sublimit,
   Funds Transfer Liability Sublimit, Invoice Manipulation Sublimit, Reputational Harm Loss,
   Crisis Management and Public Relationship, Business Interruption And Extra Expense,
   Proof of Loss Preparation Expenses, Phising Sublimit, MPL Sublimit, Breach Response Cost
   ```

   (`Phising Sublimit` is spelled that way in the report. Leave it.)

   Plus these 14 from the limits report:

   ```
   Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
   DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
   CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
   CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
   Per Event Limit
   ```

   On each of the 45:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   The row's premium decides the sign, not the sign the limit arrived with. Because part 3 replaces
   minus signs, a text `-5,000` becomes `05000` and then takes the premium's sign.

   **No quota share is applied to any limit**, including the 14 Surplus 3.0 ones. (Allianz US
   multiplies its Surplus 3.0 limits by the quota share. Allianz UK does not.)

   The other seven columns from the limits report (`Surplus 3.0`, `Non-IT Vendor CBI`,
   `Anyone Claim (Unlimited Reinstatements)`, `Run-Off`, `Run-Off Start Date`, `Run-Off End Date`,
   `Data Recovery and Computer Replacement Costs`) are **not** cleaned. They pass through exactly
   as they arrived.

   The script also looks for seven names that are not on this file (`Breach Response Costs
   Sublimit`, `Crisis Management and Public`, `Business Interruption And Extra`,
   `Proof of Loss Preparation Expenses Sublimit`, `Phishing Sublimit`, `Breach Response Costs`,
   `System Integrity Restoration`) and skips them without a message. Do not add them.

4. **Prepare the Customer Type export.** On the Customer Type export, **before** the lookup, fill
   every blank `Uk Company Classification` with `Other`.

5. **Look up the Customer Type** from the Account Current's `External ID` to the Customer Type's
   `Transaction ID`. Bring across **`Uk Company Classification`**, and also the export's
   blank-headed row-number column, which comes across as **`Unnamed: 0`**. Both go on the far right,
   `Unnamed: 0` first.

   Account Current rows with **no** Customer Type match stay **blank**, not `Other`. The `Other`
   fill in step 4 only applies to Customer Type rows that exist but have no classification. Do not
   bring across `Transaction ID`, `Invoice ID` or `Invoice Number`.

6. **Add the `index` column.** The script adds a column called **`index`** as the very first
   column, holding each row's position from 0 upward, counted before the Master filter. It ships in
   the file. Number the rows 0, 1, 2… in a new first column headed `index` before you apply the
   Master filter. Once the filter runs, the numbers have gaps, and that is expected.

7. **Apply the Master File filter.** Do this after all the formatting above. The two conditions and
   the `Internal ID` matching are described in the Master File section of Reports.

8. **Split on `Market`.** Compare exactly, with case:

   - `Market` is exactly `EXCESS` → the **Excess** file
   - **everything else** → the **Primary** file. In the current export that is
     `UNITED KINGDOM`. A blank would also land here.

   Check that the two row counts add back to the filtered total.

9. **No percentage, date or premium reformatting.** `Allianz Quota Share %` and
   `Coalition Commission %` go out as NetSuite exports them. Dates stay as NetSuite's text. The
   premium and commission columns are not touched.

10. **Save each file as `.xlsx`**, with no extra row-number column beyond the `index` column from
    step 6, under the two filenames from the Overview.

# Renames and Deletions

## Renames

There are **no intentional renames**. The blank-headed column from the Customer Type export ships as
`Unnamed: 0` (step 5). Reproduce that header as-is.

## Deletions

- `Transaction ID`, `Invoice ID` and `Invoice Number` from the Customer Type lookup (step 5).
- Every limits report column not in the 22-column list.
- Everything filtered out by the Master File gate (step 7).

## Final column order (112 columns, both files)

```
index,
Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Module, Full Policy,
Coalition Policy Number, Policy Effective Date, Policy Expiration Date, Transaction Effective Date,
Transaction Type, Transaction Description, Transaction Effective (Bind) Date, Aggregate Total Limit,
Total Limit, Allianz Quota Share %, Allianz Limit of Liability, SIR / Attachment Point,
Total Bound Premium, Allianz Bound Premium, Total Earned Premium, Total Unearned Premium,
Coalition Commission %, Allianz Commission to Coalition, Allianz Net Premium, Broker,
Broker Address, Broker City, Broker State, Broker Zip Code, Broker Reported License Number,
Reported License Entity / Individual, Coalition Secondary Review, Carrier Referral,
Account Current Month End, Current Month End, Policy Status Indicator, Comments,
Insured Address Line 1, Insured Address Line 2, Insured City, Insured State, Insured Zip Code,
Revenue, Gross Profit / Net Revenue, Industry, GICS Code, Network and Information Security,
Regulatory Fines and Penalties, Multimedia Content, PCI Fines and Assessments, Breach Response,
Crisis Management and Public Relationship, Cyber Extortion, Business Interruption And Extra Expense,
Digital Asset Restoration, Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party,
BI/PD - First Party, Pollution, Computer Replacement, Technology E&O, Service Fraud,
Reputational Harm Loss, Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market,
Retroactive Date, Renewal of Policy, Currency, Retroactive Short Date, Extended Reporting Period,
ERP Tail Date, Country, Primary Carrier, Excess Layer, Proof of Loss Preparation Expenses,
Invoice Manipulation Sublimit, Phising Sublimit, Funds Transfer Liability Sublimit,
Criminal Reward Sublimit, Court Attendance Sublimit, MPL Sublimit, Breach Response Cost,
Systems Integrity Restoration,
Surplus 3.0, Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy, Per Event Limit,
Non-IT Vendor CBI, Anyone Claim (Unlimited Reinstatements), Run-Off, Run-Off Start Date,
Run-Off End Date, Data Recovery and Computer Replacement Costs,
Unnamed: 0, Uk Company Classification
```

The order is not enforced. It is the NetSuite export's order, then the limits columns, then the
Customer Type columns. If the saved search changes, the layout changes with it.

## Output

Two `.xlsx` files: `AllianzAccountUKCurrentResults - <M>.<YYYY> - Primary.xlsx` and
`AllianzAccountUKCurrentResults - <M>.<YYYY> - Excess.xlsx`.

## Anything else

**Tie out against the control file.** The Day 5 run writes `Day 5 Control - <today>.csv`. Its
`Allianz - UK - Primary` and `Allianz - UK - Excess` rows each hold the sum of
`Allianz Bound Premium` and the count of `Internal ID` for that file.

# Running it in pipeui

There is **no pipeui build** for Allianz UK. The `allianz-intl-bdx` pipeline covers Australia,
Germany, Denmark, France, Sweden and the UK Branch of GmbH, but not this book. In the finance-tools
BDX manifest:

- `Allianz UK AC` (search 6548) is registered as a pipeui source, so it loads, but nothing builds
  from it.
- `Allianz UK - Customer Type` (Looker 5270) is **deferred**: `Transaction ID` repeats and has
  blanks, and pipeui reports need one unique key column.

`CARRIER_VALIDATIONS.md` does list an Allianz UK check set, ported from the legacy
`AllianzUKValidation`. You can attach it to the `Allianz UK AC` source by hand:
`allianz_commission_rate_matches_google_sheet`, `validate_carrier_bound_premium`,
`validate_carrier_net_premium`, `validate_carrier_commission_to_coalition` (bound to
`Allianz Commission to Coalition`), `validate_limit_signature_matches_tbp` and
`transaction_id_is_nan`. The multi-column checks won't run until pipeui supports multi-column
binding.

> **Note:** `allianz_commission_rate_matches_google_sheet` tests the **Allianz US** rates: 30%
> before 11/1/2024, 31% from then on. Nothing in either codebase gives a UK-specific rate. Treat a
> failure as something to check, not proof of an error.
