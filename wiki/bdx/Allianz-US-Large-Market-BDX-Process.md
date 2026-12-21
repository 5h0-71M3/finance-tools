# Allianz US (Large Market) BDX Process

# Overview

This page covers Allianz's US entity, new paper (the "Large Market" bookroll). It's a **Day 5**
monthly deliverable, built from the same source in the same pass as the Runoff file. pipeui writes
**three** files and the otc script writes **two**:

```
AllianzAccountCurrentResults - Admitted - MM.YYYY.csv
AllianzAccountCurrentResults - Non-Admitted - MM.YYYY.csv
AllianzAccountCurrentResults - Multi-National - MM.YYYY.xlsx   <- pipeui only
```

The month and year in the file names depend on how you build them:

- **pipeui** uses the month you pick when you build (`{MM}.{YYYY}`).
- **The otc script** uses **today minus 15 days**. A build on 2026-10-06 lands on 2026-09-21, so
  the files are `... - Admitted - 09.2026.csv` and `... - Non-Admitted - 09.2026.csv`.

Save the CSVs without a row-number / index column.

**What's in scope.** Allianz US moved onto new paper for policies effective on or after
**7/13/2026**. A row belongs here when its `Policy Effective Date` is on or after 7/13/2026. That's
the only test: `Insurance Program` plays no part in the split, so the name "Large Market" covers
every program on the new paper. Rows before 7/13/2026, and rows with a blank or unreadable
`Policy Effective Date`, are the Runoff book, covered on
[Allianz-US-Runoff-BDX-Process.md](Allianz-US-Runoff-BDX-Process.md).

> Note: an earlier version of this page split on 07.15.2026 **and** `Insurance Program` =
> `Large Market`. Both the otc script (`AllianzUSBDX.LARGE_MARKET_START`) and pipeui
> (`LARGE_MARKET_START`) now use 7/13/2026 with no program test. `Insurance Program` now only
> drives the commission columns (step 22).

The new paper is split three ways, with no overlap and nothing dropped:

- policies the Master tab flags as Multi-National → **Multi-National** (pipeui only)
- otherwise `Market` = `ADMITTED` → **Admitted**
- everything else → **Non-Admitted**

> Note (otc script): since 2026-11-20, `AllianzNewPaper` keeps only rows effective on or after
> 7/13/2026, the same rule as pipeui, so each row lands on exactly one of Runoff, Admitted or
> Non-Admitted. Before that fix its new-paper filter was commented out, and otc Admitted /
> Non-Admitted files built **before 2026-11-20** split the whole Account Current by `Market`, so
> their Runoff rows also went out on the Runoff file. There's still no Multi-National split in otc.

