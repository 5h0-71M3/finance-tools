# Chaucer BDX Process

# Overview

This page covers the monthly **Chaucer** BDX, a US surplus lines cyber file reported under the
subsidiary **Coalition, Inc**. It's a **Day 10** deliverable. Chaucer takes a quota share of each
policy (`Chaucer %`, which was `10.0%` or `20.0%` in October 2026). The otc script writes **one**
Excel file to Downloads. It has one sheet and no row-number / index column:

```
ChaucerAccountCurrent-<Month> <YYYY>.xlsx
```

The month (spelled out) and year come from **today minus 15 days**. A build on 2026-11-06 lands
on 2026-10-22, so the file is `ChaucerAccountCurrent-October 2026.xlsx`. (The script works this
date out when the otc server starts, not when you call the route, so restart it if it has been
running since last month. The route takes the year from `Day15Reporting` rather than
`Day10Reporting`, but both use the same today-minus-15-days date, so it makes no difference.)

The analyst then makes the **two files that go to Chaucer** by hand from that file (steps 9-13):

```
ChaucerAccountCurrent-<Month> <YYYY> (Post July 2024).xlsx       <- sheets: Post July 2024, NJ (Post July)
ChaucerAccountCurrent-<Month> <YYYY> (Post October 2025).xlsx    <- sheets: Post October 2025, NJ (Post Oct)
```

**What's in the file.** It's the NetSuite Chaucer Account Current export with these changes:

- 21 Surplus 3.0 columns looked up from the STM Limits Report and added at the end
- the limit columns cleaned, given the sign of `Total Gross Written Premium (GWP)`, and multiplied
  by `Chaucer %`
- soft deletes relabelled
- `Reputational Harm Loss.1` deleted
- cut down to the transactions on the month's Cyber Master File

There are no renames, no date, zip or percentage reformatting, and no Looker reports. The premium
columns (`Chaucer Bound Premium`, `Chaucer $ Commission to Coalition`, `Chaucer Net Premium`,
`Chaucer TRIA`) go out exactly as NetSuite exported them.

**What changed recently.** In October 2026, commit 16db45f added
`Data Recovery and Computer Replacement Costs`. It comes from the STM Limits Report and is treated
as a limit (step 5). In November 2026 the Master gate started reading `Policy Subsidiary`, falling
back to `Subsidiary [Agency Customer]` (step 8). That change is still uncommitted in the working
tree, and it made no difference to the October 2026 file.

