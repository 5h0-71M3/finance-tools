# Zurich BDX Process

# Overview

This page covers **Zurich**, our MPL (Management / Professional Liability) carrier. It's a **Day 10**
monthly deliverable for the US entity (`Coalition, Inc`). The otc script builds it in its own pass:
the Day 10 route with Zurich switched on (`/bdx/day10/<MPL Master file name>?zurich=true`). That pass writes **three**
files to Downloads:

```
Zurich Account Current File - M.YYYY (internal).xlsx
ZurichPremiumDataFileResultsMYYYY (internal).xlsx     <- two sheets: Premium, Crime
Day 10 Control - Zurich - YYYY-MM-DD.csv
```

The analyst then makes the **two files that go to Zurich** by hand from the "(internal)" ones
(steps 19-22):

```
Zurich Account Current File - M.YYYY.xlsx
ZurichPremiumDataFileResultsMYYYY.xlsx               <- two sheets: Premium, Crime
```

The month in the file names is **today minus 15 days**, with no leading zero. A build on
2026-11-10 lands on 2026-10-26, so the files are `Zurich Account Current File - 10.2026 (internal).xlsx`
and `ZurichPremiumDataFileResults102026 (internal).xlsx`. The control file takes today's date:
`Day 10 Control - Zurich - 2026-11-10.csv`.

> Note: the two year stamps aren't worked out the same way. The Premium workbook uses the year of
> "today minus 15 days". The Account Current file uses **today's** year. They only differ for the
> December file built in January. A build on 2027-01-11 writes `Zurich Account Current File - 12.2027 (internal).xlsx`
> next to `ZurichPremiumDataFileResults122026 (internal).xlsx`. Name the sent file
> `12.2026` by hand.

**What's in the files.**

- The **Account Current file** is the NetSuite Zurich Account Current export, cut to 15 columns.
  Every transaction with a surcharge gets an extra `Surcharge` row.
- The **Premium / Crime workbook** is the two Looker Zurich reports. Each one gets an `Internal ID`
  looked up from the NetSuite transaction report. The Premium sheet also gets a few cleanups.
- Both are cut down to the transactions on the month's **MPL Master File**.

No limits, quota share or commission math is done. Zurich takes 100% (`Zurich Quota Share` is 1
on every row), and the premium and commission amounts go out as NetSuite and Looker exported them.

**What changed recently.** In the last three months the only committed change to the Zurich code
was d5d3068 (2026-10-09). It changed the control file's Premium `Count` to count
`Netsuite Transaction ID`, because the old `Transaction ID` lookup could crash the run (see
[Tie out against the Zurich control file](#tie-out-against-the-zurich-control-file)). The same
commit made the older `/zurich/us` route pass the transaction report. Two more changes are still
uncommitted in the working tree:

- the Master gate now reads `Policy Subsidiary`, and falls back to `Subsidiary [Agency Customer]`
  (step 1)
- the Looker `... Id` headers are renamed to `... ID` (steps 10 and 17)

This page was tied out against the October 2026 files (built 2026-11-10).

# Reports

## Netsuite

- **[Zurich Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6188&whence=)**
  (saved search 6188, exports as `ZurichAccountCurrentSTMResults<n>.csv`, for example
  `ZurichAccountCurrentSTMResults88.csv`). This is the spine of the Account Current file. It's
  inception to date, so it has the whole Zurich book (14,966 rows in the October 2026 pull), and
  the Master gate cuts it down to the month. It has **23 columns**:

  ```
  Internal ID, Transaction ID, DMS Number, Producer Code, Policy Symbol, Policy Number, Module,
  Transaction Effective Date, Month Reported, Insured Name [Customer Name], Insured Name,
  Transaction Type, Gross Premium, Coalition Commission %, Coalition Commission $,
  Net Premium Amount, Zurich Quota Share, Zurich % Commission to Coalition,
  Zurich $ Commission to Coalition, Zurich Bound Premium, Account Current Month End,
  Binder Edit/Soft Delete Complete, Surcharge Total
  ```

  Nothing is looked up onto it. The script takes the **most recently modified** file in Downloads
  whose name starts with `ZurichAccountCurrentSTMResults` (last 30 days only).

- **Transaction report** (exports as
  `DataQualityDailyTransactionCheckAllTransactionsSTMResults<n>.csv`; the saved search link isn't
  recorded in the code). It supplies `Internal ID` for both Looker sheets. It's very large (about
  1 GB in November 2026), and you only need two of its columns: `Internal ID` and
  `-------------Transaction ID-------------` (the dashes are part of the header).

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), go from the Looker report's
  **`Netsuite Transaction ID`** against the transaction report's
  **`-------------Transaction ID-------------`**. The key names are different on the two sides.
  Bring back `Internal ID`.

  It's an **inner** match. A Looker row whose ID isn't in the transaction report is **dropped**,
  not left blank. Watch for duplicates too. The November 2, 2026 export had 104 transaction IDs
  listed twice, and if one of yours is among them the lookup would double that Looker row. None of
  the October 2026 rows hit one.

  The script takes the most recently modified `DataQualityDailyTransactionCheckAllTransactionsSTMResults*`
  file in Downloads (last 30 days only). Two exports often land in the same second. For the
  October 2026 build it took `...Results0.csv`, which was one second newer than `...Results481.csv`.

