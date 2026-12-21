# Allianz Australia BDX Process

# Overview

Allianz, Australia entity. The policies sit under the subsidiary
`ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`. This is a **Day 5** monthly
deliverable, and it is **two** CSV files covering the same policies in two different layouts. Each
comes from its own NetSuite search, and the script runs the same object (`AllianzAUSBDX`) over both:

```
AllianzAUSAccountCurrentResults - <YYYY>.<M> (AUS Format).csv
AllianzAUSAccountCurrentResults - <YYYY>.<M> (UK Format).csv
```

Note that the **year comes first**, and the month is a plain number with **no leading zero**. Both
come from **today minus 15 days**. If you build on 2026-11-05, that lands on 2026-10-21, so the
files are `AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv` and
`AllianzAUSAccountCurrentResults - 2026.10 (UK Format).csv`. A September build would be `2026.9`.

- **AUS Format** is Allianz Australia's own layout: stamp duty and GWP by state, GST, ABNs.
- **UK Format** is the same policies in the standard Coalition / Allianz UK layout: limits, broker,
  insured.

The script decides which treatment to apply by looking for `Annual Gross Written Premium`. Only the
AUS Format search has it. So the formatting steps below are split in two.

> **Note:** These steps follow **otc** (the Day 5 route), which is the committed production
> build. finance-tools pipeui has a newer port (November 2026, not yet committed) that writes
> split `.xlsx` files instead and changes a few UK Format details. See
> [Running it in pipeui](#running-it-in-pipeui).

# Reports

## Netsuite

- **[Allianz AUS Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=7537&whence=)**
  (saved search 7537, exports as `AllianzAUSAccountCurrentResults<number>.csv`). This is the spine
  of the **AUS Format** file. The current export has **50 columns**. The last one is
  `Allianz Quota Share`, held as a decimal (`0.5`, `0.75`, `1.0`) with no `%` sign. It is used in
  the math and then deleted.

  **Watch which file you open.** The deliverable's name starts with the same text as the raw
  export. The script only picks up a file whose name has a **digit** straight after
  `AllianzAUSAccountCurrentResults`, so it skips the deliverable. Working by hand, make sure you
  open the numbered raw export.

- **[Allianz AUS Account Current (UK Format)](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8187&whence=)**
  (saved search 8187, exports as `AllianzAUSAccountCurrentUKFormatResults<number>.csv`). This is
  the spine of the **UK Format** file. The current export has **88 columns**. In this search the
  quota share is `Allianz Quota Share %` (`50.0%`, `75.0%`, `100.0%`).

There are **no lookups** on either file. Neither one takes a Looker report or the limits report.

## Master File

- **Master File** for the reporting month. This is the **Master** tab of the Cyber Masterfile in
  that month's Account Current folder (e.g. `Account Current/2026-10`, or
  `Account Current/2026/2026-10`).

  This is a **row filter that you apply last**, not a column lookup. Apply it to each file
  separately. On the Master tab, keep only the rows where **both** of these are true:

  - `Allianz Quota Share` is greater than 0, **and**
  - the row's subsidiary is exactly
    `ProForma : GAAP : MGA Consolidation : Coalition, Inc : Coalition AUS`.

  The row's subsidiary is its `Policy Subsidiary`. Where that is blank or `0`, use that row's
  `Subsidiary [Agency Customer]` instead.

  Take the `Internal ID` values off those rows, then keep only the BDX rows whose `Internal ID`
  appears in that list.

# Formatting

## AUS Format file

Work through these in order.

1. **`Transaction Type`: the soft delete pass.** In this layout the transaction description lives
   in **`Transaction Type`**. Only cells that read exactly `soft delete` change:

   - the row's **`Annual Gross Written Premium`** is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else (`Issuance`, `Endorsement`, `Cancellation - Flat`, `Cancellation - Pro-Rated`,
   `Reinstatement`) is left as it is.

2. **No limit cleanup.** None of the standard limit columns are on this layout.
   `Sum Insured / Policy Limits` and `Excess` are not touched.

3. **`Annual GST`** = `Annual Gross Written Premium` × 10%, rounded to 2 decimals. This overwrites
   what NetSuite put there.

4. **`Premium GST`** = `Base Premium Amount` × 10%, rounded to 2 decimals. This overwrites
   NetSuite's value.

