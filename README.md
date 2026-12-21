# Available Tools
These are a set of tools we can use in the OTC team to ensure
that carrier reporting sections, and Netsuite are aligned
with other data sources.

# PipeUI
The BDX / account current pipelines run in PipeUI, a local browser app.
See [PIPEUI.md](PIPEUI.md) for setup and how to run it (`finance-tools pipeui`). Analysts don't
need the repo: build them a double-click zip with `finance-tools pipeui-release`.

# The CLI
Accessing the CLI is pretty easy. Go to the terminal and run the script.
```text
finance-tools [command] [args]
```

## Available functions

| Command                            | Category           | Function                                          |
|------------------------------------|--------------------|---------------------------------------------------|
| `pipeui`                           | `PipeUI`           | Starts the PipeUI app at http://127.0.0.1:8000    |
| `pipeui-register-bdx`              | `PipeUI`           | Registers the BDX input exports as PipeUI reports |
| `pipeui-release`                   | `PipeUI`           | Builds the analyst zip (vendored pipeui + setup)  |
| `allianz-us-bdx setup\|check\|expo-bookroll` | `PipeUI` | Allianz US Day 5 AC pipeline setup / parity check; Expo Bookroll list |
| `vantage-bdx setup\|check`         | `PipeUI`           | Vantage Day 3 AC pipeline setup / parity check    |
| `msig-aus-bdx setup\|check`        | `PipeUI`           | MSIG AUS Day 10 AC pipeline setup / parity check  |
| `allianz-intl-bdx setup\|check\|transactions\|customer-type\|zurich-crime` | `PipeUI` | Allianz AUS / DE / DK / FR / SE / UK / UK Branch AC (New Allianz split; UK also Primary / Excess), HDI Australia (AUS / Canada format) and the Day 10 carriers ported from otc (Hartford UK, HDI Canada, Chaucer, MSIG US, Fortegra, Zurich AC / Premium / Crime) setup / parity checks; UK Customer Type list; Zurich Crime keyed cut |
| `validate-bdx`                     | `BDX Support`      | Runs the validation log for BDX files             |
| `bdx-checks --month --day`         | `BDX Support`      | HTML report per Day folder: deliverables (N/A to move), tie-out to the Masterfile, tax + file checks |
| `generate-hartford-itd`            | `BDX Support`      | Runs the ITD file required for Hartford           |
| `generate-aspen-soft-delete-sheet` | `BDX Support`      | Runs the Soft Delete sheet required for Vantage   |
| `daily-checks`                     | `Netsuite Uploads` | Runs the Daily Checks for Netsuite                |
| `generate-reported`                | `Netsuite Uploads` | Runs the reported upload file for EOM BDX         |
| `generate-arch-upload`             | `Netsuite Uploads` | Uploads the Arch files for Claims reporting       |
| `sre-policy-docs`                  | `Ad-Hoc`           | Runs the SRE Policy Doc Naming                    |
| `get-itd`                          | `Ad-Hoc`           | Runs the find and combine for the Desktop folders |
| `add_sre_doc_file`                 | `Ad-Hoc`           | Creates the template for SwissRe policy docs      |



## BDX checks (`bdx-checks`)

```text
uv run finance-tools bdx-checks --month 2026-11 --day 5      # month defaults to the last one sent
uv run finance-tools bdx-checks --month 2026-11 --day 5 --serve   # live page: rechecks when you save a file
```

This reads every `.xlsx` / `.csv` in `Account Current/<month>/Day N`, sub-folders included. Files in
`NA/`, `N/A/` (Finder stores it as `N:A`) or `No transactions/` count as already moved. It skips `Support`, `Base`, `Risk`, `Allianz Master Files`
and `ES Files`, and control files (`… Control - YYYY-MM…`). It writes
`~/Downloads/BDX Checks - <month> - Day <N>.html` and opens it. The browser's Print → PDF gives a PDF copy.

The Master side is **computed** from the month's `Masterfile-Cyber-*.xlsx` Master sheet (`--master` picks
another). It isn't read from the Tie-Out tab, which is what you fill in from this report. The rules are
otc-dq's tie-out rules (`src/finance_tools/bdx_checks/splits.py`):
- a line counts when `<Carrier> Quota Share` > 0 on the carrier's `Policy Subsidiary` (the agency's when blank);
- bound premium = `Total Bound Premium` × quota share;
- the splits are Primary/Excess, Lloyds UMR, Chaucer dates and MSIG NY. The Allianz books use pipeui's
  `allianz_intl_book` / `allianz_us_book`.

**The page.** It is built for an overview first, with drill-down where you choose:
- **Header** (stays at the top): the month and Day, the Masterfile, when it ran, and one overall pill.
  - Buttons: *Needs attention only*, *Expand / Collapse all*.
