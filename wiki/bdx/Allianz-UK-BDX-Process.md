# Allianz UK BDX Process

# Overview

Allianz, UK entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition Risk Solutions Ltd.`. This is a
**Day 5** monthly deliverable. Since October 2026 it goes out as the "New Allianz" split: **eight**
Excel files, Primary / Excess × four books, built from the same source in the same pass:

```
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Primary - Runoff.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Primary - Sub1bn.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Primary - 1bn+.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Primary - IIP1bn+.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Excess - Runoff.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Excess - Sub1bn.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Excess - 1bn+.xlsx
Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Excess - IIP1bn+.xlsx
```

The month is a plain number with **no leading zero** (`11.2026`, not `011.2026`; September is
`9.2026`). In pipeui it's the month you pick when you build.

Every UK policy so far has `Insurance Program` = `UNITED KINGDOM` and `Multi-National Policy` = No,
so the **1bn+** and **IIP1bn+** files are normally empty. Empty files still get written: move them to
the Day folder's `NA/` sub-folder (add `_NA` to the name) and mark them N/A in the log, as for the
other Allianz splits. `finance-tools bdx-checks` lists them under "N/A: move to NA/".

This is a separate book from the **Allianz UK Branch of GmbH** (Day 10), which has its own search,
subsidiary and file.

> **Note:** These steps follow **pipeui** (`Allianz UK AC`, set up 2026-12-03), which reproduces
> every cell of the four October 2026 files that were sent. otc (`AllianzUKBDX`, Day 5 route) writes
> two unsplit files (`AllianzAccountUKCurrentResults - <M>.<YYYY> - Primary.xlsx` / `- Excess.xlsx`)
> that were then split and edited by hand. See [otc vs pipeui](#otc-vs-pipeui).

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
  > (8,143 in the 2026-12-02 export), and only about 15,000 of its ~530,000 rows are classified.
  > Look up from the classified rows only. A blank `Transaction ID` must never match anything: otc's
  > join matched blanks to blanks and duplicated rows. pipeui loads the classified rows as
  > `Allianz UK Customer Type <date>.csv`, which `finance-tools allianz-intl-bdx customer-type` cuts
  > from the Looker export.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  that month's Account Current folder (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`).

  This is a **row filter that you apply after the formatting** (step 5), not a column lookup. On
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

3. **Clean the limit columns.** These are the 31 limit columns from the Account Current:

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

   On each of them:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   The row's premium decides the sign, not the sign the limit arrived with. Because part 3 replaces
   minus signs, a text `-5,000` becomes `05000` and then takes the premium's sign.

   **No quota share is applied to any limit**, including the 14 Surplus 3.0 ones, **except
   `Per Event Limit`** (part 6). (Allianz US multiplies its Surplus 3.0 limits by the quota share.
   Allianz UK does not.)

   6. **`Per Event Limit` at Allianz's share.** After parts 1-5, multiply `Per Event Limit` by
      `Allianz Quota Share %` (50.0% → × 0.5) and round to a whole number: 1,000,000 → 500,000.
      otc writes it at 100%. The August, September and October 2026 sends were all edited to the
      share by hand, so pipeui does it.

   pipeui also cleans `Non-IT Vendor CBI` and `Data Recovery and Computer Replacement Costs` the
   same way (every October 2026 row went out `0`). The other five columns from the limits report
   (`Surplus 3.0`, `Anyone Claim (Unlimited Reinstatements)`, `Run-Off`, `Run-Off Start Date`,
   `Run-Off End Date`) are **not** cleaned. They pass through exactly as they arrived.

4. **Look up the Customer Type** from the Account Current's `External ID` to the classified rows'
   `Transaction ID`. Bring across **`Uk Company Classification`** only (`micro` or `small`).
   Every row that gets no classification, matched or not, is **`Other`**. The October 2026 send has
   no blanks (844 Other, 279 micro, 126 small).

5. **Apply the Master File filter**, as described in the Master File section of Reports. Keep each
   `Internal ID` once and sort by `Internal ID`.

6. **Set the book.** The first rule that fits decides it:

   1. **IIP1bn+**: the Master's `Multi-National Policy` is Yes (whatever the date).
   2. **Runoff**: `Policy Effective Date` is before **9/1/2026**.
   3. **1bn+**: `Insurance Program` is `Large Market`. It's read from the Master, else the export's
      own column, else the PolicyList.
   4. **Sub1bn**: everything else.

7. **Split Primary / Excess on `Excess Layer`.** `Excess Layer` greater than 0 → **Excess**;
   0 or blank → **Primary**. (otc split on `Market` = `EXCESS`, but every UK row's `Market` is now
   `UNITED KINGDOM`, so that sends nothing to Excess. The October 2026 Excess files are exactly the
   `Excess Layer` 1 and 2 rows.) Each row lands in one of the eight files; check that the row counts
   add back to the filtered total.

8. **Formats.** `Policy Effective Date` goes out as a real Excel date. Every other date stays as
   NetSuite's `mm-dd-yy` text (`Retroactive Short Date` as `m/d/yyyy`). `TCPA` stays a real
   TRUE/FALSE; other yes/no columns are `Yes` / `No`. `Allianz Quota Share %` and
   `Coalition Commission %` stay as NetSuite's text (`50.0%`). Premiums and commissions are numbers.

9. **Save each file as `.xlsx`**, with no index / row-number column, under the names in the Overview.