5. **`Gross Premium Amount`** = `Base Premium Amount` + `Premium GST` (from step 4) +
   `Stamp Duty Total`, rounded to 2 decimals. This overwrites NetSuite's value. Use
   `Stamp Duty Total` as exported, **before** you round it in step 6.

6. **Round `Stamp Duty Total`** to 2 decimals.

   If `Stamp Duty Total` has text in it (for example `ERROR: Invalid Expression`), step 5 cannot be
   done and the script stops. Fix the saved search and re-export rather than patching values.

7. **The 18 state columns: sign them, then take Allianz's share.** These are the columns:

   ```
   Australia NSW SD, Australia QLD SD, Australia ACT SD, Australia VIC SD, Australia NT SD,
   Australia SA SD, Australia WA SD, Australia TAS SD, Australia Overseas SD,
   GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
   GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium
   ```

   On each one:

   1. Blank cells become `0`. Strip out `$` signs and thousands commas, and keep the decimals.
   2. **Sign alignment.** Take the absolute value, then make it negative when that row's
      `Annual Gross Written Premium` is negative.
   3. Multiply by `Allianz Quota Share` (already a decimal, e.g. `0.75`) and round to 2 decimals.

   All 18 get the quota share, including the nine stamp duty columns. The code once skipped the
   stamp duty columns, but that line is commented out.

   > **Note:** Only the state breakdowns are scaled. `Annual Gross Written Premium`,
   > `Stamp Duty Total`, `Base Premium Amount` and `Gross Premium Amount` are **not** multiplied by
   > the quota share. So on a 50% or 75% policy, the GWP states will not add up to
   > `Annual Gross Written Premium`, and the stamp duty states will not add up to
   > `Stamp Duty Total`. The code does not say whether NetSuite's totals are already Allianz's share.
   > Reproduce it as written, and don't be surprised when the pipeui breakdown checks fail on non-100%
   > rows.

8. **`Gross Commission` is not touched.** The code says its calculation moved into the NetSuite
   saved search on 2024-12-03.

9. **Delete `Allianz Quota Share`.**

10. **Apply the Master File filter.**

11. **Save as CSV.** Note that the script saves this file **with** pandas' row-number column: an
    unnamed first column holding each row's position in the export before the filter, so it has
    gaps. If you need to match the script's file exactly, add that column. Otherwise flag it, because
    it is almost certainly not something Allianz uses.

## UK Format file

1. **`Transaction Description`: the soft delete pass.** This search has no
   `Annual Gross Written Premium`, so the script uses `Transaction Description` and
   **`Total Bound Premium`**:

   - `soft delete` with **negative** `Total Bound Premium` → `Cancellation - Flat`
   - `soft delete` otherwise → `Endorsement`

   Everything else is left as it is.

2. **Clean the 28 limit columns:**

   ```
   Aggregate Total Limit, Total Limit, Allianz Limit of Liability, SIR / Attachment Point,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Cyber Extortion, Digital Asset Restoration,
   Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
   Pollution, Computer Replacement, Technology E&O, Service Fraud,
   Court Attendance Sublimit, Criminal Reward Sublimit, Funds Transfer Liability Sublimit,
   Invoice Manipulation Sublimit, Reputational Harm Loss,
   Crisis Management and Public Relationship, Business Interruption And Extra Expense,
   MPL Sublimit, System Integrity Restoration
   ```

   (This search spells it `System Integrity Restoration`, without the "s".)

   On each one:

   1. Blank cells become `0`.
   2. Strip out `$` signs, spaces at the ends and thousands commas.
   3. Every `-` becomes `0`, and text values `none` and `no` become `0`.
   4. Convert to a whole number. The decimals are **cut off**, not rounded: `10000.0` becomes `10000`.
   5. **Sign alignment.** Take the absolute value, then give the cell the sign of that row's
      `Total Bound Premium`. Negative premium means a negative limit. Positive or 0 means positive.

   **Three limit columns on this search are not on the Australia list** and go out exactly as
   NetSuite has them, blanks included: `Proof of Loss Preparation Expenses`, `Phising Sublimit` and
   `Breach Response Cost`. pipeui cleans them. See the note below.

   **No quota share is applied to any limit.**

3. **No GST / stamp duty math, nothing deleted, nothing blanked.** `Allianz Quota Share %`,
   `Total Earned Premium` and `Total Unearned Premium` go out as NetSuite has them.