The steps below were checked against the October 2026 file. That's
`ChaucerAccountCurrent-October 2026.xlsx`, built on 2026-11-06 from
`ChaucerAccountCurrentSMResults432.csv` and `DataQualityLimitsSTMResults904.csv`. Following steps
1-8 reproduces it exactly: the same 107 columns in the same order, the same 171 rows, and no
differing cells. They also reproduce September's `ChaucerAccountCurrent-September 2026 (Data
Recovery).xlsx` exactly. Steps 9-13 reproduce the two October 2026 sent files (both sheets of
each), also with no differing cells.

# Reports

## Netsuite

- **[Chaucer Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6170&whence=)**
  (saved search 6170, exports as `ChaucerAccountCurrentSMResults<n>.csv`, for example
  `ChaucerAccountCurrentSMResults432.csv`). This is the spine of the file. The October 2026
  export had 10,088 rows and 87 columns, including `Reputational Harm Loss` **twice**. The second
  copy shows up as `Reputational Harm Loss.1`.

  The script doesn't read this from a production folder. It reads the **most recently modified**
  file in `~/Downloads` whose name starts with `ChaucerAccountCurrentSMResults`, saved in the last
  30 days. Make sure the newest one is the export you want before running.

  NetSuite saved searches are usually set to filter `Modified Date` to the previous day. Edit the
  search, remove that filter, Preview, then Run before exporting.

  > Note: `ChaucerAccountCurrentSMResults` is the **export**. `ChaucerAccountCurrent-<Month>
  > <YYYY>` is the **delivered** file. Don't mix them up when you open files from Downloads.

- **[STM Limits Report](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=8180&whence=)**
  (saved search 8180, exports as `DataQualityLimitsSTMResults<n>.csv`, for example
  `DataQualityLimitsSTMResults904.csv`). The script finds the most recent one in `~/Downloads`
  the same way. It's a big file (about 445,000 rows). Only these **22** columns are used:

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

  For the lookup (Vlookup, Xlookup, Index-Match, etc.), the key column is **`Internal ID`** on
  both sides: the Account Current's `Internal ID` against the STM Limits Report's `Internal ID`.
  Bring the other 21 columns across **in the order above**, as new columns at the end of the file
  (step 2). A row with no match comes across blank. In October 2026 every row matched.

  `Data Recovery and Computer Replacement Costs` (added October 2026) is only on this report. It
  isn't on the Chaucer Account Current export.

No other report is joined onto this file. Earlier versions of this page listed the Looker
Industries Report (`Employee Count`, `Attachment Point`) and the Looker Endorsement Report
(`Package Keys`). The script doesn't load either one for Chaucer, and the file has none of those
columns, so skip them. The page also said to join the limits on `Transaction ID`. The only join is
on `Internal ID`.

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `2026-10/Masterfile-Cyber-10.2026-2026-11-01.xlsx`). You pass the file name to the Day 10
  route. If the file isn't in the month's folder (or in `<YYYY>/<YYYY-MM>`), the script tries the
  previous month's folder.

  It's a **row filter only** (step 8). On the `Master` sheet, keep the rows where **both**:

  - `Chaucer Quota Share` is greater than 0 (on the Master it's a decimal, such as `0.1`), **and**
  - the subsidiary is exactly `ProForma : GAAP : MGA Consolidation : Coalition, Inc` (the US
    entity, with nothing after `Coalition, Inc`)

  For the subsidiary, use `Policy Subsidiary`. Where that's blank or `0` (after trimming spaces),
  use `Subsidiary [Agency Customer]` from the **same row**. On an older Master with no
  `Policy Subsidiary` column, use `Subsidiary [Agency Customer]` for every row. (This used to be
  `Subsidiary [Agency Customer]` alone.)

  Take the `Internal ID` values from those Master rows. For the lookup (Vlookup, Xlookup,
  Index-Match, etc.), the key column is **`Internal ID`** on both sides: keep only the BDX rows
  whose `Internal ID` is on that list. Nothing comes across from the Master. In October 2026, 171
  Master rows passed and all 171 were on the export.

  Earlier versions of this page left out the Master gate. Without it you'd send all 10,088
  export rows.

## Other references

- [OTC Commission Rate Google Sheet](https://docs.google.com/spreadsheets/d/1yHG90_XFwbneIrGhwgpDMNjelcn2BK90j36lu5BEijo/edit?gid=1587427731#gid=1587427731).
  The script doesn't use it. It's only for the optional commission check at the end of
  Formatting.

# Formatting

Work through these in order. Steps 1-8 make the script's file, and steps 9-13 make the sent files.

**Open the export as text first.** The script's file keeps NetSuite's text exactly: dates read
like `10-11-26`, percentages like `10.0%`, zip codes like `02134`. If you double-click the CSV,
Excel turns the dates into real dates and the percentages into numbers, and drops leading zeros.
Then your file won't tie out. Import it instead (**Data → From Text/CSV**) and set every column to
**Text** except these:

- `Internal ID`
- the limit columns in step 4
- the premium columns: `Total Gross Written Premium (GWP)`, `Chaucer Bound Premium`,
  `Chaucer $ Commission to Coalition`, `Chaucer Net Premium`, `Total TRIA`, `Chaucer TRIA`
- `Revenue`, `Gross Profit / Net Revenue`, `Schedule Rating Modification`, `Phising Sublimit` and
  `Excess Layer`

Do the same when you import the STM Limits Report.

1. **Delete the duplicate `Reputational Harm Loss`.** The export has it twice. Delete the second
   copy (`Reputational Harm Loss.1`). That's the **only** column you delete, and it leaves 86
   columns.

2. **Add the Surplus 3.0 columns.** Look up the 21 STM Limits Report columns on `Internal ID`
   (see Reports). Add them at the end in the order listed there, from `Surplus 3.0` to
   `Data Recovery and Computer Replacement Costs`. That makes 107 columns. Don't fill blanks yet.
   Step 5 does that for the ones that are limits.

3. **`Transaction Description`: the soft delete pass.** Only cells that read exactly `soft delete`
   change:

   - the row's `Total Gross Written Premium (GWP)` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything else stays as it is (`Issuance`, `Endorsement`, `Cancellation - Flat`,
   `Cancellation - Pro-Rated`, `Reinstatement`). There's no binder-edit pass, and
   `Transaction Type` is left as NetSuite sent it. In October 2026 two soft deletes made it
   through the Master gate. Both were negative, so both became `Cancellation - Flat`.

4. **Know which limit columns you're cleaning.** Step 5 applies to these 45 columns, which fall
   into three groups.

   **(a) From the export, cleaned and multiplied once (25):**

   ```
   Aggregate Total Limit, Total Limit, Chaucer Limit of Liability, SIR,
   Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
   PCI Fines and Assessments, Breach Response, Breach Response Costs,
   Crisis Management and Public Relationship, Ransomware and Cyber Extortion,
   Business Interruption And Extra Expense, Digital Asset Restoration, Funds Transfer Fraud,
   Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
   Systems Integrity Restoration, Computer Replacement, Technology E&O, Service Fraud,
   Reputational Harm Loss, MPL Sublimit
   ```

   **(b) From the export, cleaned and multiplied once (5):**

   ```
   Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit,
   Funds Transfer Liability Sublimit, Criminal Reward Sublimit, Court Attendance Sublimit
   ```

   These get exactly the same treatment as group (a). They're listed separately because, **up to
   and including the October 2026 file**, the script applied the quota share to them twice: it
   listed each name twice. For example, Internal ID 10593547 (`10.0%`) has an
   `Invoice Manipulation Sublimit` of `25000`. That went out as `250` in October 2026; the correct
   value, and what the script produces from November 2026 on, is `2500`. The script was fixed on
   2026-11-20. If you're rebuilding or comparing against an October 2026 or earlier file, expect
   these five columns to be smaller by a factor of `Chaucer %` (10 times on `10.0%` rows).

   **(c) From the STM Limits Report, cleaned and multiplied once (15):**

   ```
   Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
   DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
   CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
   CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
   Per Event Limit, Data Recovery and Computer Replacement Costs
   ```

   **Leave these alone**, even though they look like limits:

   - `Phising Sublimit` (NetSuite's spelling). The script's list says
     `Phishing/Impersonation Repair`, which isn't on the export, so this column never gets cleaned.
     It keeps its blanks (102 in October 2026), the sign it was exported with, and the full 100%
     value.
   - `Non-IT Vendor CBI` and `Anyone Claim (Unlimited Reinstatements)` from the STM Limits Report.
     Blanks stay blank.
   - `Excess Layer`, `Revenue`, `Gross Profit / Net Revenue`, `TCPA`, `Primary Insurance`,
     `Enhanced Waiting Period (Y/N)` and the other text columns.

5. **Clean the limit columns.** On each column in step 4 (a), (b) and (c):

   1. Empty / blank cells become `0`. Text values of `none`, `no` or `-` also become `0`. Strip out
      `$` signs and thousands commas.
   2. Take the **absolute value** and drop any decimals (cut them off, don't round), so `10000.0`
      becomes `10000`.
   3. **Sign alignment.** Give the cell the same sign as that row's
      `Total Gross Written Premium (GWP)`: negative when GWP is negative, positive otherwise. A GWP
      of exactly 0 (NetSuite exports it as `.00`) counts as positive. GWP decides the sign, not the
      sign the limit came in with. Use GWP here, not `Total Bound Premium`.
   4. **Multiply by `Chaucer %`** read as a decimal (`10.0%` → `0.10`, `20.0%` → `0.20`). Don't
      round the result.

   Run 1-4 **once** on every column, including group (b).

   Examples from October 2026:

   - Internal ID 10467414 (GWP `-150000.00`, `10.0%`): `Aggregate Total Limit` `-10000000` →
     `-1000000`.
   - Internal ID 10547545 (GWP `-139649.00`, `10.0%`): `Data Recovery and Computer Replacement
     Costs` `-5000000` → `-500000`. `Data Recovery` was blank on 101 of the 171 rows, and those go
     out as `0`.
   - Internal ID 10505425 (`20.0%`), group (b): `Criminal Reward Sublimit` `5000` →
     `5000 × 0.2 = 1000`. (The October 2026 file has `200`, from the old double multiplication.)

6. **Leave everything else as exported.** In particular:

   - **Dates** stay as NetSuite's text (`10-11-26`). There's no `m/d/yyyy h:mm:ss` conversion.
   - **Zip codes** stay as exported text. The script doesn't pad them (every October 2026 zip
     already had 5 digits).
   - **`Chaucer %` and `Broker Commission %`** stay as text, like `10.0%` and `22.5%`. There's no
     two-decimal reformatting.
   - **`Module`** stays blank, because the export has it empty. The sent files fill it (step 11).
   - **Premium columns** aren't recalculated.

   Earlier versions of this page said to reformat dates, pad zips, reformat percentages, and blank
   a `Retro Short Date` of `1900-01-00`. The script does none of these. There's also no
   `Retro Short Date` column on this export. It has `Retroactive Date`, which is left as is.

7. **Keep the export's row order.** The script doesn't sort. The October 2026 export came sorted by
   `Coalition Policy Number`.

8. **Apply the Master File filter.** Keep only the rows whose `Internal ID` passes the Master gate
   in the Reports section. It's a pure row filter, so it doesn't matter when you do it. The script
   does it last. Then **save as Excel** (`.xlsx`, one sheet, no index / row-number column) under
   the file name in the Overview.

## The files sent to Chaucer (by hand)

The script stops at step 8. These steps are what the analyst did to make the sent files in
September and October 2026. Both months are filed in `Account Current/<YYYY-MM>/Day 10/`. Rows,
columns and every value not listed below are the same as in the script's file.

9. **Split the rows by `Policy Effective Date`** into two workbooks, keeping the row order:

   - **Post July 2024**: `Policy Effective Date` from 7/1/2024 to 9/30/2025. Name the sheet
     `Post July 2024`. October 2026 had 6 rows and September had 20.
   - **Post October 2025**: `Policy Effective Date` on or after 10/1/2025. Name the sheet
     `Post October 2025`. October 2026 had 165 rows and September had 142.

   Both keep all 107 columns. Neither September nor October had a row effective before 7/1/2024.
   If one turns up, check with the team where it goes. (The Day 10 route's notes say "Split Pre-
   and Post-July 2024 Effective".)

10. **Turn the date columns into real dates**, shown as `mm-dd-yy`. The columns are
    `Policy Effective Date`, `Policy Expiration Date`, `Transaction Effective Date` and
    `Transaction Effective (Bind) Date`. The October 2026 Post July 2024 file left
    `Transaction Effective (Bind) Date` as text, but every other sheet in September and October
    converted all four. Leave `Account Current Month End`, `Current Month End` and
    `Retroactive Date` as text.

11. **Fill `Module`** with the module number from `Full Policy`. That's the two digits after the
    hyphen, as a number: `CMP1143625-02` → `2`, `CLP1157502-00` → `0`. Leave it blank where
    `Full Policy` is a Coalition number such as `C-4LPT-174574-CEPMM-2026`. In October 2026 this was
    done on both files. In September it was done on the Post October 2025 file only.

12. **Fill blank `Non-IT Vendor CBI` cells with `0`.** In October 2026 this was done on the Post
    October 2025 file only (163 blanks). September didn't do it. Treat it as optional and ask the
    team which way Chaucer wants it.

13. **Update the NJ tab** in each workbook. It's a running list carried forward from last month's
    sent file. Copy last month's NJ tab, then append this month's rows whose `Insured State` is
    `NJ`, in file order. Use three columns: `Internal ID`, `Coalition Policy Number` and
    `NJ Transaction Number`. Leave `NJ Transaction Number` blank if NetSuite has none.

    - **`NJ (Post Oct)`** in the Post October 2025 workbook. October 2026 added its 6 NJ rows (4
      of them with an `NJ Transaction Number`) to September's 42, for 48.
    - **`NJ (Post July)`** in the Post July 2024 workbook. It has a fourth column,
      `Policy Issued Date`. October 2026 had no NJ rows in this split, so the tab was carried over
      unchanged (87 rows).

    The script doesn't build these tabs. The route's notes only mention them.

Save both as `.xlsx` with the names in the Overview.

## Optional sanity checks

The script doesn't validate this file, and there's no automatic commission-rate check for Chaucer.
These held on every row of the October 2026 file. Read `Chaucer %` as a decimal:

- `Chaucer Bound Premium` = `Total Gross Written Premium (GWP)` × `Chaucer %`
- `Chaucer Net Premium` = `Chaucer Bound Premium` − `Chaucer $ Commission to Coalition`
- `Surplus 3.0` is `Yes` or `No` on every row (92 `Yes` and 79 `No` in October 2026)
- `Total TRIA` and `Chaucer TRIA` are both 0

Allow $0.02 on each. The export has no `Coalition Commission %` column. To check the rate, divide
`Chaucer $ Commission to Coalition` by `Chaucer Bound Premium`. In October 2026 that came to
34.50% on every row with premium, give or take rounding on small premiums. Earlier versions of
this page gave the OTC sheet rates as 33.50% for policies effective before 7/1/2024, 34.50% on or
after, and a 1.00% brokerage fee. If a rate looks off, confirm it against the
[OTC Commission Rate sheet](https://docs.google.com/spreadsheets/d/1yHG90_XFwbneIrGhwgpDMNjelcn2BK90j36lu5BEijo/edit?gid=1587427731#gid=1587427731).

# Renames and Deletions

## Renames

**None.** Every column goes out under its export or STM Limits Report name, including
`Chaucer %`, `SIR` and the `Run-Off` columns. Earlier versions of this page renamed `Chaucer %` to
`Chaucer Quota Share`, `SIR / Attachment Point` to `SIR`, and the `Run-Off` columns to
`Run Off ...`. The script does none of that. (`Chaucer Quota Share` is the Master's column name,
not the BDX's.)

## Deletions

- The duplicate `Reputational Harm Loss.1` column (step 1).
- Everything the Master gate filters out (step 8).

That's all. Earlier versions of this page also deleted `Quote Coalition Policy Number` and
`Internal ID.1`. Neither one is on this export.

## Output

```
ChaucerAccountCurrent-<Month> <YYYY>.xlsx                       <- script; Sheet1, 107 columns
ChaucerAccountCurrent-<Month> <YYYY> (Post July 2024).xlsx      <- sent; 107 columns + NJ (Post July)
ChaucerAccountCurrent-<Month> <YYYY> (Post October 2025).xlsx   <- sent; 107 columns + NJ (Post Oct)
```

The column order is the export's 86 columns (without `Reputational Harm Loss.1`), then the 21 STM
Limits Report columns. The October 2026 sent files are in `Account Current/2026-10/Day 10/`. A
copy of the script's file is in its `Base` subfolder, and the control file is in `Support`.

The file is saved and sent as Excel. Earlier versions of this page said it goes out as a CSV, but
the script writes `.xlsx` and the September and October 2026 sent files are `.xlsx`.

## Tie out against the control file

The Day 10 run writes `Day 10 Control - <today>.csv` to Downloads. Its `Chaucer` column holds the
sum of `Chaucer Bound Premium` (first row) and the count of `Internal ID` (second row) for the
script's file. For October 2026 (`Day 10 Control - 2026-11-06.csv`) those were **879,823.35** and
**171**.

- The two sent files together should match it. October 2026 had 6 + 165 = 171 rows.
- The control file is written at the very end of the route. If a later carrier fails, no new
  control file is written, and an older one from the same day may be left in place. In that case,
  total `Chaucer Bound Premium` and count `Internal ID` on your file yourself.
- Only flag a premium variance greater than **$0.05**.

## Anything else

**Another way the file gets written.** The `/chaucer/us` route builds the same file under the same
name. It uses the Master selected in the app instead of a file name, and it writes no control
file.

**After sending.** The `/reported` route marks the Master rows as reported. It sets
`Reported - Chaucer` to `Yes` for rows with `Chaucer Quota Share` > 0 and a US
`Subsidiary [Agency Customer]`. That route still reads only `Subsidiary [Agency Customer]`. It
doesn't use the `Policy Subsidiary` fallback from step 8.

**Not covered here.** The `Chaucer Risk BDX ... (Post July 2024)` and `(Post October 2025)` files
in the month's `Day 10/Risk` folder are a separate deliverable. The Day 10 route doesn't build
them.

# Current Pending / Known Gaps

- **Double quota share on five sublimits — fixed 2026-11-20.** `Proof of Loss Preparation
  Expenses`, `Invoice Manipulation Sublimit`, `Funds Transfer Liability Sublimit`,
  `Criminal Reward Sublimit` and `Court Attendance Sublimit` were multiplied by `Chaucer %` twice
  because the script's limit list named them twice. Files sent up to and including October 2026
  have them 10 times too small on `10.0%` rows and 5 times too small on `20.0%` rows. From November
  2026 the share applies once. Whether to correct the files already sent to Chaucer is still open.
- **`Phising Sublimit` never gets cleaned.** It goes out at 100%, keeps its exported sign, and
  keeps its blanks, because the script's list uses a different name (step 4).
- **The sent-file steps change from month to month.** The `Module` fill, the `Non-IT Vendor CBI`
  zero fill and the bind-date conversion were done on some sheets and not others (steps 10-12).
  It's worth agreeing a fixed list with the team.
- **Commission rate.** There's no automatic check. Confirm against the OTC sheet when in doubt (see
  the sanity checks).


# Running it in pipeui

Report in pipeui: **`Chaucer AC`** (Day 10), built from otc's `ChaucerBDX` on 2026-12-09.
Set it up once with `uv run finance-tools allianz-intl-bdx setup --country chaucer` (re-runnable; it
only changes what's missing). Each month: download the exports into Downloads (pipeui's watch folder
loads them), load the month's Cyber Masterfile (the `Master` report), then **Data → Chaucer AC → Outputs → Build output files**.
`uv run finance-tools allianz-intl-bdx check --month <YYYY-MM> --country chaucer` builds the same files
and diffs them with what was sent.

**Inputs:** the NetSuite export (search 6170), the Master (raw, on `Internal ID`) and the STM Limits
report (Surplus 3.0, prepped to `Lim *`, on `Internal ID`).

**Steps** (function set `Chaucer US BDX`): `chaucer_master_gate` → `chaucer_limits` (the Surplus 3.0
columns; each limit filled with the GWP's sign and × `Chaucer %` once) → `chaucer_date_book`
(`Policy Effective Date` from 10/1/2025 → Post October 2025, else Post July 2024) → `carrier_ac_formats`.

**Outputs:** `ChaucerAccountCurrent-<Month> <YYYY> (Post July 2024).xlsx`, `… (Post October 2025).xlsx`
(107 columns) and `Chaucer US Control - <YYYY-MM>.csv`. The NJ tabs aren't built.

> **Parity.** October 2026: every cell matches today's otc. The October send differs where otc applied
> `Chaucer %` twice (fixed in otc 2026-11-20) and on `Module` (blank in the 11-06 export, filled in
> the send). **November 2026:** rows match, but the send left the coverage limits at 100%; pipeui
> (and otc) multiply them by `Chaucer %`. Which one Chaucer should get is an open question.