- **Tiles and to-do list**: what's left to fix (red), to fill in by hand (amber), and to move to `NA/`, one line
  each. Each line links to its report.
- **One card per report** (Allianz US, Allianz UK, Allianz Australia, Allianz Germany, Lloyds UK, Ascot, …), in
  Tie-Out order.
  - Each card has its own colour band, so you can see where one report ends.
  - Status colours are separate: red = fix, amber = fill in by hand, green = ready, grey = N/A.
  - The card's header line gives files, AC vs Master lines and premium, and the variance. A card opens when
    something needs doing and stays closed when it's ready.
  - Inside: its to-do, Tie-Out rows, files, and checks. Only issues are shown; passed checks fold into
    "N passed". Each issue lists its lines with Internal ID, policy # and endorsement #.
- **Tie-Out tab entry**: the copy-ready table, in the tab's order, with each row in its report's colour.

The checks **never change a file**. When a value is off, the page shows the line so you can fix it by hand.

**Live recheck (`--serve`).** Writes the same HTML, then serves it on `127.0.0.1`:
- The page polls every 4 s. When a file in the Day folder or the Masterfile is saved, the checks rerun and the
  page reloads where you were.
- Only the changed files are re-read, so this takes seconds.
- *Recheck* reruns on demand, and *Auto-recheck* turns the polling off.
- A file that is half-saved in Excel shows as unreadable until the next save.
- Ctrl-C stops it. `--port` picks the port (default: any free one).

The checks run in three steps:
1. **Deliverables.** One line per split of the Day, with its file lines and Master lines and what to do:
   - `Send`;
   - **`N/A: no transactions, move to NA/ and log N/A`** (listed first);
   - `N/A: already in NA/`;
   - `Missing file`;
   - `File has lines, the Master has none`.

   Files that aren't a computed split (Zurich, Swiss Re, Lloyds Syndicates/RenRe) are listed with their line counts.
2. **Tie-out to the Masterfile.** One table in the Tie-Out tab's order, with its columns: `AC - Bound
   Premium`, `AC - Count`, `Master - Bound Premium`, `Master - Count`, and `Variance` (Master − AC).
   - AC premium is the carrier's share: `<Carrier> Bound Premium`, `Bound Premium`, `Gross Premium - Ascot`,
     `Annual Gross Written Premium` (AUS format), or `$ GWP written through Lloyd's quota share` (Lloyds ER).
   - Rows without an Internal ID (a totals line) are left out.
   - Splits with no Tie-Out row (e.g. Germany IIP 1bn+) come last.
   - Lloyds Syndicate/RenRe/2023 and Swiss Re aren't computed yet.
3. **File checks.** Each total column must equal its parts on every row, within `--tolerance` (default 0.03,
   which absorbs the 2–3 cent stamp duty rounding):
   - `Allianz Total Taxes & Levies` = the `XX Tax Amount` columns;
   - `Stamp Duty Total` = the `Australia * SD` columns;
   - `Surcharge Total` = Zurich's surcharges and fees (FL482 / FL582 included);
   - `Gross Premium Amount` = `Base Premium Amount` + `Premium GST` + `Stamp Duty Total`.

   It also checks the international Allianz files against the **Masterfile**, by Internal ID:
   - **EU layouts** (Germany, Denmark, France, Sweden, UK Branch): the `XX Tax Amount` columns, minus `SL Tax Amount`,
     sum to the Master's `Surcharges Remitted to Carrier (Passthrough)`. The build does not adjust them, so
     off rows show as **fail** with file vs Master and the difference.
   - **Australia**: `Stamp Duty Total` = the Master's `Stamp Duty Total` × Allianz Quota Share. The Master's
     passthrough also carries Australia's other taxes.
   - **UK and Australia UK Format**: no tax columns, so the report shows an n/a line with the Master total.

   Lines to fill in by hand are listed as **review** (yellow), with policy # and endorsement #:
   - package keys missing on non-zero Endorsement / Cancellation lines (not soft deletes or `-BE` binder edits);
   - `NYFTZ` missing on New York rows;
   - `State Fee` blank on FL / NJ / WV / KY rows (October sent 0; type 0 or the fee);
   - international Allianz policies effective from 9/1/2026 but bound before it, for the carrier payable section.

A new split goes in `SPLITS` in `splits.py`: the file-name regex, the Tie-Out label, the Day, the quota share,
the subsidiary and any filter.

To add a check, write `fn(df, name, tolerance) -> list[CheckResult]` in
`src/finance_tools/bdx_checks/checks.py` and add it to `CHECKS`.