The steps below build the files pipeui writes. pipeui was checked against the September 2026
files that were sent. Where the otc script does something different, the step has a "Note (otc
script)". All the differences are also collected under
[otc script vs pipeui](#otc-script-vs-pipeui).

# Reports

## Netsuite

- **[Allianz - US Account Current](https://5118830.app.netsuite.com/app/common/search/searchresults.nl?searchid=6418&whence=)**
  (saved search 6418, exports as `AllianzAccountCurrentResults<n>.csv`, for example
  `AllianzAccountCurrentResults820.csv`). This is the spine of the file, and it's the **same
  export the Runoff file uses**: you pull it once and split it. Every other report is looked up
  onto it. Two things to know about the raw export:
  - it has **102 columns**
  - **`Internal ID` is exported twice** (the first two columns). Delete the second copy.

  Both pipeui and the otc script only accept a file name with the search number right after
  `Results`, so a deliverable written back into Downloads isn't read as the source.

- **STM Limits Report** (saved search 8180, exports as `DataQualityLimitsSTMResults<n>.csv`).
  It supplies the Surplus 3.0 coverages. Only these **22 columns** are used. Ignore the rest of
  the file:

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
  both sides. A policy with no limits row comes across blank on all 21 columns.
  `Data Recovery and Computer Replacement Costs` was added in October 2026.

### Allianz Expo Bookroll

- **`Allianz Expo Bookroll <date>.csv`** (pipeui, since October 2026). It drives `Allianz Bookroll`
  (step 28). `finance-tools allianz-us-bdx expo-bookroll` builds it from the **Expo Renewal Book
  Analysis Skill Sheet** workbook in Downloads: the Coalition policies matched as "Matched - Expo
  renewal" (any confidence) on its `All Accounts` and `Outside Window` tabs, one row per policy.
  `All Accounts` rolls up every month, so later transactions on an earlier month's renewal still
  match. Re-run it whenever the sheet is updated. Look it up on **`Coalition Policy Number`**.

  You can also download just the `All Accounts` tab as CSV
  (`Expo Renewal Book Analysis Skill Sheet - All Accounts.csv`). The command takes whichever file
  is newer, `.xlsx` or `.csv`. With a CSV, it still reads `Outside Window` from the newest workbook
  in Downloads. Keep a copy of the workbook there, or those policies drop out.

  The NetSuite `Allianz - Bookroll` report the otc plan waits for was never built; otc still sends
  the four bookroll columns blank.

## Looker Reports

- **[Endorsement Report](https://thecoalitionworkshop.looker.com/dashboards/1606?Quote+Archived+or+Soft+Deleted+%28Yes+%2F+No%29=no&Quote+Batch+Effective+Date+Month=12+months&Fx+Conversion+Rate=Fixed+Exchange+Rate)**
  (look 3073, off dashboard 1606, exports as `Endorsements <YYYY-MM-DDTHHMM>.csv`). Use it to tie
  endorsements by UUID. For the lookup, go from the Account Current's
  **`Endorsement UUID (endts only)`** against the endorsement report's **`Endorsement Uuid`**.
  The key names are different on the two sides.

  `Package Keys` **isn't** a column in this export. You build it yourself from the `Config`
  column before the lookup (step 7).

  Watch the file name: `Endorsement Query` and `Endorsements Type` exports sit in the same
  Downloads folder. Both scripts only take `Endorsements` followed by the timestamp.

  Watch for duplicates too: if an `Endorsement Uuid` appears more than once, the lookup
  duplicates the Account Current row and inflates premium and policy counts. Check for duplicate
  UUIDs before you do the lookup.

- **[MPL - Premium Breakdown](https://thecoalitionworkshop.looker.com/looks/3551?toggle=det,fil)**
  (look 3551). It supplies the MPL premium. The columns used are `Quote Coalition Policy Number`
  and `Total Bound MPL Premium`. It's **lookup only**: none of its columns go into the file, you
  just read a value from it in step 16. For the lookup, go from the Account Current's
  **`Coalition Policy Number`** against the MPL report's **`Quote Coalition Policy Number`**. In
  pipeui the right-hand key is renamed `MPL Policy Number`.

- **[Kentucky Taxes](https://thecoalitionworkshop.looker.com/)** (DHD-910, exports as
  `[DHD-910; Draft] Kentucky Taxes <timestamp>.csv`). It supplies the four Kentucky columns on the
  Admitted and Multi-National files (step 27). Download it **without row numbers**: a blank first
  header makes pipeui read the file with no header. Look it up from the Account Current's
  **`External ID`** against **`Transaction ID Extid`** (e.g. `CCP1085365-00-KY-1000-N`).

## Master File

- **Master File** for the reporting month: the `Master` sheet of
  `Masterfile-Cyber-<M>.<YYYY>-<YYYY-MM-DD>.xlsx` in that month's Account Current folder (for
  example `2026-09`). A reissued Master keeps a suffix, such as
  `Masterfile-Cyber-7.2026-2026-08-01_R`.

  It does three jobs here:

  1. **Row filter** (step 23). Keep only the rows where `Allianz Quota Share` is greater than 0
     **and** the subsidiary is `ProForma : GAAP : MGA Consolidation : Coalition, Inc`. Use
     `Policy Subsidiary`, and where it's blank, `Subsidiary [Agency Customer]`. On an older Master
     with no `Policy Subsidiary` column, use `Subsidiary [Agency Customer]` for every row. Take the
     `Internal ID` values from those rows, then keep only the BDX rows whose `Internal ID` is on
     that list. Apply it to each file separately.
  2. **Multi-National split** (step 2, pipeui only). Look up `Multi-National Policy` by
     **`Internal ID`** (Master) against **`Internal ID`** (Account Current).
  3. **State Fee** (step 28, pipeui only). Look up `Surcharges Remitted to Carrier (Passthrough)`
     on the same key.

  > Note: the two scripts fall back to the agency subsidiary slightly differently. The otc script
  > falls back row by row, and also treats a `Policy Subsidiary` of `0` as blank. pipeui treats
  > only an empty cell as blank. It then takes the **first** `Subsidiary [Agency Customer]` for
  > that `Internal ID`, and keeps one Master row per `Internal ID` (the first).

# Formatting

Work through these in order. Steps 3 through 26 are the same as on the Runoff file. The only
difference in that range is step 22, which depends on the book. Steps 27-29 are specific to these
files.

Run steps 2-29 once per file (Admitted, Non-Admitted, Multi-National). Everything except the
step 2 split and step 27 is the same on each pass.

1. **Delete the duplicate `Internal ID`.** The raw export has `Internal ID` twice, in the first two
   columns. Delete the second one. If your export also has a blank unnamed first column, delete
   that too.

2. **Split the book: keep the new paper, then split it three ways.** Add a helper column that is
   TRUE when `Policy Effective Date` is on or after `7/13/2026`. **Keep the TRUE rows.** The FALSE
   rows, including blank or unreadable dates, are the Runoff book.

   Then give each kept row one file, in this order:

   - The Master tab's `Multi-National Policy` is yes (`Yes`, `TRUE`, `Y` or `1`) → **Multi-National**
   - Otherwise, `Market` (trimmed, compared without case) is exactly `ADMITTED` → **Admitted**
   - **Everything else** → **Non-Admitted**

   "Everything else" means everything: `SURPLUS`, `EXCESS` and a blank all go to Non-Admitted. The
   three files together are the whole new-paper population. Check that the row counts add up to
   it before you go on.

   > Note (otc script): otc has no Multi-National file, and it doesn't drop the Runoff rows here
   > (see the Overview). Its Admitted file is every row with `Market` = `ADMITTED`, and its
   > Non-Admitted file is every other row.

<!-- CANONICAL BLOCK START: steps 3-26 are shared verbatim between Allianz-US-Runoff-BDX-Process.md and Allianz-US-Large-Market-BDX-Process.md - edit both -->

3. **`Transaction Description`: the soft delete pass.** Look at the `Transaction Description`
   column. Only cells that read exactly `soft delete` change:

   - the row's `Total Bound Premium` is **negative** → `Cancellation - Flat`
   - anything else (positive, or exactly 0) → `Endorsement`

   Everything that isn't `soft delete` stays as it is. The other values you'll see in this column
   are `Issuance`, `Endorsement`, `Cancellation - Flat`, `Reinstatement` and
   `Cancellation - Pro-Rated`. This pass doesn't touch any of them.

4. **`Transaction Description`: the binder edit pass.** This pass uses **`External ID`**, not
   `Transaction ID`. Split the `External ID` on `-` and look at the **last** segment. If it is
   exactly `BE1`, `BE3` or `BE5`, **and** the description isn't already `Endorsement`:

   - `Total Bound Premium` **negative** → `Cancellation - Flat`
   - `Total Bound Premium` **positive** → `Reinstatement`

   A premium of exactly 0 is left alone, because the test is strictly greater than or less than 0.
   And only those three suffixes count: `CCP1029331-03-VA-1001-E-BE1` gets relabelled,
   `CCP1063052-00-FL-1001-E-BE2` doesn't, and `CCP1063052-00-FL-1001-E-BE3` does.

   Do this **after** step 3. Step 3 sets some descriptions to `Endorsement`, and this pass skips
   rows that already read `Endorsement`.

5. **`Transaction Type`.** Where `Renewal of Policy` is blank, the type is `New`. Where it's
   filled, the type is `Renewal`. This **overwrites** whatever NetSuite put in the column. Don't
   try to keep the existing values.

6. **`External ID`: strip the UUID out of DELETED IDs.** Split the `External ID` on `-`. If any
   segment is exactly `DELETED`, delete segments 4 through 8 (the five-part UUID) and join the rest
   back together. For example, this:

   ```
   CCP1001157-06-DELETED-15adca74-34e0-4a90-9f26-fb4d60001701-CA-1000-RND
   ```

   becomes:

   ```
   CCP1001157-06-DELETED-CA-1000-RND
   ```

   Leave any `External ID` without a `DELETED` segment exactly as it is.

7. **Build `Package Keys` on the endorsement report.** Do this on the endorsement export, before
   the lookup. The `Config` cell holds JSON. Work through it in this order, because the last two
   rules overwrite the first:

   1. If `package_keys` is present and has at least one entry, join the entries with `, `. If the
      `package_keys` key is present but empty, the value is the literal `endorsement_replacement`.
      If the key isn't there at all, leave it blank.
   2. **Then**, if `erp` is present (and not null), add `, erp` to the end.
   3. **Then**, if `cancellation_date` is present (and not null), overwrite the whole value with
      exactly `cancellation`. This replaces everything, including any `, erp` you just added.

   The otc script also builds `Coverage Instances Keys`, `ERP Keys` and `Cancellation Keys` here.
   All three are deleted in step 25, so you don't need them for the file.

8. **Look up the endorsement report** on the key in the Reports section
   (`Endorsement UUID (endts only)` against `Endorsement Uuid`). Bring across the endorsement
   columns, including `Package Keys`.

   The Account Current report **already has its own `Endorsement Label`** column, and the
   endorsement report brings a second one. Keep both. Rename the **Account Current** one to
   `Endorsement Label_endts`, and leave the Looker one as plain `Endorsement Label`. It looks like
   a mistake, but the file has always gone out this way. Both the otc script and pipeui produce
   it, so keep it or your file won't tie out.

9. **The Package Keys cancellation override: do nothing.** This step only keeps the numbering
   in line with the process. The otc script is meant to force `Package Keys` to `cancellation`
   when the endorsement lookup found nothing but NetSuite's `Endorsement Label_endts` reads
   `CANCELLATION/REINSTATEMENT ENDORSEMENT`. As written, that override never fires, and pipeui
   doesn't have it at all. **Don't apply it by hand.**

10. **Drop the zero-premium endorsement replacements.** Remove rows where `Total Bound Premium` is
    exactly 0 **and** `Package Keys` reads exactly `endorsement_replacement`. It has to be that
    exact value. A row reading `endorsement_replacement, erp` stays.

11. **Look up the STM Limits Report** on `Internal ID`, and bring across the 21 columns listed in
    the Reports section (everything except the `Internal ID` key).

12. **Clean the 27 NetSuite limit columns.** These limit columns come from the Account Current
    report itself:

    ```
    Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
    PCI Fines and Assessments, Breach Response, Cyber Extortion, Digital Asset Restoration,
    Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party,
    Pollution, Computer Replacement, Technology E&O, Service Fraud,
    Court Attendance Sublimit, Criminal Reward Sublimit, Funds Transfer Liability Sublimit,
    Invoice Manipulation Sublimit, Reputational Harm Loss,
    Crisis Management and Public Relationship, Business Interruption And Extra Expense,
    Proof of Loss Preparation Expenses, Phising Sublimit (or Phishing Sublimit), MPL Sublimit,
    Breach Response Cost, Systems Integrity
    ```

    > Note: older exports spell the phishing column `Phising Sublimit`. The November 2026 export
    > (`AllianzAccountCurrentResults820`) spells it `Phishing Sublimit`. Both scripts clean
    > whichever one is there. See the column order in step 26 for which name goes out.

    On each one:

    1. Empty / blank cells become `0`.
    2. Strip out `$` signs and thousands commas.
    3. Text values of `-`, `none` and `no` become `0`.
    4. Convert to a whole number with no decimals, so `10000.0` becomes `10000`.
    5. **Sign alignment.** Take the absolute value, then give the cell the same sign as that row's
       `Total Bound Premium`. If the premium is negative, the limit shows negative. If it's
       positive, the limit shows positive.

    The row's premium decides the sign, not the sign the limit cell came in with. That matters
    because the `-` cleanup in part 3 replaces every `-` in a text value with `0` before the sign
    is set. So a text `-5,000` becomes `05000` and then takes the premium's sign.

    These 27 are **not** multiplied by the quota share. The Account Current's own limit columns
    already carry Allianz's share.

13. **Clean the 15 STM limit columns, then multiply them by the quota share.** These limit columns
    came across in step 11:

    ```
    Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown,
    DBI Systems Failure, Contingent Business Interruption (CBI), CBI Security Failure,
    CBI System Failure, CBI Voluntary Shutdown, CBI Non IT Security Failure,
    CBI Non IT System Failure, Missed Bid, Corrective Action Plan, Enhanced Privacy,
    Per Event Limit, Data Recovery and Computer Replacement Costs
    ```

    Run the same five-part cleanup as step 12, **and then** multiply each one by
    `Allianz Quota Share %` as a decimal. That column comes in as text with a `%` on the end, so
    read `20.0%` as `0.20` before you multiply. The shares you'll see are `20.0%`, `15.0%`,
    `25.0%`, `5.0%`, `10.0%` and `100.0%`.

    `Data Recovery and Computer Replacement Costs` was added to this list in October 2026. The
    STM Limits Report is a 100% report, which is why these are scaled and the 27 in step 12 aren't.

    The other six STM columns (`Surplus 3.0`, `Non-IT Vendor CBI`,
    `Anyone Claim (Unlimited Reinstatements)`, `Run-Off`, `Run-Off Start Date` and
    `Run-Off End Date`) aren't cleaned or scaled. They pass through as they came in.

    Step 12's rounding happens *before* this multiplication, so these 15 can end up with decimals.
    The 27 in step 12 never do.

14. **Seven limit names that don't exist: no action.** Both scripts also look for these names,
    don't find them in any source, and move on silently:

    ```
    Breach Response Costs Sublimit, Crisis Management and Public,
    Business Interruption And Extra, Systems Integrity Restoration,
    Proof of Loss Preparation Expenses Sublimit, Breach Response Costs,
    Phising Sublimit / Phishing Sublimit (whichever one your export doesn't have)
    ```

    Several are near-misses for real columns, such as `Crisis Management and Public` and the real
    `Crisis Management and Public Relationship`. Don't add them, and don't map them onto the real
    columns.

15. **`MPL Total Limit 100%` and `Allianz MPL Limit`.** Both are straight copies of the cleaned
    `MPL Sublimit` from step 12, so the two columns are identical. `MPL Sublimit` is a NetSuite
    column, so it isn't quota-shared.

16. **`Total MPL Premium`.** First, on the MPL report, clean `Total Bound MPL Premium` by
    stripping `$` signs and commas.

    Then **remove duplicates, including the first copy.** If a `Quote Coalition Policy Number`
    appears more than once in the MPL report, throw out **every** copy, not just the extras. Those
    policies are then treated as "not found".

    Now look up the Account Current's `Coalition Policy Number` against the de-duplicated MPL
    report:

    - **found** → `Total Bound MPL Premium` (the policy's 100% MPL premium)
    - **not found**, or removed as a duplicate → `0`

    Then align the sign: take the absolute value, and make it negative when that row's
    `Total Bound Premium` is negative.

    > Note (otc script): the otc script multiplies by `Allianz Quota Share %` here as well, so its
    > `Total MPL Premium` is Allianz's share, not 100%. pipeui and the September 2026 file use the
    > 100% figure above.

17. **`Allianz Bound MPL Premium`** = `Total MPL Premium` × `Allianz Quota Share %` (as a decimal).

    In the delivered file the quota share is applied **once**. A policy with $1,000.00 of MPL
    premium on a 20.0% share has a `Total MPL Premium` of 1,000.00 and an
    `Allianz Bound MPL Premium` of 200.00.

    > Note (otc script): because the otc script already applied the share in step 16, it applies it
    > **twice**. The same policy comes out at 200.00 and **40.00**. pipeui fixed this to match the
    > September 2026 hand edits.

18. **`Allianz Net MPL Premium`** = `Allianz Bound MPL Premium` less the Coalition commission on
    it, rounded to 2 decimals. Read `Coalition Commission %` as a decimal the same way. For example,
    200.00 at a 33.0% commission: `200.00 − (200.00 × 0.33) = 134.00`.

19. **`Total Cyber Premium`** = `Total Bound Premium` − `Total MPL Premium`.

20. **`Allianz Bound Cyber Premium`** = `Total Cyber Premium` × `Allianz Quota Share %` (as a
    decimal).

21. **`Allianz Net Cyber Premium`** = `Allianz Bound Cyber Premium` less the Coalition commission
    on it, rounded to 2 decimals. **TRIA isn't part of it.**

    `Allianz TRIA` isn't added back onto the net premium, and it isn't in the commission base. So a
    row with 1,000.00 of bound cyber premium, a 33.0% commission and 43.00 of `Allianz TRIA` comes
    out at **670.00**, not 713.00. Some other carriers' files handle TRIA differently. Don't
    "correct" it here.

22. **`Broker Commission %` and `MGA Commission %`.** This rule depends on the book from step 2:

    - **Runoff** → blank out both columns.
    - **New paper** (Admitted, Non-Admitted, Multi-National), where `Insurance Program`, trimmed,
      is anything other than exactly `Large Market` → `MGA Commission %` becomes `33.0%` and
      `Broker Commission %` is blanked.
    - **New paper, `Insurance Program` = `Large Market`** → keep NetSuite's values in both.

    > Note (otc script): the otc script doesn't do this step. Both columns go out as NetSuite sent
    > them. The rule comes from the hand edits to the September 2026 file, and pipeui does it.

23. **Apply the Master File filter.** Keep only the rows whose `Internal ID` passes the Master
    tab gate described in the Reports section. It's a pure row filter on `Internal ID`, so it
    doesn't matter when you do it. pipeui does it first, the otc script does it last.

24. **Yes/No and date formatting.** In the file pipeui writes, yes/no columns read `Yes` / `No`,
    except `TCPA`, which reads `TRUE` / `FALSE`. Dates read `m/d/yy` (for example `9/30/26`).

    > Note: pipeui only reformats columns that it loaded as true/false or as dates, so which
    > columns change depends on how pipeui typed them. The otc script leaves every cell as
    > NetSuite exported it. The `check` command treats `09-30-26`, `9/30/26` and `9/30/2026` as the
    > same value.

25. **Delete these nine columns** if they're there:

    ```
    Unnamed: 0, Internal ID.1, Coverage Instances Keys, Additional Premium,
    Config, Quote Status, Endorsement Created At Date, ERP Keys, Cancellation Keys
    ```

    Skip any that aren't there. That's expected.

26. **Put the columns in the delivered order.** pipeui writes this fixed order and drops any
    column that isn't on the list:

    ```
    Internal ID, External ID, Insured Name, Insured Primary URL, Policy Type, Policy Number,
    Module, Full Policy, Coalition Policy Number, Policy Effective Date, Policy Expiration Date,
    Transaction Effective Date, Date Created, Transaction Type, Transaction Description,
    Transaction Effective (Bind) Date, Aggregate Total Limit, Total Limit, Allianz Quota Share %,
    Allianz Limit of Liability, SIR / Attachment Point, Total Bound Premium, Allianz Bound Premium,
    Total Earned Premium, Total Unearned Premium, Broker Commission %, MGA Commission %,
    Coalition Commission %, Allianz $ Commission To Coalition, Allianz Net Premium, Total TRIA,
    Allianz TRIA, Tria Accepted (Yes / No), Broker, Broker Address, Broker City, Broker State,
    Broker Zip Code, Broker Reported License Number, Reported License Entity / Individual,
    Coalition Secondary Review, Carrier Referral, Account Current Month End, Current Month End,
    Policy Status Indicator, Comments, Insured Address Line 1, Insured Address Line 2, Insured City,
    Insured State, Insured Zip Code, Revenue, Gross Profit / Net Revenue, Industry, GICS Code,
    Network and Information Security, Regulatory Fines and Penalties, Multimedia Content,
    PCI Fines and Assessments, Breach Response, Crisis Management and Public Relationship,
    Cyber Extortion, Business Interruption And Extra Expense, Digital Asset Restoration,
    Funds Transfer Fraud, Reputation Repair, BI/PD - Third Party, BI/PD - First Party, Pollution,
    Computer Replacement, Technology E&O, Service Fraud, Reputational Harm Loss,
    Enhanced Waiting Period (Y/N), TCPA, Insurance Program, Market, Retroactive Date,
    NJ Transaction Number, Renewal of Policy, Currency, Retroactive Short Date,
    Extended Reporting Period, ERP Tail Date, Country, Primary Carrier, Excess Layer, Soft Delete,
    Binder Edit/Soft Delete Complete, Endorsement Label_endts, Endorsement Number,
    Endorsement UUID (endts only), Proof of Loss Preparation Expenses, Invoice Manipulation Sublimit,
    Phishing Sublimit, Funds Transfer Liability Sublimit, Criminal Reward Sublimit,
    Court Attendance Sublimit, MPL Sublimit, Breach Response Cost, Systems Integrity,
    Quote Coalition Policy Number, Endorsement Uuid, Endorsement Index, Endorsement Label,
    Endorsement Type, Cancellation or Reinstatement, Cancellation Reason, Cancellation Type,
    Form Code, Endorsement Updated At Date, Transaction ID, Package Keys, Surplus 3.0,
    Breach Response Separate Limit, DBI Security Failure, DBI Voluntary Shutdown, DBI Systems Failure,
    Contingent Business Interruption (CBI), CBI Security Failure, CBI System Failure,
    CBI Voluntary Shutdown, CBI Non IT Security Failure, CBI Non IT System Failure, Missed Bid,
    Corrective Action Plan, Enhanced Privacy, Per Event Limit, Non-IT Vendor CBI,
    Anyone Claim (Unlimited Reinstatements), Run-Off, Run-Off Start Date, Run-Off End Date,
    Data Recovery and Computer Replacement Costs, MPL Total Limit 100%, Allianz MPL Limit,
    Total MPL Premium, Allianz Bound MPL Premium, Allianz Net MPL Premium, Total Cyber Premium,
    Allianz Bound Cyber Premium, Allianz Net Cyber Premium
    ```

    That's 142 columns, as on every October 2026 file. It's the September 2026 layout with
    `Phising Sublimit` spelled **`Phishing Sublimit`**. If your export still says `Phising`, rename
    it.

    > Note: Allianz's "Proposed Fields 2026.10.30" also respells `Tria Accepted`, `Endorsement Uuid`
    > and `Anyone Claim (Unlimited Reinstatements)` (`TRIA`, `UUID`, `Any One Claim`). The October
    > 2026 send kept the old spellings, so these files do too (the user's call, 2026-12-03). The
    > `check` command treats either spelling as the same column.

    > Note (otc script): the otc script doesn't reorder. It writes the columns in the order the
    > saved search hands them over, then the endorsement columns, the STM columns and the eight
    > derived premium columns. If the saved search changes, the otc layout changes with it.

<!-- CANONICAL BLOCK END -->

27. **Add the bookroll columns at the very end, in this order:**

    | File | Columns after the step 26 list | Total |
    |---|---|---|
    | Admitted | `Allianz Bookroll, NYFTZ, Captive Frontend, FAC Reinsurance, State Fee, Kentucky Municipality Jurisdiction Name, Kentucky Insurance Surcharge (USD), Kentucky Municipal Tax (USD), Kentucky Collection Fee (USD)` | 151 |
    | Multi-National | the same as Admitted | 151 |
    | Non-Admitted | `Allianz Bookroll, Captive Frontend, FAC Reinsurance` (no `NYFTZ`, no state fee) | 145 |

    They go after everything else, including the eight derived premium columns at the end of the
    step 26 list. Because of `NYFTZ`, the files don't all have the same column count. The code's
    own notes call this odd, but it's intentional, so reproduce it.

28. **Fill the bookroll columns:**

    - **`Allianz Bookroll`**: `Yes` when the row's `Coalition Policy Number` is on the Allianz Expo
      Bookroll list (Reports), otherwise `No`. This replaced the manuscripted-`Policy Version` rule
      in October 2026.
    - **`Captive Frontend`**: `No` on every row.
    - **`FAC Reinsurance`**: `No` on every row.
    - **`NYFTZ`**: typed in by hand on every `NY` row (e.g. `2-13000`, `2-50002`; ES asked for the
      missing ones in the October review). The build leaves it blank; `bdx-checks` lists the `NY` rows
      still blank, with their policy numbers.
    - **Kentucky columns** (Admitted / Multi-National): from the Kentucky Taxes lookup, as numbers;
      blank where the row has no match.
    - **`State Fee`** (Admitted / Multi-National): on `FL`, `NJ`, `WV` and `KY` rows (`Insured State`),
      the Master's `Surcharges Remitted to Carrier (Passthrough)` when it isn't 0. A `KY` row found in
      Kentucky Taxes uses surcharge + municipal tax + collection fee instead (the passthrough leaves
      out the collection fee). Everything else is blank. Rounded to cents. `bdx-checks` lists the
      fee-state rows left blank: type the fee, or 0 (the October 2026 send had 0 on its FL rows).

    > Note (otc script): the otc script sends all four bookroll columns **blank**, because the
    > `Allianz - Bookroll` report hasn't been built.

29. **Save each file.** Save Admitted and Non-Admitted as CSV, and Multi-National as Excel
    (`.xlsx`). No index / row-number column. Use the file names from the Overview.

# Renames and Deletions

## Renames

There are **no intentional renames** on these files. The columns go out under the names the
source reports use.

One unintentional rename does ship, and you need to reproduce it: the Account Current's own
`Endorsement Label` goes out as **`Endorsement Label_endts`** (step 8). Don't clean it up. The
file has always carried the suffix, and fixing it breaks the tie-out.

## Deletions

- The duplicate second `Internal ID` column (step 1).
- The Runoff rows (step 2).
- The rows dropped in step 10 (zero premium + `endorsement_replacement`).
- `Broker Commission %` values outside the `Large Market` program: blanked, but the column stays
  (step 22).
- Everything the Master File gate filters out (step 23).
- The nine columns in step 25, and in pipeui anything not on the step 26 list.
- `NYFTZ`, on the Non-Admitted file only (step 27).

## Output

```
AllianzAccountCurrentResults - Admitted - MM.YYYY.csv          <- 151 columns
AllianzAccountCurrentResults - Non-Admitted - MM.YYYY.csv      <- 145: no NYFTZ, no state fee
AllianzAccountCurrentResults - Multi-National - MM.YYYY.xlsx   <- 151; pipeui only
```

## Anything else

**Watch which file you opened.** The deliverables' names start with the same
`AllianzAccountCurrentResults` text as the raw NetSuite export. Before you start, confirm you have
the **102-column raw export** open (`AllianzAccountCurrentResults<number>.csv`), not a previous
month's output.

**Tie out against the control file.** Both scripts write a Day 5 control file with the sum of
`Allianz Bound Premium` and the count of `Internal ID` for each Allianz US file. Only differences
over $0.05 matter.

- **otc script**: `Day 5 Control - <today>.csv`, with `Allianz - US (Admitted)` and
  `Allianz - US (Non-Admitted)` columns next to `Allianz - US (Runoff)`.
- **pipeui**: `Day 5 Control - <YYYY-MM>.csv`, labelled with the `Allianz - US` prefix, one entry
  per file, Multi-National included.

In pipeui the Runoff, Admitted, Non-Admitted and Multi-National files together should account for
the whole Allianz US book for the month. Since the 2026-11-20 fix, otc's Runoff, Admitted and
Non-Admitted files do too, with no overlap. otc files built before then double-count the Runoff
rows (see the Overview). otc drops $0 `endorsement_replacement` rows, so its three files add up
to slightly less than the raw export (740 rows short on the November 2026 export).

`Allianz Bound Premium` comes straight from the Account Current export. You don't build it.

**Check the Day.** With every Day 5 file in `Account Current/<month>/Day 5`, run
`uv run finance-tools bdx-checks --month <YYYY-MM> --day 5`. Its Master side counts every Master
line with `Allianz Quota Share` > 0 on the US subsidiary, including the $0 endorsements this build
drops (step 10). So `Run-Off` and `Non-Admitted` usually show fewer file lines than Master lines
with the premium tying exactly; the report then says "ties: the missing lines are $0". October
2026: 601 vs 628 and 6,169 vs 6,205. November 2026: 502 vs 523 and 5,382 vs 5,407.

# Running it in pipeui

The new-paper files come from the same pipeui report as the Runoff file, **`Allianz US AC`**. Its
outputs split one table on the `Book` column.

**One-time setup** (with PipeUI running, in a second terminal):

```text
uv run finance-tools pipeui-register-bdx --route day5
uv run finance-tools allianz-us-bdx setup
```

`setup` needs an `Endorsements`, an STM Limits, an `MPL - Premium Breakdown`, a `Kentucky Taxes`
and an `Allianz Expo Bookroll` file in `~/Downloads` (register the last two with
`pipeui-register-bdx -n "Kentucky Taxes" -n "Allianz Expo Bookroll"`). You can run it again safely: it only changes what's missing or different. It wires
up:

- **`Allianz US Master`** to load the `Master` sheet of `Masterfile-Cyber-*.xlsx`, replacing
  last month's rows each time. Its own step, `allianz_master_columns`, keeps only the columns the
  join needs, prefixed `Master …`: `Internal ID`, `Allianz Quota Share`, the subsidiary,
  `Policy Version`, `Multi-National Policy` and the state fee passthrough. It also keeps `Vantage Quota Share` and
  `MSIG Quota Share`, which other carriers' gates use.
- The joins on `Allianz US AC`:

  | Right-hand report | Account Current key | Right-hand key |
  |---|---|---|
  | Endorsements | `Endorsement UUID (endts only)` | `Endorsement Uuid` |
  | STM Limits Report | `Internal ID` | `Internal ID` |
  | MPL - Premium Breakdown | `Coalition Policy Number` | `MPL Policy Number` |
  | Allianz US Master | `Internal ID` | `Master Internal ID` |
  | Kentucky Taxes | `External ID` | `KY Transaction ID` |
  | Allianz Expo Bookroll | `Coalition Policy Number` | `Expo Policy Number` |

- The **`Allianz US BDX`** function set: `allianz_master_gate`, `allianz_relabel_transactions`,
  `allianz_endorsement_package_keys`, `allianz_apply_limits`, `allianz_mpl_cyber_split`,
  `allianz_us_state_taxes`, `allianz_us_book`, `allianz_us_commission_columns`, `allianz_bookroll_flags`,
  `allianz_us_formats`, `allianz_us_column_names`. Then `select_columns` applies the step 26
  order plus the four bookroll columns and `Book`.
- The outputs: one file per `Book` (each with its own column list), plus the control file.

**Sources to load each month:** the Allianz US Account Current (search 6418), the STM Limits
Report, Endorsements, MPL - Premium Breakdown, Kentucky Taxes (no row numbers), and the month's
Masterfile from Google Drive. When the Expo Renewal Book Analysis sheet changes, run
`uv run finance-tools allianz-us-bdx expo-bookroll` too.

**Monthly run:** **Data → Allianz US AC → Outputs → Build output files**. It writes these to
`output_dir` (`~/Downloads` by default):

| Output | File | Format |
|---|---|---|
| Runoff | `AllianzAccountCurrentResults - Runoff - MM.YYYY.csv` | CSV |
| Admitted | `AllianzAccountCurrentResults - Admitted - MM.YYYY.csv` | CSV |
| Non-Admitted | `AllianzAccountCurrentResults - Non-Admitted - MM.YYYY.csv` | CSV |
| Multi-National | `AllianzAccountCurrentResults - Multi-National - MM.YYYY.xlsx` | Excel |
| Control | `Day 5 Control - YYYY-MM.csv` | CSV |

**Check against what was sent** (optional):

```text
uv run finance-tools allianz-us-bdx check --month 2026-09
```

This compares each built file with the one in `Account Current/<month>/Day 5`, or in its
`Allianz US` subfolder, where July and August 2026 were filed as `.xlsx`. The check reads
either spelling of `Tria Accepted` / `Phishing Sublimit` / `Endorsement Uuid` / `Anyone Claim` as the
same column, and ignores spaces around a header (the October 2026 Non-Admitted file has them on four
premium columns).

**Validations.** These are the Allianz US checks, ported from the old `AllianzUSValidation`:

| Check | Columns |
|---|---|
| `package_key_missing_on_expected_transactions` | `Transaction Description`, `Soft Delete`, `External ID`, `Package Keys` |
| `surplus_3_0_filled` | `Surplus 3.0` |
| `allianz_commission_rate_matches_google_sheet` (30% before 11/1/2024, 31% from then) | `Policy Effective Date`, `Coalition Commission %` |
| `validate_carrier_bound_premium` | `Total Bound Premium`, `Allianz Bound Premium`, `Allianz Quota Share %` |
| `validate_carrier_net_premium` | `Total Bound Premium`, `Allianz Net Premium`, `Coalition Commission %`, `Allianz Quota Share %` |
| `validate_carrier_commission_to_coalition` | `Allianz Bound Premium`, `Coalition Commission %`, `Allianz $ Commission To Coalition` |
| `validate_limit_signature_matches_tbp` | `Total Bound Premium`, `Aggregate Total Limit` |
| `transaction_id_is_nan` | `External ID` |

The premium checks allow a $0.02 variance.

> Note: `allianz-us-bdx setup` doesn't attach these checks. You attach them in the app and bind
> each one's columns there. The checks that need more than one column won't run until pipeui can
> bind more than one column per validation. The commission-rate check expects 30%/31%, while
> pipeui writes `MGA Commission %` = 33.0% on new paper outside Large Market. That's a different
> column from the `Coalition Commission %` the check reads.

## otc script vs pipeui

| # | What | otc script (`AllianzNewPaper`) | pipeui (`Allianz US BDX` set) |
|---|---|---|---|
| 1 | Which rows | rows effective on or after 7/13/2026 (fixed 2026-11-20; earlier otc files also carried every Runoff row) | only rows effective on or after 7/13/2026 |
| 2 | Multi-National | no such file; those rows go to Admitted / Non-Admitted | own `.xlsx` file, from the Master tab flag |
| 3 | `Total MPL Premium` | MPL premium × quota share | 100% MPL premium |
| 4 | `Allianz Bound MPL Premium` | quota share applied **twice** | applied once |
| 5 | `Broker Commission %` / `MGA Commission %` | as NetSuite sent them | non-Large-Market programs: MGA `33.0%`, broker blank |
| 6 | `Allianz Bookroll` | blank | `Yes`/`No` from the Allianz Expo Bookroll list |
| 7 | `Captive Frontend` / `FAC Reinsurance` | blank | `No` |
| 8 | `NYFTZ` | blank | blank (typed in by hand) |
| 9 | Column order | saved search order | fixed list (step 26) + bookroll columns |
| 10 | Yes/No and date cells | as exported | `Yes`/`No`, `TCPA` `TRUE`/`FALSE`, dates `m/d/yy` |
| 11 | Master subsidiary fallback | row by row; `0` counts as blank | first agency subsidiary per `Internal ID`; only empty counts as blank |
| 12 | File-name month | today minus 15 days | the month picked at build |
| 13 | Control file | `Day 5 Control - <today>.csv` | `Day 5 Control - <YYYY-MM>.csv` |

The otc script has no uncommitted changes to `AllianzUSBDX` or `AllianzNewPaper`. The uncommitted
change that does affect these files is the `Policy Subsidiary` gate in the otc Master File code
(row 11).