# Renames and Deletions

## Renames

None.

## Deletions

- `Transaction ID`, `Invoice ID`, `Invoice Number` and the Looker's blank-headed row-number column
  from the Customer Type lookup.
- Every limits report column not in the 22-column list.
- Everything filtered out by the Master File gate (step 5).
- otc's leading `index` column and the `Unnamed: 0` column: otc writes them; the sends drop them.

## Final column order (110 columns, every file)

```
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
Uk Company Classification
```

The NetSuite export's 88 columns in its order, then the 21 limits columns, then the classification.
(`Phising Sublimit` is NetSuite's spelling, and the UK sends keep it.)

## Output

Eight `.xlsx` files (Overview) and `Allianz UK Control - <YYYY-MM>.csv`, which holds the count and
the sum of `Allianz Bound Premium` per file.

## Anything else

**Check the Day.** Once every Day 5 file is in `Account Current/<month>/Day 5`, run
`uv run finance-tools bdx-checks --month <YYYY-MM> --day 5`. Its tie-out rows
`Allianz - UK - primary run-off` / `primary sub1b` / `excess run-off` / `excess sub1b` compare each file
with the Master (lines with `Allianz Quota Share` > 0 on the UK subsidiary, `Total Bound Premium` ×
quota share). A cent or two of difference is rounding. The 1bn+ / IIP1bn+ rows have no Tie-Out row
yet and are listed last.

# Running it in pipeui

Report in PipeUI: **`Allianz UK AC`** (Day 5). Run it from **Data → Allianz UK AC → Outputs → Build
output files**. Set it up once:

```text
uv run finance-tools pipeui-register-bdx -n "Allianz UK AC" -n "Allianz UK Customer Type"
uv run finance-tools allianz-intl-bdx setup --country uk
```

**Each month, before building:**

1. Download the NetSuite export (search 6548), the STM Limits Report and the Looker
   `Allianz UK - Customer Type` (look 5270) into `~/Downloads`. Load the month's Masterfile from Drive.
2. `uv run finance-tools allianz-intl-bdx customer-type`. It writes
   `Allianz UK Customer Type <date>.csv` (the classified transactions) next to the Looker export; the
   watch folder loads it, replacing last month's.

**Joins:** the Master (raw, on `Internal ID`); the `BDX Policy List` (`Insurance Program` /
`Multi-National Policy` fallback); the STM Limits Report, prepped to `Lim <name>`, on `Internal ID`;
`Allianz UK Customer Type` (`CT <name>`) on `External ID` = `Transaction ID`. Allianz US, MSIG AUS
and Vantage join the STM Limits Report raw, so the prep doesn't change them.

**Steps** (function set `Allianz UK BDX`): `allianz_uk_master_gate` → `allianz_intl_relabel` →
`allianz_uk_joined_columns` → `allianz_uk_fill_limits` → `allianz_intl_book` →
`allianz_uk_layer_book` → `allianz_uk_formats`, then a column select. The outputs filter on `Book`
(`Primary - Runoff` … `Excess - IIP1bn+`).

**Parity:** `uv run finance-tools allianz-intl-bdx transactions --country uk --month 2026-10` (Internal
IDs per file, with that month's Masterfile) and `check --country uk --month <YYYY-MM>` (builds the
month and compares every cell with the files sent). October 2026: all four sent files match, every
cell. November 2026: 128 / 1,230 / 7 / 19 rows, the same as the Master.

**Validations:** `CARRIER_VALIDATIONS.md` lists an Allianz UK set, ported from the legacy
`AllianzUKValidation`: `allianz_commission_rate_matches_google_sheet`, `validate_carrier_bound_premium`,
`validate_carrier_net_premium`, `validate_carrier_commission_to_coalition` (bound to
`Allianz Commission to Coalition`), `validate_limit_signature_matches_tbp` and `transaction_id_is_nan`.
Setup doesn't attach them; attach them in the app. The multi-column checks won't run until pipeui
supports multi-column binding. `allianz_commission_rate_matches_google_sheet` tests the **Allianz US**
rates (30% before 11/1/2024, 31% after); UK new business is 33%, so treat a failure as something to
check, not proof of an error.

## otc vs pipeui

| # | What | otc (`AllianzUKBDX`) | pipeui (`Allianz UK BDX`) |
|---|---|---|---|
| 1 | Files | two: Primary / Excess on `Market` = `EXCESS` | eight: Primary / Excess on `Excess Layer` × Runoff / Sub1bn / 1bn+ / IIP1bn+ |
| 2 | `Per Event Limit` | 100% | × `Allianz Quota Share %`, as the Aug-Oct 2026 sends |
| 3 | `Uk Company Classification` | blank where the Customer Type has no row | `Other` |
| 4 | Customer Type join | blanks match blanks, duplicating rows | classified rows only, one per `Transaction ID` |
| 5 | `index`, `Unnamed: 0` | written | not written (the sends drop them) |
| 6 | Dates, yes/no | as exported (`Policy Effective Date` parsed) | the same, written back the same way |
| 7 | Gate | every passing Account Current row | each `Internal ID` once, sorted |
| 8 | File-name month | today minus 15 days | the month picked at build |
| 9 | Control | `Day 5 Control - <today>.csv` (`Allianz - UK - Primary` / `Excess`) | `Allianz UK Control - <YYYY-MM>.csv` |