## Looker Reports

Both Looker reports are named "(need to remove first 3 columns before sending to carrier)". The
"first 3 columns" are the first three **named** columns: `Netsuite Transaction ID` and the two
date columns. The script **keeps** them, which is why its file is the "(internal)" one. You
remove them by hand for the sent file (step 20).

Both exports also start with an **unnamed column of Looker row numbers** (1, 2, 3, ...). The script
keeps it too, and it comes out headed `Unnamed: 0` in the internal workbook.

- **[Exec Risks Zurich Premium Report](https://thecoalitionworkshop.looker.com/looks/3064?toggle=det,fil)**
  (look 3064, exports as `Exec Risks Zurich Premium Report (need to remove first 3 columns before sending to carrier) <YYYY-MM-DDTHHMM>.xlsx`,
  for example `... 2026-11-06T1732.xlsx`). This becomes the **Premium** sheet: one row per
  transaction, 93 columns including the row-number column. The columns start:

  ```
  (row number), Netsuite Transaction Id, Policy Issued Date Date, Transaction Creation Date Date,
  Transaction Id, Transaction Number, Zurich Company Number, Policy Type, Policy Number, Module,
  Products, Total Price, Direct Commission, Transaction Description, ...
  ```

  `Transaction Id` here is the **short** form, without the last segment: `MPL 0312509-04-1000`,
  where `Netsuite Transaction Id` reads `MPL 0312509-04-1000-RN`.

- **[Exec Risks Zurich Crime Premium Report](https://thecoalitionworkshop.looker.com/looks/3063?toggle=det)**
  (look 3063, exports as `Exec Risks Zurich Crime Premium Report (need to remove first 3 columns before sending to carrier) <YYYY-MM-DDTHHMM>.xlsx`).
  This becomes the **Crime** sheet. It has 10 columns:

  ```
  (row number), Netsuite Transaction Id, Transaction Creation Date Date, Policy Issued Date Date,
  Transaction Id, Transaction Number, Form Code, Exposure, Premium, Deductible
  ```

  The two date columns are in the **opposite order** from the Premium report. It has **several
  rows per transaction**, one per crime form code, so its `Netsuite Transaction Id` repeats. That's
  expected. Don't de-duplicate it.

The script picks these by name: the most recently modified file in Downloads starting with
`Exec Risks Zurich Premium Report` or `Exec Risks Zurich Crime Premium Report` (last 30 days only).

> Note: the Looker exports flip between `Netsuite Transaction Id` / `Transaction Id` (November
> 2026) and `... ID` (October 2026). Treat them as the same columns. Steps 10 and 17 rename them to
> `ID`.

## Master File

- **MPL Master File** for the reporting month: the `Master` sheet of
  `Masterfile-MPL-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `Account Current/2026-10/Masterfile-MPL-10.2026-2026-11-01.xlsx`). If the script can't
  find it there, it tries the month before. Use the **MPL** Master, not the Cyber one. The Cyber
  Master has no `Zurich Quota Share` column.

  It's lookup only. Its one job is the **Master gate** (step 1): the list of `Internal ID`s that
  belong in this month's files. All three sheets are cut to that list by **`Internal ID`** (Master)
  against **`Internal ID`** (the Account Current export, or the Internal ID you looked up onto the
  Looker sheets in step 15).

  > Note: the gate doesn't look at `Reported - Zurich`. It only uses the quota share and the
  > subsidiary.

## Not used for Zurich

The Limits Report, the Industries and Endorsement Looker reports and the OTC commission sheet
**aren't used** for Zurich. Neither are limit formatting, quota share math or column renames. An
older version of this page listed them.

# Formatting

Work through these in order. Steps 1-8 build the Account Current file and steps 9-18 build the
Premium / Crime workbook. Steps 19-22 make the sent copies, and they aren't in the code.

## The Master gate (used by every sheet)

1. **Build the Master gate list.** On the MPL Master File's `Master` sheet, keep the rows where:

   - `Zurich Quota Share` is greater than 0, **and**
   - the subsidiary is exactly `ProForma : GAAP : MGA Consolidation : Coalition, Inc`.

   For the subsidiary, use `Policy Subsidiary`. Where it's blank or `0`, use
   `Subsidiary [Agency Customer]` from the same row. On a Master with only one of the two columns,
   use that one for every row. Copy the `Internal ID`s of the rows that pass. That's the gate list.

   In October 2026 all 262 Master rows passed (every one is quota share 1, US).

   > Note (uncommitted): the `Policy Subsidiary` fallback is in the working tree but not committed.
   > The committed code reads `Subsidiary [Agency Customer]` only. The October 2026 Master in Google
   > Drive had that column renamed to `Policy Subsidiary` after the run, so the committed code
   > fails on it. The Downloads copy from November 2 still has `Subsidiary [Agency Customer]`. Both
   > give the same 262 rows.

## The Account Current file

2. **Apply the Master gate.** On the Zurich Account Current export, keep only the rows whose
   `Internal ID` is on the gate list. In October 2026 that took 14,966 rows down to 262.

   The script does this last, after steps 3-6. It's a pure row filter on `Internal ID`, and the
   surcharge rows in step 3 carry their parent's `Internal ID`, so doing it first gives the same
   file with far fewer rows to work on.

3. **Add a surcharge row for every transaction with a surcharge.** For each row whose
   `Surcharge Total` isn't 0, add a **new row** that copies it, with these changes:

   | Column | Surcharge row |
   |---|---|
   | `Transaction ID` | the original ID with `-surcharge` added, e.g. `MPL 0533536-01-1001-E-surcharge` |
   | `Transaction Type` | `Surcharge` |
   | `Gross Premium` | the row's `Surcharge Total` |
   | `Coalition Commission $` | `0` |
   | `Net Premium Amount` | the row's `Surcharge Total` |

   Every other column (`Internal ID`, `DMS Number`, `Producer Code`, `Policy Symbol`,
   `Policy Number`, `Module`, `Transaction Effective Date`, `Month Reported`,
   `Insured Name [Customer Name]`, `Coalition Commission %`) is copied as it is. The original row
   stays unchanged too. Its `Gross Premium` doesn't include the surcharge. Negative surcharges (on
   cancellations) keep their sign.

   In October 2026 there were 41 surcharge rows, totalling 262.00.

   > Note: the code tests "not equal to 0", so a **blank** `Surcharge Total` would also get a
   > surcharge row, with a blank amount. NetSuite exports 0 rather than blank, so this hasn't
   > happened. If you ever see a blank, treat it as 0 and tell whoever owns the script.

4. **Cut to the 15 delivered columns, in this order:**

   ```
   Internal ID, Transaction ID, DMS Number, Producer Code, Policy Symbol, Policy Number, Module,
   Transaction Effective Date, Month Reported, Insured Name [Customer Name], Transaction Type,
   Gross Premium, Coalition Commission %, Coalition Commission $, Net Premium Amount
   ```

   That deletes these eight: `Insured Name` (the long name with the account UUID),
   `Zurich Quota Share`, `Zurich % Commission to Coalition`, `Zurich $ Commission to Coalition`,
   `Zurich Bound Premium`, `Account Current Month End`, `Binder Edit/Soft Delete Complete` and
   `Surcharge Total`. Build the surcharge rows (step 3) **before** you delete `Surcharge Total`.

5. **Stack and sort.** Put the surcharge rows under the original rows, then sort the whole sheet by
   `Policy Number`, smallest to largest.

   > Note: the script's sort doesn't keep a fixed order for rows with the **same** policy number,
   > so the rows inside one policy can come out in a different order from Excel's sort. That
   > doesn't matter for the tie-out. Compare by `Transaction ID`, not by row position.

6. **`Transaction Type`: the soft delete pass.** Only cells that read exactly `soft delete` change:

   - `Gross Premium` **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else stays as it is: `Issuance`, `Endorsement`, `Cancellation - Flat`,
   `Cancellation - Pro-Rated`, `Reinstatement` and the new `Surcharge` rows. There's **no**
   binder edit pass on this file. (October 2026 had no `soft delete` rows left after the gate.)

7. **Leave the values as exported.** Don't reformat or recalculate anything:

   - the dates stay as NetSuite's text, `m/d/yyyy` (for example `10/15/2026`)
   - `Coalition Commission %` stays as text with a `%`, for example `30.0%`
   - `Module` is usually blank
   - `Coalition Commission $` and `Net Premium Amount` stay as NetSuite worked them out

8. **Save** as `Zurich Account Current File - M.YYYY (internal).xlsx` (see the Overview for the
   month and year). One sheet, `Sheet1`, no index / row-number column. October 2026: 303 rows (262
   transactions + 41 surcharge rows).

## The Premium / Crime workbook

9. **Open the Premium report export.** Leave the unnamed row-number column in column A. The
   internal file keeps it, headed `Unnamed: 0`.

10. **Fix the two headers** if they end in `Id`: `Netsuite Transaction Id` → `Netsuite Transaction ID`,
    and `Transaction Id` → `Transaction ID`.

11. **`Direct Commission`**: set it to `0.3` on every row. (The export already says 0.3. The script
    overwrites it anyway.)

12. **`Insured Name [Customer Name]`: strip the account suffix.** The script splits the name on
    every `-`:

    - **no `-`** → leave the name alone
    - **exactly one `-`** → keep only the text **before** it
    - **two or more `-`** → delete the text after the **last** `-` (and that `-`). Keep the rest,
      including any trailing space.

    So `Selective, Inc.  - ACCOUNTS-C-78f61c9f-8562-456c-a83b-2666e892f3ee` becomes
    `Selective, Inc.  - ACCOUNTS-C-78f61c9f-8562-456c-a83b`, and a blank name becomes `Missing`.

    > Note: this rule also cuts **real** hyphenated names, and the cut names went out to Zurich
    > that way. In October 2026: `Mid-West Moving & Storage Inc` → `Mid`, `Partners Co-Op Services`
    > → `Partners Co` (3 rows), `R-W Purchasing Partners, Inc.` → `R`, `Manu-Force, Corp.` → `Manu`,
    > and `Atomic Management LLC - Cermak Rooftop` → `Atomic Management LLC ` (trailing space).
    > Reproduce it to tie out. Raise it with the script owner before "fixing" it on a sent file.

13. **`Transaction Description`: the soft delete pass.** Every cell that reads exactly
    `soft delete` becomes `Endorsement`, **whatever the sign** of `Total Price`. (This is not the
    Account Current rule in step 6: Zurich's premium file never gets `Cancellation - Flat` from a
    soft delete.)

14. **`Transaction Description`: the binder edit pass.** Split `Netsuite Transaction ID` on `-` and
    look at the **last** segment. If it's exactly `BE1`, `BE3` or `BE5`, **and** `Total Price` isn't
    0, **and** the description isn't already `Endorsement`, set it to `Endorsement`. A `Total Price`
    of exactly 0 is left alone, and so is any other suffix (`BE0`, `BE2`, `RN`, `E`). Do this after
    step 13.

    October 2026 had no binder edits after the gate. The 262 rows were all `-RN` (194) or `-E` (68).

15. **Look up `Internal ID`** from the transaction report: Premium report's
    `Netsuite Transaction ID` against the transaction report's
    `-------------Transaction ID-------------`, as described under Reports. Insert it as **column
    B**, right after the row-number column. Then **delete every row that found no match**.

16. **Apply the Master gate** (step 1): keep only the rows whose `Internal ID` is on the gate list.
    Keep Looker's row order. Don't sort. October 2026: 14,334 rows in the export, 262 after the gate.

17. **Build the Crime sheet the same way, minus the cleanups.** Open the Crime report export, fix the
    two `Id` headers (step 10), look up `Internal ID` into column B and drop the no-matches
    (step 15), then apply the Master gate (step 16). **Nothing else changes** on the Crime sheet: no
    `Direct Commission`, no name cleanup and no description passes. Keep every form-code row.
    October 2026: 30,844 rows in the export, 561 after the gate.

18. **Save both sheets in one workbook**, `Premium` first and `Crime` second:
    `ZurichPremiumDataFileResultsMYYYY (internal).xlsx`, with no index column. October 2026:
    Premium 262 rows × 94 columns, Crime 561 rows × 11 columns.

## The files sent to Zurich (by hand)

The script stops at the "(internal)" files. These steps are what the analyst did to make the sent
files in August, September and October 2026.

19. **Account Current: send it as it is.** Save a copy of the internal file without ` (internal)` in
    the name: `Zurich Account Current File - M.YYYY.xlsx`. The values don't change. The October 2026
    sent file matched the internal one cell for cell, and so did August's and September's.

20. **Premium and Crime: remove the Looker columns.** On **each** sheet:

    1. Delete the row-number column (`Unnamed: 0`).
    2. Replace the short `Transaction ID` with the full NetSuite ID. Copy the
       `Netsuite Transaction ID` values over the `Transaction ID` column, so
       `MPL 0312509-04-1000` becomes `MPL 0312509-04-1000-RN`.
    3. Delete the first three Looker columns: `Netsuite Transaction ID`, `Policy Issued Date Date`
       and `Transaction Creation Date Date`. On the Crime sheet the two dates are the other way
       round.

    Keep `Internal ID`. Each sheet then starts `Internal ID, Transaction ID, Transaction Number, ...`.
    That's 90 columns on Premium and 7 on Crime
    (`Internal ID, Transaction ID, Transaction Number, Form Code, Exposure, Premium, Deductible`).
    Rows and their order don't change.

21. **Check the surcharge breakdown on the Premium sheet.** On every row, the surcharge columns
    should add up to `Surcharge Total`. Those columns are `Admin Fee` through
    `West Virgina Surcharge`, plus the Florida columns `FL482`, `FL582` and `FL682`. `FL682` is
    the very last column, and Florida surcharges sit only in those three. On New Jersey rows the
    check comes down to `Prop Liab Ins Guaranty Assn Surcharge (PLIGA)` = `Surcharge Total`.

    In October 2026 one row didn't add up, and it was corrected by hand on the sent file only.
    `MPL 0643572-02-1001-E` (NJ, `Surcharge Total` 7) had PLIGA changed from 5 to 7. That was the
    only value change between the internal and sent Premium sheets, and afterwards every row added
    up. Don't change `Surcharge Total` itself, because it feeds the control file.

22. **Save** as `ZurichPremiumDataFileResultsMYYYY.xlsx` (Excel, both sheets, no index column).

# Renames and Deletions

## Renames

- Looker `Netsuite Transaction Id` → `Netsuite Transaction ID` and `Transaction Id` →
  `Transaction ID`, on both Looker sheets (steps 10 and 17).
- On the sent Premium / Crime sheets, the `Transaction ID` column holds the full NetSuite ID
  (step 20).

There are no other renames. The columns go out under the names NetSuite and Looker use.

## Deletions

- Account Current rows not on the Master gate list (step 2).
- The eight Account Current columns in step 4.
- Looker rows with no match in the transaction report (step 15), and rows not on the gate list
  (steps 16-17).
- Sent copies only: the row-number column, `Netsuite Transaction ID`, `Policy Issued Date Date`
  and `Transaction Creation Date Date` on both Looker sheets (step 20).

## Output

```
Zurich Account Current File - M.YYYY (internal).xlsx     <- script; Sheet1, 15 columns
ZurichPremiumDataFileResultsMYYYY (internal).xlsx         <- script; Premium (94 cols), Crime (11 cols)
Day 10 Control - Zurich - YYYY-MM-DD.csv                  <- script
Zurich Account Current File - M.YYYY.xlsx                <- sent; same as internal
ZurichPremiumDataFileResultsMYYYY.xlsx                    <- sent; Premium (90 cols), Crime (7 cols)
```

The October 2026 files are filed in `Account Current/2026-10/Day 10/`, and the control file is in
its `Support` subfolder.

## Tie out against the Zurich control file

The Zurich Day 10 run writes `Day 10 Control - Zurich - <today>.csv` with two columns:

- **`Zurich - AC`** (the Account Current file):
  - `Bound Premium` = sum of `Gross Premium` on the rows whose `Transaction Type` is **not**
    `Surcharge`
  - `Surcharge` = sum of `Gross Premium` on the `Surcharge` rows
  - `Count` = count of `Transaction ID`, surcharge rows included
- **`Zurich - Premium`** (the `Premium` sheet):
  - `Bound Premium` = sum of `Total Price`
  - `Surcharge` = sum of `Surcharge Total`
  - `Count` = count of non-blank **`Netsuite Transaction ID`**

The `Premium` count uses `Netsuite Transaction ID` (commit d5d3068, October 2026). The Looker
report's own `Transaction ID` is the short ID, and its header has come through as
`Transaction Id`. Before that fix the script looked for `Transaction ID` and stopped whenever the
header didn't match. By then the Account Current file and the Premium / Crime workbook had already
been written, but the control file hadn't. So an older month may have no Zurich control file to
tie to. August and September 2026 do have one.

October 2026 (`Day 10 Control - Zurich - 2026-11-10.csv`):

| Field | Zurich - AC | Zurich - Premium |
|---|---|---|
| Bound Premium | 577,885.00 | 578,147.00 |
| Surcharge | 262.00 | 262.00 |
| Count | 303 | 262 |

How the numbers fit together, so you can check them:

- Premium `Total Price` **includes** the surcharge, and AC `Gross Premium` doesn't. So Premium
  `Bound Premium` = AC `Bound Premium` + `Surcharge` (577,885 + 262 = 578,147).
- AC `Count` = the number of Master rows + the surcharge rows (262 + 41 = 303). Premium `Count` =
  the number of Master rows (262).
- The MPL Master's own totals should match: `Total Bound Premium` = AC `Bound Premium`
  (577,885), and `Surcharge Total` = 262. The analyst records this on the Master's `Tie Out` sheet.

Only chase a premium difference if it is **more than $0.05**.

## Anything else

**Other ways the Zurich files get written.** Two other code paths write files with similar names.
Don't mistake either one for the Day 10 deliverable:

- **`run_zurich_ac` in `src/local.py`**: has **no Master gate**. It writes the whole Account Current
  as `Zurich Account Current File - M.YYYY (internal).xlsx`, the same name as the Day 10 file, so
  it overwrites it. It also writes the whole Looker book as
  `ZurichPremiumDataFileResultsMYYYY (internal) - <today>.xlsx`. The
  `ZurichPremiumDataFileResults102026 (internal) - 2026-10-28.xlsx` file in Downloads (14,071
  Premium and 30,283 Crime rows) is one of these.
- **The `/zurich/us` route**: uses the Master selected in the app and writes
  `Zurich Account Current File - M.YYYY.xlsx`, which is the sent name, without "(internal)". It
  also writes the Premium sheet only, as `ZurichPremiumDataFileResultsMYYYY.csv` (no Crime sheet,
  Looker columns still in). It isn't the sent version either way.

**After sending.** The `/reported` route marks the Master rows as reported. It writes
`Carrier Reporting - Reported Upload - Zurich - <date> - ran <today>.csv` with `Reported - Zurich`
= `Yes` and `Reported - Zurich Date` (the latest `Date Created` on the Master) for rows with
`Zurich Quota Share` > 0 and a US `Subsidiary [Agency Customer]`. That route still reads only
`Subsidiary [Agency Customer]`. It doesn't use the `Policy Subsidiary` fallback in step 1.

**No automated checks.** There's no Zurich validation class and no record-level QA. The control file
and the Master `Tie Out` sheet are the checks.


# Running it in pipeui

Three reports in pipeui (Day 10), built from otc's `ZurichBDX` / `ZurichBDXPremiumFile` /
`ZurichBDXCrimeFile` on 2026-12-09. All three gate on the **MPL** Masterfile (the `MPL Master`
report, its `Master` sheet): Zurich Quota Share > 0 and Policy Subsidiary Coalition, Inc.

Set them up once with `uv run finance-tools allianz-intl-bdx setup --country zurich --country
zurich-premium --country zurich-crime`. Each month:

1. Download the AC export (search 6188), the Looker Premium (3064) and Crime (3063) reports and the
   STM Transaction Report into Downloads. Load the month's `Masterfile-MPL-…xlsx` into `MPL Master`.
2. Run `uv run finance-tools allianz-intl-bdx zurich-crime`. The Crime report repeats its transaction ID
   once per coverage line, so this writes `Zurich Crime Premium <date>.csv`, keyed on Looker's row
   number (`Crime Row`), which pipeui loads as `Zurich Crime Premium`.
3. Build each report: **Data → `Zurich AC` / `Exec Risks Zurich Premium Report` / `Zurich Crime
   Premium` → Outputs → Build output files**.

| Report | Steps | Files (internal / Zurich's copy) |
|---|---|---|
| `Zurich AC` | `zurich_master_gate` → `zurich_ac_surcharge` (a Surcharge row per transaction with a surcharge, Policy Number order, soft-delete relabel) | `Zurich Account Current File - <M>.<YYYY> (internal).xlsx` / `….xlsx` (15 columns, identical) |
| `Exec Risks Zurich Premium Report` | STM Transaction Report joined on the NetSuite transaction ID (`Txn Internal ID`), the MPL Master on that → `zurich_premium_master_gate` → `zurich_premium_columns` (Direct Commission 0.30, name without its UUID, Zurich-style relabels) | `ZurichPremiumDataFileResults<M><YYYY> - Premium (internal).xlsx` (93) / `… - Premium.xlsx` (90) |
| `Zurich Crime Premium` | the same joins → `zurich_crime_master_gate` | `… - Crime (internal).xlsx` (10) / `… - Crime.xlsx` (7) |

Zurich's copy leaves out `Policy Issued Date Date`, `Transaction Creation Date Date` and Looker's
`Transaction ID`, and puts the NetSuite transaction ID under `Transaction ID` (a rename on that
output). pipeui writes Premium and Crime as separate files. The sent workbook has them as two sheets
(`Premium`, `Crime`), so copy them into one workbook before sending.

> **Parity (October 2026).** The AC (both copies) and Crime (both copies) match every cell of the
> send. Premium matches otc's output exactly. The send also filled `High Limit` by hand on 14
> Crime-only policies (otc leaves it blank) and changed one PLIGA cell in Zurich's copy.
