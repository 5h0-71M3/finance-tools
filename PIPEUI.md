# Running PipeUI
PipeUI is a local data-pipeline app that runs in your browser. It loads the NetSuite and Looker
exports into a local DuckDB database (`pipeui.db`), joins and cleans them, and builds the
carrier BDX / account current files. `finance-tools` starts it and supplies the carrier logic
from `src/finance_tools/pipeui_functions/`.

Everything runs on your own machine. Nothing is uploaded anywhere.

## Quick start for analysts (the PipeUI zip)
You don't need to install anything first: no Python, no uv, no git, no admin rights.

1. Get the latest **`PipeUI-<date>.zip`** from the Finance shared drive. You can copy it in
   Finder through Google Drive for Desktop, or download it.
2. Double-click the zip to unzip it, and move the **`PipeUI`** folder wherever you like (for example
   your home folder).
3. Double-click **`PipeUI.command`** in that folder. The first run installs uv and Python
   into your user folder, installs the dependencies (2–5 minutes), sets up every carrier's sources and
   reports, and opens PipeUI in your browser. Later runs take a few seconds.
4. Keep the Terminal window open while you use PipeUI. To stop it, close the window and click
   **Terminate**.

**If macOS blocks it** ("Apple could not verify 'PipeUI.command' is free of malware…"), click
**Done**. Then open **System Settings → Privacy & Security**, scroll down to *"PipeUI.command" was
blocked*, click **Open Anyway** and confirm. You only do this once. Or skip that step entirely:
open Terminal, type `zsh ` (with a space), drag `PipeUI.command` into the window and press Return.

**Your data** (the database, the setup-import record and `launch.log`) lives in **`~/PipeUI`**,
not in the app folder. **To update**, unzip the newer release and replace the old `PipeUI` folder.
Your loaded data stays. New carriers from the release are added. Reports you already have are
left as they are, so your own edits are never overwritten.

**If it fails**, the Terminal window stays open with the error. Send Sho the error, or the file
`~/PipeUI/launch.log`. You'll need Google Drive for Desktop (Operations Share) for the
Masterfile, and a network connection on the first run.

> **For IT / InfoSec.** PipeUI is a local web app bound to `127.0.0.1`; no data leaves the Mac.
> It runs from the user's own folders without admin rights. uv (Astral, the company's
> recommended Python tool) installs to `~/.local/bin`, and Python plus packages go into uv's cache.
> Package versions and hashes are pinned in `uv.lock` and installed with `--frozen`. Your
> `/etc/uv/uv.toml` policy applies (the launcher requires uv ≥ 0.9.17, which can read it).

The rest of this guide is the **developer setup** (two git repos side by side). It is also the
reference for the monthly run, the setup commands and troubleshooting.

