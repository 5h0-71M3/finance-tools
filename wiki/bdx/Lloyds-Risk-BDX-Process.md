# Lloyds Risk BDX Process

# Overview

This page covers Lloyd's Risk BDX, a **Day 5** monthly deliverable. It's **four** Excel files,
two per region:

| Region | File | Sheet |
|---|---|---|
| UK | `B174010161SS24 Risk BDX <YYYY-MM-DDTHHMM>.xlsx` | `UK 24` |
| UK | `B174010161SS25 Risk BDX <YYYY-MM-DDTHHMM>.xlsx` | `UK 25` |
| Canada | `B174010160SS24 Risk BDX <YYYY-MM-DDTHHMM>.xlsx` | `Canada 24` |
| Canada | `B174010160SS25 Risk BDX <YYYY-MM-DDTHHMM>.xlsx` | `Canada 25` |

The timestamp is when you build, for example `B174010160SS24 Risk BDX 2026-09-04T1148.xlsx`. All
four files from one build share the same timestamp. They're written to
`Account Current/<YYYY-MM>/Day 5/Risk` for the month being reported.

The main rule is **carry-forward**. Each policy stays on the UMR (Lloyd's Unique Market Reference)
it was reported under last month, so the files stay consistent with what Lloyd's already has:

```
Proposed UMR = the UMR in last month's ...SS24 file
               else the UMR in last month's ...SS25 file
               else the UMR on this month's Looker download
```

The proposed UMR overwrites the UMR column. Rows whose proposed UMR is the region's SS24 code go
to the 24 file. **Everything else** goes to the 25 file, including UK rows carried forward on the
older `B174010161SS24S` code.

This replaces the Excel template `Lloyds Risk BDX - Template (Day 5).xlsx`. It's built on a small
**local page** (the Lloyds Risk page), not in pipeui and not in the otc script. The by-hand steps
below are what the template did and what the page does.

# Reports

## Looker Reports

- **UK Looker download** ("UK All"). Looker names the download after the look's first UMR, so it
  starts with `B174010161`, for example `B174010161SS24 Risk BDX 2026-11-05T1616.csv`. It can be
  CSV or Excel.
- **Canada Looker download** ("Canada All"). It starts with `B174010160`, for example
  `B174010160SS24 Risk BDX 2026-11-05T1615.csv`.

> Note: the code doesn't record the Looker look IDs or URLs for these two downloads.

Both downloads lead with an unnamed row-number column (1, 2, 3 …). Delete it if it's there (the
template never pasted it).

## Last month's sent files

- The **four files sent last month**, one per UMR: `B174010161SS24 …`, `B174010161SS25 …`,
  `B174010160SS24 …` and `B174010160SS25 …`. They're under last month's
  `Account Current/<YYYY-MM>/Day 5`, in a subfolder that changes name each month (`Supplemental`,
  `Risk`, `Lloyds Risk BDX - 2026-09` …). If there's more than one, use the newest.

  Match the file name on the exact UMR followed by a space. `B174010161SS24 ` must not pick up a
  `B174010161SS24S …` file.

These are lookups. For the lookup (Vlookup, Xlookup, Index-Match, etc.), go from the new download's
**first column** (`Coalition Policy Number`) against the old file's **first column** (also the
policy number, the first copy in the Canada files), and return the old file's UMR column (the one
column whose header contains `UMR`). If a policy is in an old file more than once, the first match
wins, same as the template's INDEX/MATCH.

# Formatting

Do this once for the UK and once for Canada.

1. **Delete the row-number column** at the front of the Looker download, if it's there and counts
   1, 2, 3 … all the way down.