4. **Apply the Master File filter.**

5. **Save as CSV**, again **with** the unnamed row-number column first (see AUS step 11).

## Both files

- **No percentage or date reformatting.** Dates stay as NetSuite's text. Percentages stay as
  exported.
- There is no binder edit pass and no Looker lookup on either file.

# Renames and Deletions

## Renames

There are **no renames** on either file.

## Deletions

- AUS Format: `Allianz Quota Share` (after the state math).
- Both: everything filtered out by the Master File gate.

## Final column order

**AUS Format (49 columns, plus the unnamed row-number column in front):**

```
Internal ID, Insured Name, Trading As, Client ID, Coalition Policy Number, Policy Effective Date,
Policy Expiration Date, Policy Product Type, Policy Product Class, Transaction Type,
Transaction Effective Date, Sum Insured / Policy Limits, Excess, State of Risk, Risk Postcode,
Annual Gross Written Premium, Gross Commission, Annual GST, Australia NSW SD, Australia QLD SD,
Australia ACT SD, Australia VIC SD, Australia NT SD, Australia SA SD, Australia WA SD,
Australia TAS SD, Australia Overseas SD, Distribution Channel, Payment Terms, Broker Name,
Broker ABN, Insured ABN, Insured GST Status, Policy Type, Gross Premium Amount,
Base Premium Amount, Premium GST, Stamp Duty Total, Broker ID, Commission / Brokerage Amount,
GWP ACT Premium, GWP NSW Premium, GWP NT Premium, GWP Overseas Premium, GWP QLD Premium,
GWP SA Premium, GWP TAS Premium, GWP VIC Premium, GWP WA Premium
```