## 1. Before you start
You need:
- a Mac with [`uv`](https://docs.astral.sh/uv/) installed (`brew install uv`). uv installs
  Python 3.12 for you.
- Google Drive for Desktop, with access to the **Operations Share → Carrier Partners →
  Account Current** shared drive. You only need this for the `check` commands and the Masterfile.
- the NetSuite / Looker exports for the month, saved to `~/Downloads`.

## 2. Clone both repos side by side
`finance-tools` installs PipeUI from a folder next to it (`pyproject.toml`:
`pipeui = { path = "../pipeui", editable = true }`), so the two repos **must** sit in the same
parent folder:

```text
~/Developer/
├── finance-tools/
└── pipeui/
```

```text
cd ~/Developer
git clone <finance-tools repo url> finance-tools
git clone https://github.com/mendozasho/pipeui pipeui
```

> **Important:** the BDX features these flows use (reports, auto-ingest watch folders,
> `select_columns`, output files) are on the PipeUI branch `feat/auto-ingest-watch-folders`.
> That branch is **not on the public `main` yet**. Ask Sho for it before you go on. With only
> `main`, the app starts, but the BDX setup commands below will fail.

## 3. Install
```text
cd ~/Developer/finance-tools
uv sync
```

## 4. First-time configuration
Git ignores `pipeui.config.json` and `pipeui.db` because they belong to one machine. Each analyst
creates their own. In the `finance-tools` root:

```text
uv run pipeui init
```

That writes a default `pipeui.config.json` and an empty `pipeui.db`. Open the config and set
it up like this, using your own username in the paths:

```json
{
  "db_path": "pipeui.db",
  "functions_paths": [
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/shared",
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/vantage",
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/allianz_us",
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/allianz_aus",
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/msig_aus",
    "/Users/<you>/Developer/finance-tools/src/finance_tools/pipeui_functions/allianz_intl"
  ],
  "watch_paths": ["/Users/<you>/Downloads"],
  "watch_interval_s": 300,
  "watch_enabled": true,
  "watch_max_age_days": 14,
  "output_dir": "~/Downloads"
}
```

| Setting              | What it does                                                                   |
|----------------------|--------------------------------------------------------------------------------|
| `functions_paths`    | Folders PipeUI scans for carrier transforms and validations                    |
| `watch_paths`        | Folders PipeUI checks for new exports and loads automatically                  |
| `watch_max_age_days` | Ignores exports older than this. Keeps it from loading old files in Downloads  |
| `output_dir`         | Where built BDX / AC files are written                                         |
| `host` / `port`      | Optional. Defaults to `127.0.0.1` / `8000`                                     |

You can also change most of these later in the app under **Settings**.

### Set your folder paths
finance-tools reads your Downloads, Desktop and Google Drive folders from
`finance_tools.config.json` in the repo root. Git ignores it, so each analyst has their own.
Make it from the example:

```text
cp finance_tools.config.example.json finance_tools.config.json
```

Put your Google Drive email into `data_analysis` and `account_current`. `~` works in every path.
Every `finance-tools` command needs this file, including `finance-tools pipeui`, and without it
the CLI stops with `Could not locate finance_tools.config.json`. The Google Drive folders must
also exist: run Google Drive for Desktop and keep the shared drives available.

## 5. Start PipeUI
The easy way: double-click **`PipeUI.command`** in the `finance-tools` folder in Finder. It
opens a Terminal window, starts the server and opens PipeUI in your browser when it's ready.
If PipeUI is already running, it only opens the browser. Keep the Terminal window open while
you use the app. To stop the server, close the window and click **Terminate** when Terminal asks
whether to terminate running processes (Cancel leaves PipeUI running). Drag the file to your Dock (right side, next
to Downloads) to start PipeUI with one click.

> The first time, macOS may block the file ("Apple could not verify…"). This happens when the
> folder came from a download. Open **System Settings → Privacy & Security** and click
> **Open Anyway** (see the [quick start](#quick-start-for-analysts-the-pipeui-zip)). After that,
> double-clicking works.

Or from a terminal:
```text
cd ~/Developer/finance-tools
uv run finance-tools pipeui
```

Open **http://127.0.0.1:8000** in your browser. Keep the terminal open while you use the
app. Press `Ctrl-C` in it to stop the server.

## 6. One-time setup of the BDX reports
**The quicker way:** ask an analyst who already runs these reports for a setup file, and import
it (see [step 10](#10-share-a-setup-with-another-analyst)). The setup file also carries the hand
edits the commands below don't make, such as column rules and steps added in the Report Builder.

Or set them up with the commands. Do this once, with PipeUI running, in a **second** terminal.
Each command can safely be run again: anything that's already set up is skipped.

1. Download the month's exports into `~/Downloads`. You need at least Endorsements, the STM
   Limits Report, the MPL Premium Breakdown and, for Allianz US, the Looker `Kentucky Taxes` (DHD-910,
   downloaded **without row numbers**). Then make the two lists finance-tools builds from other files:
   ```text
   uv run finance-tools allianz-us-bdx expo-bookroll       # Expo Renewal Book Analysis sheet → Allianz Expo Bookroll <date>.csv
   uv run finance-tools allianz-intl-bdx customer-type     # Looker "Allianz UK - Customer Type" → Allianz UK Customer Type <date>.csv
   uv run finance-tools allianz-intl-bdx zurich-crime      # Looker "Exec Risks Zurich Crime Premium Report" → Zurich Crime Premium <date>.csv
   ``` Load the Masterfile from Google Drive, not a
   copy in Downloads, because those can be out of date.
2. Register the input reports. Do a dry run first:
   ```text
   uv run finance-tools pipeui-register-bdx --dry-run
   uv run finance-tools pipeui-register-bdx
   ```
   Add `--route day5` (or `master`, `day1`, `day10`, ...) to register only one route's inputs.
   `uv run finance-tools pipeui-register-bdx --help` lists every route.
3. Set up each carrier's pipeline:
   ```text
   uv run finance-tools allianz-us-bdx setup
   uv run finance-tools vantage-bdx setup
   uv run finance-tools msig-aus-bdx setup
   uv run finance-tools allianz-intl-bdx setup
   ```
   `allianz-intl-bdx` needs its inputs registered first. To register just those:
   ```text
   uv run finance-tools pipeui-register-bdx -n "Allianz AUS AC" -n "Allianz Germany AC" \
     -n "Allianz Denmark AC" -n "Allianz France AC" -n "Allianz Sweden AC" \
     -n "Allianz UK Branch of GmbH AC" -n "Policy Query" -n "HDI AUS AC" \
     -n "Allianz UK AC" -n "Allianz UK Customer Type"
   uv run finance-tools pipeui-register-bdx -n "Kentucky Taxes" -n "Allianz Expo Bookroll"   # Allianz US
   uv run finance-tools pipeui-register-bdx -n "Hartford UK AC" -n "HDI Canada AC" -n "Chaucer AC" \
     -n "MSIG US AC" -n "Fortegra AC" -n "Zurich AC" -n "Exec Risks Zurich Premium Report" \
     -n "Zurich Crime Premium" -n "MPL Master"                                                 # Day 10 (otc carriers)
   ```
   The Day 10 carriers ported from otc (Hartford UK, HDI Canada, Chaucer, MSIG US, Fortegra, Zurich)
   are `allianz-intl-bdx` countries too: `--country hartford`, `hdi-can`, `chaucer`, `msig-us`,
   `fortegra`, `zurich`, `zurich-premium`, `zurich-crime`. Zurich gates on the **MPL** Masterfile
   (`MPL Master`, its `Master` sheet), so load that each month as well. The first load of the Zurich
   Premium Looker export asks you to confirm one new column (Looker's unnamed row numbers).
   The split reads `Insurance Program` and `Multi-National Policy` from the Masterfile. Where the
   Masterfile doesn't have them, `Insurance Program` comes from the Account Current itself, then
   from the PolicyList, and `Multi-National Policy` from the PolicyList.

From then on, the watch folder loads new exports into PipeUI on its own. You don't need to
click Ingest.

## 7. The monthly run
In the browser, go to **Data → (report) → Outputs → Build output files**:

| Carrier             | Day    | Report in PipeUI                     |
|---------------------|--------|--------------------------------------|
| Vantage             | Day 3  | `STMVantageAccountCurrentResults256` |
| Allianz US          | Day 5  | `Allianz US AC`                      |
| MSIG Australia      | Day 10 | `MSIG AUS AC`                        |
| Allianz Australia (AUS format) | Day 5 | `Allianz AUS AC`             |
| Allianz Australia (UK format)  | Day 5 | `Allianz AUS AC (UK format)` |
| Allianz Germany     | Day 5  | `Allianz Germany AC`                 |
| Allianz Denmark     | Day 5  | `Allianz Denmark AC`                 |
| Allianz UK          | Day 5  | `Allianz UK AC`                      |
| Allianz France      | Day 10 | `Allianz France AC`                  |
| Allianz Sweden      | Day 10 | `Allianz Sweden AC`                  |
| Allianz UK Branch of GmbH | Day 10 | `Allianz UK Branch of GmbH AC` |
| HDI Australia (AUS format) | Day 10 | `HDI AUS AC`                |
| HDI Australia (Canada format) | Day 10 | `HDI AUS AC (Canada format)` (once its NetSuite search exists) |

Each Allianz international report writes the "New Allianz" split, one file per book. The first
rule that fits a policy decides its file:
1. **IIP1bn+:** Multi-National policies (`Multi-National Policy` = Yes), whatever their date.
2. **Runoff:** policies effective before 9/1/2026.
3. **1bn+:** later policies whose `Insurance Program` is Large Market. Australia names this file **LM**.
4. **Sub1bn:** everything else. Australia uses the same names (it used Non-LM / LM until Nov 2026).

Allianz UK writes each book twice, **Primary** and **Excess** (`Excess Layer` > 0): eight files,
`Allianz_UK_AccountCurrentResults - <M>.<YYYY> - Primary - Runoff.xlsx` … `- Excess - IIP1bn+.xlsx`.
Its 1bn+ / IIP1bn+ files are usually empty: move them to `NA/` (the Day checks list them).

`Arch Segment` isn't used. Allianz US is split separately: Runoff before 7/13/2026, then Admitted /
Non-Admitted on `Market`, Multi-National from the Masterfile. Its files keep the October 2026 headers.

Each report also writes an `Allianz <country> Control - <YYYY-MM>.csv` control file. Download
these exports before building:
- the country's NetSuite Account Current;
- for Germany, Denmark, France, Sweden and the UK Branch, the Snowflake `Policy Query` (taxes and the
  two sublimits; it replaced the Looker `Germany report for Allianz` on 2026-12-03). Endorsements and
  cancellations take the policy's taxes scaled to their premium. `SL Tax Amount` (Slovenia) is blank
  because Policy Query doesn't have it. These reports also run `allianz_sublimits_within_aggregate_limit`.

HDI Australia isn't split. Each format writes one CSV, `Coalition - HDI Australia - <Month> <YYYY> BDX Report.csv`
(and `... (Canada Format) ...`), plus an `HDI <format> Control - <YYYY-MM>.csv`. The AUS-format build
stops if NetSuite search 10442 exports a non-numeric `Stamp Duty Total` (e.g. `ERROR: Invalid
Expression`). Fix the search and re-export; the new export loads on its own.

The files are written to `output_dir` (`~/Downloads` by default). File names can use `{Month}`
(`September`) alongside `{M}`, `{MM}`, `{YYYY}`, `{YY}` and `{YYYY-MM}`.

Optional: to compare a build against the files that were actually sent (Account Current/<month>/Day N):
```text
uv run finance-tools allianz-us-bdx check --month 2026-09
```
The same works with `vantage-bdx` and `msig-aus-bdx`. For the Allianz international files:
```text
uv run finance-tools allianz-intl-bdx check --month 2026-10 --country deu
uv run finance-tools allianz-intl-bdx transactions --month 2026-08   # Internal IDs only, with that month's Masterfile
```
`transactions` checks a past month without changing the Master loaded in PipeUI.

Then check the whole Day folder once the files are on Drive:
```text
uv run finance-tools bdx-checks --month 2026-11 --day 5
```
It lists each deliverable (and the empty ones to move to `NA/`), the tie-out to the Masterfile, and
the tax checks. An Allianz US row whose count is off only by $0 Master lines reads "ties: the missing
lines are $0": the build drops $0 `endorsement_replacement` rows.

### If a build feels slow
After **Run** or **Build file** in the Report Builder, open **Took …s** under the buttons. It lists
each phase (the source's prep, the report's steps, the file write) and every step inside it.
"In workers" is time spent starting a separate Python process for a function and passing the data
to and from it. The same summary is printed in the server terminal as a `[timing]` line.

## 8. Back up your database
All of your reports, joins and loaded data live in `pipeui.db`. Copy it before any big change,
such as a new carrier setup or a PipeUI update:
```text
cp pipeui.db pipeui.db.2026-10-20-pre-<what>.bak
```
To restore, stop the server and copy the backup back over `pipeui.db`.

## 9. Change the ⓘ explainer text
Every ⓘ in PipeUI reads its text from PipeUI's `help.yaml`. To change the wording, open
**Settings → Advanced → Explainer text** and list only the entries you want to change, under
the same section and key:
```yaml
fields:
  reports_list: Our wording for the reports list.
```
**Copy all defaults into editor** fills the box with every entry, commented out, so you can
uncomment the ones you need. Saving checks the keys (a typo is shown with the closest match) and
the new text shows straight away. It is saved to `pipeui.help.yaml` in the `finance-tools` root.
That file is committed, so the team shares the same wording. **Reset to defaults** deletes it.

## 10. Share a setup with another analyst
A setup file carries reports and the sources behind them: their prep steps, joins, column rules,
sheet and control-file settings, and each report's steps and file name. It never carries loaded
data, so it's small and safe to send on Slack or Drive.

**To send one:** in the **Report Builder**, click **Export setup…**, tick the reports (or
**Everything**) and click **Export setup**. To send a single report, select it and click
**Export** next to Duplicate. Sources that a report joins (the Masterfile, Limits and so on)
are included automatically. The file is saved to your downloads as `pipeui-setup-<name>-<date>.json`.

**To import one:**
1. Update your `finance-tools` folder (`git pull`), so you have the same functions as the sender.
2. Start PipeUI, go to the **Report Builder** and click **Import setup…**, then pick the file.
3. Check the preview. Each source, report and function set shows as **New**, **Already set up**
   or **Different**. For anything different, pick **Keep mine** (the default), **Replace** or
   **Import as copy**. Replacing a source keeps its loaded data and its other reports.
   If the preview lists **Functions needed**, run `git pull` in `finance-tools` and click
   **Rescan functions**.
4. Click **Import**, then put the month's exports in your watch folder (usually
   `~/Downloads`). They load into the imported sources like any other file.

Importing the same file twice changes nothing. Back up `pipeui.db` first (step 8) if you're
going to replace anything.

## 11. Sharing PipeUI with analysts (building the zip)
Analysts don't clone anything. They get one zip that runs on its own (see the
[quick start](#quick-start-for-analysts-the-pipeui-zip)). To build it from your machine:

```text
uv run finance-tools pipeui-release
```

It writes `dist/PipeUI-<date>.zip` with:
- **finance-tools** as it stands, minus tests, the wiki, your configs, `pipeui.db` and backups.
- **pipeui and dirlin as wheels** in `vendor/`, built from your `~/Developer/pipeui` checkout
  (whatever branch is checked out) and from the dirlin commit pinned in `uv.lock`.
  `pyproject.toml` and `uv.lock` in the zip point at those wheels, so analysts need neither the
  pipeui repo nor git.
- **Your whole setup** (every source, join and report; no data) as `setup/pipeui-setup.json`.
  It comes from the running PipeUI if there is one, otherwise from `pipeui.db` read-only. The
  launcher imports it on the analyst's first run, and again once per new release (new items are
  created, existing ones kept).
- `VERSION.txt`, naming the finance-tools and pipeui commits it was built from.

It refuses to build while finance-tools or pipeui has uncommitted changes. Commit first, or
pass `--allow-dirty` to ship the working tree. Then put the zip in the Finance shared drive.

Every function a report uses must live in `src/finance_tools/pipeui_functions/`, because that's
all the zip contains. Functions scanned from other repos (`~/Developer/otc-dq`,
`~/Developer/bdx`) aren't shipped. That's why the otc-dq cleaners the Vantage sources use are
copied into `pipeui_functions/shared/transforms.py`.

## Troubleshooting
| Problem                                           | Fix                                                                                 |
|---------------------------------------------------|-------------------------------------------------------------------------------------|
| `Could not locate pipeui.config.json`             | Run `uv run pipeui init` in the `finance-tools` root                                |
| `Could not locate finance_tools.config.json`      | Copy `finance_tools.config.example.json` to `finance_tools.config.json` (step 4)    |
| `Expected a path to a folder / directory`         | A path in `finance_tools.config.json` doesn't exist. Check the Google Drive paths   |
| `PipeUI isn't reachable at http://127.0.0.1:8000` | Start the server first (`uv run finance-tools pipeui`) in another terminal          |
| `address already in use` on start                 | PipeUI is already running, or something else is using port 8000. Set `"port"` in the config |
| `uv sync` can't find `../pipeui`                  | Clone pipeui next to finance-tools (see step 2)                                     |
| BDX `setup` fails on a missing endpoint or report | You're on pipeui `main`. Switch to the BDX branch (see step 2)                       |
| `No export in ~/Downloads for [...]`              | Download the listed exports, then rerun `setup`                                     |
| A code change in `pipeui/` doesn't show up        | Restart the server for Python changes. Refresh the browser for frontend changes     |