2. **Rename the Looker headers to the deliverable's names, and put them in the deliverable's
   order.** Match columns **by name, never by position**: the September 2026 UK look came back in a
   different column order from August's. When you match, ignore case and a trailing ` (Local)`.
   The November 2026 looks add ` (Local)` to the money columns and upper-case `PCI` / `BIPD`, but
   they're the same fields. These pairs are the same field:

   | Deliverable / look spelling | Other spelling |
   |---|---|
   | `Coalition Policy Number` | `Quote Coalition Policy Number` |
   | `Effective Date` | `Quote Effective Date Date` |
   | `Coverage End Date` | `Policy Coverage End Date Date` |
   | `Is Renewal (Yes / No)` | `Is Renewal (Quote) (Yes / No)` |
   | `Total Bound Premium` | `Bound Premium Incl Endorsements` |
   | `Retention` | `Default Retention` |
   | `Bound Agg Limit` | `Binder Agg Limit` |
   | `Ratable Revenue` | `Company Ratable Revenue` |
   | `Company Name` | `Quote Company Name (Quote)` |
   | `Industry Name` | `Industry Display Name` |
   | `N Employees` | `Number of Employees` |
   | `Insurance Market` | `Insurance Market (Quote)` |
   | `Insurance Program` | `Quote Insurance Program` |
   | `Company Full Address` | `Quote Company Address Complete` |
   | `Quote Company ZIP` | `Quote Company Zip` |
   | `Lifecycle State` | `Quote Status` |
   | `Quote Currency Code` | `Quote Original Currency` |
   | `Lloyd's UMR Code` | `Lloyds Umr Code` |
   | `Lloyd's Risk Share` | `Lloyds Risk Share` |

   Every deliverable column must match **exactly one** Looker column, and every Looker column must
   be used. If a column is missing, matches twice (for example, both `Binder Agg Limit` and
   `Binder Agg Limit (Local)`), or is left over, stop and check you have the right download. The
   page refuses to build and lists the missing and unrecognised columns.

   **UK column order (38 columns):**

   ```
   Coalition Policy Number, Effective Date, Coverage End Date, Was Policy Cancelled (Yes / No),
   Is Renewal (Quote) (Yes / No), Total Bound Premium, Retention, Binder Agg Limit, Ratable Revenue,
   Company Name, GICS Code, Industry Name, N Employees, Insurance Market (Quote), Insurance Program,
   Network Sublimit, Regulatory Defense Sublimit, Media Liability Sublimit, Pci Sublimit,
   Crisis Management Sublimit, Extortion Sublimit, Business Interruption Sublimit,
   Asset Restoration Sublimit, Funds Transfer Sublimit, Reputation Sublimit, Bipd Third Party Sublimit,
   Bipd First Party Sublimit, Pollution Sublimit, Computer Replacement Sublimit, Service Fraud Sublimit,
   Quote Company State, Company Full Address, Quote Company City, Quote Company ZIP, Lifecycle State,
   Quote Currency Code, Lloyd's UMR Code, Lloyd's Risk Share
   ```

   **Canada column order (39 columns; `Coalition Policy Number` appears twice, see step 8):**

   ```
   Coalition Policy Number, Coalition Policy Number, Effective Date, Coverage End Date,
   Was Policy Cancelled (Yes / No), Is Renewal (Yes / No), Total Bound Premium, Retention,
   Bound Agg Limit, Ratable Revenue, Company Name, GICS Code, Industry Name, N Employees,
   Insurance Market, Insurance Program, Network Sublimit, Regulatory Defense Sublimit,
   Media Liability Sublimit, Pci Sublimit, Crisis Management Sublimit, Extortion Sublimit,
   Business Interruption Sublimit, Asset Restoration Sublimit, Funds Transfer Sublimit,
   Reputation Sublimit, Bipd Third Party Sublimit, Bipd First Party Sublimit, Pollution Sublimit,
   Computer Replacement Sublimit, Service Fraud Sublimit, Quote Company Address Complete,
   Quote Company City, Quote Company Zip, Quote Status, Quote Original Currency, Lloyds Umr Code,
   Lloyds Risk Share, Quote Company State
   ```

3. **Make the premium and limit columns real numbers.** A CSV download holds them as `"1,000"`
   text, which Excel flags as a number stored as text. Strip the commas and convert these columns:

   ```
   Total Bound Premium, Retention, Binder Agg Limit, Bound Agg Limit, Network Sublimit,
   Regulatory Defense Sublimit, Media Liability Sublimit, Pci Sublimit, Crisis Management Sublimit,
   Extortion Sublimit, Business Interruption Sublimit, Asset Restoration Sublimit,
   Funds Transfer Sublimit, Reputation Sublimit, Bipd Third Party Sublimit,
   Bipd First Party Sublimit, Pollution Sublimit, Computer Replacement Sublimit,
   Service Fraud Sublimit
   ```

   Whole values go out as whole numbers (`1557`, not `1557.0`), and others keep their decimals.
   Leave blanks blank for now (step 7 turns them into 0). If a non-blank cell won't convert to a
   number, **stop**. Don't let it become a blank and then a 0. The page refuses to build and names
   the column, the bad value and the policy number.

4. **Make the two date columns real dates.** `Effective Date` and `Coverage End Date`: an Excel
   download already holds dates, and a CSV download holds text like `2026-10-31`. Convert the text.
   As in step 3, a non-blank value that won't convert means stop.

5. **Check you have the right region.** More than half the UMRs in the download should start with
   `B174010161` (UK) or `B174010160` (Canada). The UK and Canada downloads have the same column
   count, so a swapped file only shows up in its UMRs. Check last month's two files the same way.

6. **Set the proposed UMR.** For each row, look up the policy number in last month's SS24 file.
   If it isn't there, look in last month's SS25 file. If it isn't there either, keep the UMR from
   the Looker download. **Overwrite** the UMR column (`Lloyd's UMR Code` for UK, `Lloyds Umr Code`
   for Canada) with the result.