**UK Format (88 columns, plus the unnamed row-number column in front):** the NetSuite search's own
order, unchanged:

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
System Integrity Restoration
```

Neither order is enforced. Both follow the saved searches.

## Output

Two CSVs, each with a leading unnamed row-number column:

```
AllianzAUSAccountCurrentResults - <YYYY>.<M> (AUS Format).csv
AllianzAUSAccountCurrentResults - <YYYY>.<M> (UK Format).csv
```

## Anything else

**Tie out against the control file.** The Day 5 run writes `Day 5 Control - <today>.csv`:

- `Allianz - AUS` holds the sum of **`Base Premium Amount`** and the count of `Internal ID` for the
  AUS Format file.
- `Allianz - AUS (UK)` holds the sum of **`Allianz Bound Premium`** and the count of `Internal ID`
  for the UK Format file. The script tries `Base Premium Amount` first, and the UK layout doesn't
  have it.

**The one-off `/allianz/aus` route.** otc also has an on-demand route that builds the **UK Format**
file alone, against whichever Masterfile is currently selected. It writes
`AllianzAUSAccountCurrentResults - <M>.<YYYY>.csv` with the month and year of **today**, not today
minus 15, and with no row-number column. It isn't part of the Day 5 run.

# Running it in pipeui

Two reports in PipeUI, both Day 5: **`Allianz AUS AC`** (AUS Format) and
**`Allianz AUS AC (UK format)`**. Run each from **Data → (report) → Outputs → Build output files**.
Set them up once with `uv run finance-tools allianz-intl-bdx setup`.

**Inputs:** the NetSuite export (7537 or 8187), the month's Masterfile (joined raw on
`Internal ID`), and the `BDX Policy List` (for `Insurance Program` / `Multi-National Policy` when
the Master lacks them; the AUS-format search has no `Insurance Program` of its own). There is no Looker. The UK Format
search also feeds the MSIG address join, so its columns arrive prefixed `Addr …` and are renamed
back by the gate.

**Steps:**

- `Allianz AUS BDX`: `allianz_aus_master_gate` → `allianz_intl_relabel` →
  `allianz_aus_gst_stamp_duty` → `allianz_intl_book` → `allianz_aus_formats`.
- `Allianz AUS (UK Format) BDX`: `allianz_aus_uk_master_gate` → `allianz_intl_relabel` →
  `allianz_eu_fill_limits` → `allianz_blank_earned_premium` → `allianz_intl_book` →
  `allianz_aus_formats` → `allianz_aus_uk_column_names`.

**Outputs:** four `.xlsx` books per layout, plus a control file each:

```
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - All - Runoff.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - All - Sub1bn.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - All - 1bn+.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - All - IIP1bn+.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - UK Format - Runoff.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - UK Format - Sub1bn.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - UK Format - 1bn+.xlsx
AllianzAccount_Australia_CurrentResults - <M>.<YYYY> - UK Format - IIP1bn+.xlsx
Allianz AUS Control - <YYYY-MM>.csv              (sum of Annual Gross Written Premium)
Allianz AUS (UK Format) Control - <YYYY-MM>.csv  (sum of Allianz Bound Premium)
```

The first rule that fits decides the book. **IIP1bn+** is a `Multi-National Policy` = Yes, whatever
its date. **Runoff** means `Policy Effective Date` is before 9/1/2026. After that, **1bn+** is
`Insurance Program` = `Large Market` and **Sub1bn** is everything else, including blank.
`Arch Segment` isn't used. This is the same rule, with the same names, as Germany, Denmark, the UK,
France, Sweden and UK Branch.

> **Note: file names.** The September 2026 send named these books **Non-LM / LM**. October went out as
> `Run-off` / `Sub1bn New`. From November 2026 Australia uses Runoff / Sub1bn / 1bn+ / IIP1bn+ like every
> other country. `bdx-checks` still recognises the old Non-LM / LM names.
>
> Admitted / non-admitted isn't split for Australia. Every row's `Market` and `Insurance Program` is
> `AUSTRALIA`, so there is no field to split on. That waits on a source.

**Validations:** `CARRIER_VALIDATIONS.md` lists three Australia checks, ported from the legacy
`AustraliaValidation`. Australia does **not** get the standard premium checks. The setup command
doesn't attach them, so attach them in the app, binding `tbp` to `Annual Gross Written Premium`:

- `gwp_breakdown_matches_premium_total`: the nine `GWP … Premium` columns add up to
  `Annual Gross Written Premium`, within 0.03.
- `gross_premium_amount_equals_base_gst_stamp_duty`: `Gross Premium Amount` =
  `Base Premium Amount` + `Premium GST` + `Stamp Duty Total`, within 0.02.
- `stamp_duty_breakdown_matches_sd_total`: the state stamp duties add up to `Stamp Duty Total`,
  within 0.03.

> **Note:** `stamp_duty_breakdown_matches_sd_total` leaves **`Australia QLD SD` out** of its
> subtotal: it adds NSW, ACT, VIC, NT, SA, WA, TAS and Overseas. Any row with Queensland stamp duty
> will fail it. And because the state columns are scaled by the quota share but the totals are not
> (AUS step 7), the two breakdown checks will also fail on non-100% rows.

> **Note: differences between otc and pipeui.**
> - **Files.** pipeui writes **`.xlsx`**, split into Runoff / Sub1bn / 1bn+ / IIP1bn+, under new names, with no
>   row-number column. otc writes one CSV per layout with a row-number column.
> - **UK Format limits.** pipeui cleans `Proof of Loss Preparation Expenses`, `Phising Sublimit`
>   and `Breach Response Cost` too (blank → 0, whole number, premium's sign). It uses the
>   Germany/Denmark limit list, because the AUS sends fill them. otc leaves them as NetSuite has them.
> - **UK Format earned / unearned.** pipeui blanks `Total Earned Premium` and
>   `Total Unearned Premium`. otc leaves them.
> - **UK Format rename.** pipeui writes `Phising Sublimit` out as **`Phishing Sublimit`**, matching
>   the October 2026 send. otc keeps NetSuite's spelling.
> - **Formats.** pipeui writes dates as `m/d/yy` (e.g. `1/1/70`). It writes percentages
>   (`Allianz Quota Share %`, `Coalition Commission %`) with two decimals, `75.00%`. `TCPA` goes out
>   as `TRUE` / `FALSE`, `Insured GST Status` as `T` / `F`, and other yes/no columns as `Yes` / `No`.
>   otc passes NetSuite's text through (`75.0%`).
> - **Bad `Stamp Duty Total`.** If NetSuite exports text in `Stamp Duty Total`, otc stops at the
>   Gross Premium step. pipeui's Allianz build silently treats it as `0` (only its HDI Australia
>   build stops on it).
> - **Gate.** pipeui keeps each `Internal ID` once and sorts by it.