7. **Fill every blank cell with `0`**, in every column. That's what the template's
   `='UK All (new)'!Z2` style formulas produced in the files that were sent.

8. **Canada only: duplicate the policy number.** Insert a copy of `Coalition Policy Number` as the
   very first column, so the Canada files lead with two `Coalition Policy Number` columns. UK
   doesn't do this.

9. **`GICS Code` as text.** Write GICS codes as text with no decimals, for example `45102010`, not
   `45102010.0`. A CSV download would otherwise read them as numbers.

10. **Split into the two files.** Rows whose proposed UMR is the region's SS24 code
    (`B174010161SS24` for UK, `B174010160SS24` for Canada) → the 24 file. Every other row → the 25
    file. That includes the SS25 code, `B174010161SS24S`, any other UMR and a blank UMR. Keep the
    rows in the download's order.

11. **Save each file as `.xlsx`**, with one sheet named as in the Overview table (`UK 24`, `UK 25`,
    `Canada 24`, `Canada 25`). The only formatting on the sent files is the date format:
    `Effective Date` and `Coverage End Date` use `mm-dd-yy` (Excel's built-in Short Date). Use the
    file names from the Overview.

# Renames and Deletions

## Renames

The Looker header spellings in step 2 are renamed to the deliverable's. Everything else keeps the
Looker name.

## Deletions

- The Looker row-number column (step 1).
- No rows are deleted. A policy that was in last month's files but isn't in this month's download
  just isn't in the new files. The page counts these as "Policies sent last month, not in new
  download".

## Output

Four `.xlsx` files, one sheet each, in `Account Current/<YYYY-MM>/Day 5/Risk`:

```
B174010161SS24 Risk BDX <stamp>.xlsx   (sheet "UK 24")
B174010161SS25 Risk BDX <stamp>.xlsx   (sheet "UK 25")
B174010160SS24 Risk BDX <stamp>.xlsx   (sheet "Canada 24")
B174010160SS25 Risk BDX <stamp>.xlsx   (sheet "Canada 25")
```

## Anything else

**Sanity check, per region.** After a build, the page shows these counts. Check the same ones if
you build by hand:

| Count | Meaning |
|---|---|
| Rows per file | rows in the 24 file and the 25 file |
| From last month's SS24 | policies whose UMR came from the old SS24 file |
| From last month's SS25 | policies not in the old SS24 file whose UMR came from the old SS25 file |
| New to the BDX (Looker UMR used) | policies in neither old file |
| Looker UMR overridden to stay consistent | rows where the proposed UMR differs from Looker's |
| Policies sent last month, not in new download | old policy numbers missing from this month's download |
| Unexpected UMRs | proposed UMRs other than the region's SS24/SS25 codes (they're in the 25 file) |

# Running it on the Lloyds Risk page

The Lloyds Risk BDX isn't in pipeui. `finance-tools` serves it on a local page:

```text
cd ~/Developer/finance-tools
uv run finance-tools lloyds-risk-bdx
```

| Option | Default | What it does |
|---|---|---|
| `--period`, `-p` | last month | The month being reported, like `2026.09`. Last month's files are read from the month before it. |
| `--old-dir` | `Account Current/<previous month>/Day 5` | Folder searched (with subfolders) for last month's sent files |
| `--out-dir` | `Account Current/<month>/Day 5/Risk` | Where the four files are written |
| `--port` | `8765` | Local port |

The terminal prints both folders and opens `http://127.0.0.1:8765` in your browser. Press `Ctrl+C`
to stop it. Without `--period`, the month is the end of last month, and "last month's files" come
from the month before that.

On the page:

1. **This month's Looker downloads.** Drop or choose the UK and Canada downloads (`.xlsx`, `.xls`
   or `.csv`). A file whose name doesn't start with the region's prefix (`B174010161` for UK,
   `B174010160` for Canada) is rejected straight away. Putting a UK file in the Canada slot is
   rejected too.
2. **Last month's sent files.** The four slots are pre-filled with the newest matching file from
   the `--old-dir` folder. The page shows which subfolder each one came from. **Replace** one if
   you need to. A replacement's name must start with that slot's UMR and a space.
3. **Build deliverables.** Both regions are built before anything is written, so a bad upload
   never leaves half a delivery behind. If a check from steps 2-5 fails, the page shows the error
   and writes nothing. When the build works, it lists the four written files with their row counts
   and the sanity-check counts above, with **Open folder** to show the output folder.

There are no pipeui sources, outputs or validations for this deliverable. The checks are the ones
built into the page: file name per slot, region by UMR prefix, exact header match, and values
that won't parse stop the build.

> Note: the otc script has no Lloyds Risk BDX equivalent. The otc Lloyds classes build the Lloyds
> UK / Canada account current and the Executive Risk files, which are separate deliverables.
