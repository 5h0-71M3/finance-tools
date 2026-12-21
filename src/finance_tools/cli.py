"""Module holding the Command Line Interface Functions"""
from datetime import date

import pandas as pd
import typer
from dirlin import Folder
from rich.console import Console
from typing_extensions import Annotated

from finance_tools.core.checks import find_term_extension_transaction
from finance_tools.deliverables import (
    _convert_date_string_to_folder,
    export_masterfile_reported,
    swissre_doc_namer,
    download_validation_log,
)
from finance_tools.io.directory_handler import FOLDERS
from finance_tools.tasks.ad_hoc import current_reported, compare_to_itd
app = typer.Typer()
console = Console()
f = FOLDERS()


############################
# PIPEUI
############################
def _find_pipeui_project_dir():
    """The dir owning pipeui.config.json, or None."""
    from finance_tools.io._config import find_config_dir

    return find_config_dir("pipeui.config.json")


@app.command()
def pipeui():
    """Launch the PipeUI server (data-pipeline UI) using the repo's pipeui.config.json."""
    import os

    project_dir = _find_pipeui_project_dir()
    if project_dir is None:
        console.print(
            "[red]Could not locate pipeui.config.json.[/red] "
            "Run `pipeui init` in the finance-tools repo root first."
        )
        raise typer.Exit(1)

    os.chdir(project_dir)  # pipeui reads config + db relative to CWD; reload subprocess inherits it
    from pipeui.app.cli import cmd_start  # lazy: pulls in uvicorn only when launching
    console.print(f"[green]Starting PipeUI[/green] (project: {project_dir})")
    cmd_start()


@app.command()
def pipeui_register_bdx(
        route: Annotated[
            str,
            typer.Option(
                "--route", "-r",
                help="only the reports one otc BDX route reads: master, day1, day5, day10, zurich, aspen, "
                     "day15, lloyds-er, sre-ytd. Default: all.",
            )
        ] = None,
        name: Annotated[list[str], typer.Option(
            "--name", "-n", help="only these reports, by manifest name (repeatable)")] = None,
        folder: Annotated[str, typer.Option(help="where the exports are downloaded")] = "~/Downloads",
        max_age_days: Annotated[int, typer.Option(help="ignore exports saved longer ago than this (0 = any age)")] = 30,
        url: Annotated[str, typer.Option(help="running pipeui; default reads host/port from pipeui.config.json")] = None,
        dry_run: Annotated[bool, typer.Option("--dry-run", help="show what would be registered; change nothing")] = False,
        watch: Annotated[bool, typer.Option(help="add the folder to pipeui's watch folders afterwards")] = True,
):
    """Register the otc BDX input reports in a running PipeUI (start it with `finance-tools pipeui`).

    Each report is registered from the newest matching export in the folder and loaded immediately.
    After that, PipeUI's watch folder loads new downloads by itself. Re-run as more exports arrive:
    reports that are already registered are skipped, and so are exports an existing report already
    claims (that report keeps loading them).
    """
    import json
    from pathlib import Path

    import requests
    from rich.markup import escape
    from rich.table import Table

    from finance_tools.bdx_reports.manifest import DEFERRED, reports_for
    from finance_tools.bdx_reports.register import REGISTER, PipeuiClient, plan_registrations

    specs = reports_for(route)
    if name:
        specs = tuple(s for s in specs if s.name in name)
    if not specs:
        console.print(f"[red]No BDX reports for route {route!r}.[/red]")
        raise typer.Exit(1)

    if url is None:
        project_dir = _find_pipeui_project_dir()
        config = json.loads((project_dir / "pipeui.config.json").read_text()) if project_dir else {}
        url = f"http://{config.get('host', '127.0.0.1')}:{config.get('port', 8000)}"
    client = PipeuiClient(url)
    try:
        existing = client.existing_reports()
    except requests.RequestException:
        console.print(f"[red]PipeUI isn't reachable at {url}.[/red] Start it with `finance-tools pipeui` first.")
        raise typer.Exit(1)

    source_folder = Path(folder).expanduser()
    plans = plan_registrations(specs, source_folder, existing, max_age_days or None)

    table = Table(title=f"BDX reports ({route or 'all routes'}) from {source_folder}")
    for col in ("Report", "Status", "File", "Detail"):
        table.add_column(col)
    for plan in plans:
        status, detail = plan.status, plan.detail
        if plan.status == REGISTER and not dry_run:
            body = client.register_from_path(plan.spec, plan.file)
            if body.get("ok"):
                ingest = body.get("ingest") or {}
                status = "loaded into existing" if body.get("matched_existing") else "registered"
                detail = f"{ingest.get('status')}: {ingest.get('rows_ingested', 0):,} rows"
                if ingest.get("message"):
                    detail += f" ({ingest['message']})"
            else:
                status, detail = "failed", "; ".join(body.get("errors", []))
        cells = (plan.spec.name, status, plan.file.name if plan.file else "", detail)
        table.add_row(*(escape(c) for c in cells))  # filenames like "[updated]" aren't rich markup
    console.print(table)

    if watch and not dry_run:
        paths = client.add_watch_folder(source_folder)
        console.print(f"[green]Watch folders:[/green] {', '.join(paths)}")

    if route is None:
        console.print(f"[dim]{len(DEFERRED)} BDX inputs aren't set up as reports yet — see "
                      f"finance_tools/bdx_reports/manifest.py DEFERRED.[/dim]")


def _pipeui_url(url: str | None) -> str:
    """``url``, or the running pipeui's address from pipeui.config.json."""
    import json

    if url:
        return url
    project_dir = _find_pipeui_project_dir()
    config = json.loads((project_dir / "pipeui.config.json").read_text()) if project_dir else {}
    return f"http://{config.get('host', '127.0.0.1')}:{config.get('port', 8000)}"


@app.command()
def pipeui_release(
        pipeui_dir: Annotated[str, typer.Option(help="the pipeui checkout to vendor (its current branch)")]
        = "~/Developer/pipeui",
        out_dir: Annotated[str, typer.Option(help="where the zip is written")] = "dist",
        url: Annotated[str, typer.Option(help="running pipeui to export the setup from; default reads "
                                              "pipeui.config.json, falling back to pipeui.db")] = None,
        allow_dirty: Annotated[bool, typer.Option(
            "--allow-dirty", help="ship uncommitted changes in finance-tools / pipeui")] = False,
):
    """Build the analyst zip of PipeUI: pipeui + dirlin vendored as wheels, plus your setup.

    Analysts unzip it and double-click PipeUI.command. No git, no sibling pipeui repo, no Python
    needed; the launcher installs uv + Python and imports the bundled setup on first run.
    See PIPEUI.md → "Sharing PipeUI with analysts".
    """
    import json
    from pathlib import Path

    from finance_tools.release import ReleaseError, build_release

    repo = Path(__file__).resolve().parents[2]
    config_path = repo / "pipeui.config.json"
    config = json.loads(config_path.read_text()) if config_path.is_file() else {}
    db_path = Path(config.get("db_path", "pipeui.db")).expanduser()
    try:
        zip_path = build_release(
            repo=repo, pipeui_dir=Path(pipeui_dir), out_dir=repo / out_dir, url=_pipeui_url(url),
            db_path=db_path if db_path.is_absolute() else repo / db_path, allow_dirty=allow_dirty,
            log=console.print,
        )
    except ReleaseError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)
    console.print(f"[green]Built {zip_path}[/green] ({zip_path.stat().st_size / 1e6:.1f} MB). "
                  f"Put it in the Finance shared drive for analysts.")


@app.command()
def allianz_us_bdx(
        step: Annotated[str, typer.Argument(help="setup | check | expo-bookroll")],
        month: Annotated[str, typer.Option(help="check: AC month, YYYY-MM. Default: the month 15 days ago")] = None,
        folder: Annotated[str, typer.Option(help="setup / expo-bookroll: where the exports are downloaded (pipeui's watch folder)")] = "~/Downloads",
        url: Annotated[str, typer.Option(help="running pipeui; default reads host/port from pipeui.config.json")] = None,
        file: Annotated[str, typer.Option(help="expo-bookroll: the Expo Renewal Book Analysis workbook (.xlsx) or All Accounts CSV. Default: the newest in --folder")] = None,
):
    """Allianz US Day 5 BDX in PipeUI. The monthly run is in the PipeUI page itself:
    Data → Allianz US AC → Outputs → Build output files.

    \b
    setup  one-time (re-runnable) wiring: the Master report reads the Masterfile's "Master"
           sheet; "Allianz US AC" gets its joins, the "Allianz US BDX" set, select_columns, and
           its outputs (Runoff / Admitted / Non-Admitted / Multi-National + Day 5 control file)
    check  build a month's files through PipeUI and diff them against the files sent
           (Account Current/<month>/Day 5)
    expo-bookroll
           turn the Expo Renewal Book Analysis sheet into "Allianz Expo Bookroll <date>.csv" in
           --folder (pipeui loads it; Allianz Bookroll = Yes for its matched Expo renewals). Run it
           whenever the sheet is updated, before building the month.
    """
    from datetime import timedelta
    from pathlib import Path

    import requests

    from finance_tools.bdx_reports import allianz_us as A
    from finance_tools.bdx_reports.manifest import reports_for
    from finance_tools.bdx_reports.register import PipeuiClient, newest_matching_file
    from finance_tools.io._config import directory_config

    if step == "expo-bookroll":  # a file conversion: doesn't need PipeUI running
        source_folder = Path(folder).expanduser()
        newest = lambda pattern: max(source_folder.glob(pattern), key=lambda p: p.stat().st_mtime, default=None)
        workbook = Path(file).expanduser() if file else newest("Expo Renewal Book Analysis*.[xc][ls][sv]*")
        if workbook is None or not workbook.exists() or workbook.suffix.lower() not in (".xlsx", ".csv"):
            console.print(f"[red]No Expo Renewal Book Analysis workbook / CSV found ({file or source_folder}).[/red]")
            raise typer.Exit(1)
        outside = None
        if workbook.suffix.lower() == ".csv":  # a CSV is the All Accounts tab only: Outside Window from the workbook
            outside = newest("Expo Renewal Book Analysis*.xlsx")
            console.print(f"Outside Window tab from {outside.name}" if outside else
                          "[yellow]No Expo workbook for the Outside Window tab: All Accounts only.[/yellow]")
        policies = A.expo_bookroll_policies(workbook, outside)
        target = source_folder / A.EXPO_FILE.format(date=date.today().isoformat())
        policies.to_csv(target, index=False)
        counts = policies["Match Confidence"].fillna("(blank)").value_counts().to_dict()
        console.print(f"[green]Wrote[/green] {target} — {len(policies)} Expo renewal policies from {workbook.name} {counts}")
        return

    client = PipeuiClient(_pipeui_url(url))
    try:
        client.sources()
    except requests.RequestException:
        console.print(f"[red]PipeUI isn't reachable at {client.base_url}.[/red] Start it with `finance-tools pipeui` first.")
        raise typer.Exit(1)

    if step == "setup":
        source_folder = Path(folder).expanduser()
        specs = {s.name: s for s in reports_for("day5")}
        inputs = ("Endorsements", "STM Limits Report", "MPL - Premium Breakdown", "Kentucky Taxes", "Allianz Expo Bookroll")
        newest = {name: newest_matching_file(source_folder, specs[name].pattern) for name in inputs}
        missing = [name for name, file in newest.items() if file is None]
        if missing:
            console.print(f"[red]No export in {source_folder} for {missing}.[/red]")
            raise typer.Exit(1)
        done = A.setup_pipeline(client, *(newest[n].name for n in inputs))
        for line in done or ["already set up — nothing to change"]:
            console.print(f"  {line}")
    elif step == "check":
        month = month or (date.today() - timedelta(days=15)).strftime("%Y-%m")
        sent_dir = Path(directory_config["account_current"]) / month / "Day 5"
        built, results = A.check(client, month, sent_dir)
        for f in built["files"]:
            console.print(f"[green]Wrote[/green] {f['path']} ({f['rows']:,} rows)")
        console.print(A.parity_report(results) or f"No sent files to compare in {sent_dir}.", markup=False, highlight=False)
    else:
        console.print(f"[red]Unknown step {step!r}.[/red] Use setup, check or expo-bookroll.")
        raise typer.Exit(1)


@app.command()
def vantage_bdx(
        step: Annotated[str, typer.Argument(help="setup | check")],
        month: Annotated[str, typer.Option(help="check: AC month, YYYY-MM. Default: the month 15 days ago")] = None,
        url: Annotated[str, typer.Option(help="running pipeui; default reads host/port from pipeui.config.json")] = None,
):
    """Vantage Day 3 account current in PipeUI. The monthly run is in the PipeUI page itself:
    Data → STMVantageAccountCurrentResults256 → Outputs → Build output files.

    \b
    setup  one-time (re-runnable) wiring: the Vantage report gets the Master join, the
           "Vantage BDX" set, rename / select_columns and its output file
    check  build a month's file through PipeUI and diff it against the file sent
           (Account Current/<month>/Day 3)
    """
    from datetime import timedelta
    from pathlib import Path

    import requests

    from finance_tools.bdx_reports import allianz_us as A
    from finance_tools.bdx_reports import vantage as V
    from finance_tools.bdx_reports.register import PipeuiClient
    from finance_tools.io._config import directory_config

    client = PipeuiClient(_pipeui_url(url))
    try:
        client.sources()
    except requests.RequestException:
        console.print(f"[red]PipeUI isn't reachable at {client.base_url}.[/red] Start it with `finance-tools pipeui` first.")
        raise typer.Exit(1)

    if step == "setup":
        for line in V.setup_pipeline(client) or ["already set up — nothing to change"]:
            console.print(f"  {line}")
    elif step == "check":
        month = month or (date.today() - timedelta(days=15)).strftime("%Y-%m")
        sent_dir = Path(directory_config["account_current"]) / month / V.SENT_FOLDER
        built, results = V.check(client, month, sent_dir)
        for f in built["files"]:
            console.print(f"[green]Wrote[/green] {f['path']} ({f['rows']:,} rows)")
        console.print(A.parity_report(results) or f"No sent file to compare in {sent_dir}.", markup=False, highlight=False)
    else:
        console.print(f"[red]Unknown step {step!r}.[/red] Use setup or check.")
        raise typer.Exit(1)


@app.command()
def msig_aus_bdx(
        step: Annotated[str, typer.Argument(help="setup | check")],
        month: Annotated[str, typer.Option(help="check: AC month, YYYY-MM. Default: the month 15 days ago")] = None,
        url: Annotated[str, typer.Option(help="running pipeui; default reads host/port from pipeui.config.json")] = None,
):
    """MSIG Australia Day 10 account current in PipeUI, in the layout MSIG agreed on. The monthly
    run is in the PipeUI page itself: Data → MSIG AUS AC → Outputs → Build output files.

    \b
    setup  one-time (re-runnable) wiring: the MSIG report gets its joins (STM Limits, Endorsements,
           STM Transaction Report, Endorsement Query, MSIG Australia Risk BDX, Master), the
           "MSIG AUS BDX" set, select_columns, its output file and control file
    check  build a month's file through PipeUI and diff it against the file sent
           (Account Current/<month>/Day 10, the "(Updated)" one if there is one), on its columns
    """
    from datetime import timedelta
    from pathlib import Path

    import requests

    from finance_tools.bdx_reports import allianz_us as A
    from finance_tools.bdx_reports import msig_aus as M
    from finance_tools.bdx_reports.register import PipeuiClient
    from finance_tools.io._config import directory_config

    client = PipeuiClient(_pipeui_url(url))
    try:
        client.sources()
    except requests.RequestException:
        console.print(f"[red]PipeUI isn't reachable at {client.base_url}.[/red] Start it with `finance-tools pipeui` first.")
        raise typer.Exit(1)

    if step == "setup":
        for line in M.setup_pipeline(client) or ["already set up — nothing to change"]:
            console.print(f"  {line}")
    elif step == "check":
        month = month or (date.today() - timedelta(days=15)).strftime("%Y-%m")
        sent_dir = Path(directory_config["account_current"]) / month / M.SENT_FOLDER
        built, results = M.check(client, month, sent_dir)
        for f in built["files"]:
            console.print(f"[green]Wrote[/green] {f['path']} ({f['rows']:,} rows)")
        console.print(A.parity_report(results) or f"No sent file to compare in {sent_dir}.", markup=False, highlight=False)
    else:
        console.print(f"[red]Unknown step {step!r}.[/red] Use setup or check.")
        raise typer.Exit(1)


@app.command()
def allianz_intl_bdx(
        step: Annotated[str, typer.Argument(help="setup | check | transactions | customer-type | zurich-crime")],
        country: Annotated[list[str], typer.Option(
            help="aus, aus-uk, deu, dnk, fra, swe, ukbranch, uk, hdi-aus, hdi-aus-can, hartford, hdi-can, chaucer, "
                 "msig-us, fortegra, zurich, zurich-premium, zurich-crime (repeatable). Default: all")] = None,
        month: Annotated[str, typer.Option(help="check / transactions: AC month, YYYY-MM. Default: the month 15 days ago")] = None,
        master: Annotated[str, typer.Option(
            help="transactions: that month's Cyber Masterfile. Default: the one in Account Current/<month>")] = None,
        policylist: Annotated[str, typer.Option(
            help="transactions: a PolicyList export for Insurance Program / Multi-National Policy, "
                 "where the Master and the export don't have them")] = None,
        url: Annotated[str, typer.Option(help="running pipeui; default reads host/port from pipeui.config.json")] = None,
):
    """Allianz international account current files in PipeUI (Day 5: Australia in AUS and UK
    format, Germany, Denmark, Allianz UK; Day 10: France, Sweden, UK Branch of GmbH), split New Allianz style
    into IIP1bn+ (Multi-National Policy), else Runoff (effective before 9/1/2026), else 1bn+
    (Insurance Program = Large Market) / Sub1bn (Allianz UK: each of those for Primary and Excess); and HDI
    Australia (Day 10, AUS format and Canada format), one file each, not split. The monthly run is
    in the PipeUI page itself: Data → the country's AC report → Outputs → Build output files.

    \b
    setup         one-time (re-runnable) wiring of every country's report: Master / PolicyList /
                  Germany-report joins, its "Allianz <country> BDX" set, columns, outputs and control file
    check         build the month through PipeUI and diff each file against what was sent
                  (the New Allianz split files, or the single file sent before the split)
    transactions  without PipeUI: gate the newest export with a month's Master and compare the
                  Internal IDs (per Book for a split month) with what was sent
    customer-type without PipeUI: turn the newest Looker "Allianz UK - Customer Type" export in
                  Downloads into "Allianz UK Customer Type <date>.csv" there (the classified
                  transactions; PipeUI loads it for Allianz UK). Run it before each Allianz UK build.
    zurich-crime  without PipeUI: turn the newest Looker "Exec Risks Zurich Crime Premium Report"
                  in Downloads into "Zurich Crime Premium <date>.csv" there (keyed on Looker's row
                  number; PipeUI loads it for the Zurich Crime file). Run it before each Zurich build.

    Also the Day 10 carriers ported from otc: Hartford UK, HDI Canada, Chaucer, MSIG US, Fortegra, and
    Zurich (AC, Premium, Crime; each an internal and a carrier copy).
    """
    from datetime import timedelta
    from pathlib import Path

    import requests

    from finance_tools.bdx_reports import allianz_intl as I
    from finance_tools.bdx_reports.register import PipeuiClient
    from finance_tools.io._config import directory_config

    keys = tuple(country or I.COUNTRIES)
    unknown = [k for k in keys if k not in I.COUNTRIES]
    if unknown:
        console.print(f"[red]Unknown country {unknown}.[/red] Use {', '.join(I.COUNTRIES)}.")
        raise typer.Exit(1)
    month = month or (date.today() - timedelta(days=15)).strftime("%Y-%m")
    account_current = Path(directory_config["account_current"]).expanduser()

    if step == "customer-type":
        downloads = Path(directory_config["downloads"]).expanduser()
        looker = max(downloads.glob(I.CUSTOMER_TYPE_LOOKER), key=lambda p: p.stat().st_mtime, default=None)
        if looker is None:
            console.print(f"[red]No Looker '{I.CUSTOMER_TYPE_LOOKER}' export in {downloads}.[/red]")
            raise typer.Exit(1)
        classified = I.customer_type_list(looker)
        target = downloads / I.CUSTOMER_TYPE_FILE.format(date=date.today().isoformat())
        classified.to_csv(target, index=False)
        counts = classified.iloc[:, 1].value_counts().to_dict()
        console.print(f"[green]Wrote[/green] {target} — {len(classified):,} classified transactions from {looker.name} {counts}")
        return

    if step == "zurich-crime":
        downloads = Path(directory_config["downloads"]).expanduser()
        looker = max(downloads.glob(I.ZURICH_CRIME_LOOKER), key=lambda p: p.stat().st_mtime, default=None)
        if looker is None:
            console.print(f"[red]No Looker '{I.ZURICH_CRIME_LOOKER}' export in {downloads}.[/red]")
            raise typer.Exit(1)
        crime = I.zurich_crime_list(looker)
        target = downloads / I.ZURICH_CRIME_FILE.format(date=date.today().isoformat())
        crime.to_csv(target, index=False)
        console.print(f"[green]Wrote[/green] {target} — {len(crime):,} crime lines from {looker.name}")
        return

    if step == "transactions":
        master_path = Path(master).expanduser() if master else I.master_for(account_current, month)
        downloads = Path(directory_config["downloads"]).expanduser()
        pl = Path(policylist).expanduser() if policylist else None
        for key in keys:
            try:
                result = I.check_transactions(I.COUNTRIES[key], month, master_path, account_current, downloads, pl)
            except FileNotFoundError as exc:
                console.print(f"{I.COUNTRIES[key].label} {month}: {exc}", markup=False)
                continue
            console.print(result.report(), markup=False, highlight=False)
        return

    client = PipeuiClient(_pipeui_url(url))
    try:
        client.sources()
    except requests.RequestException:
        console.print(f"[red]PipeUI isn't reachable at {client.base_url}.[/red] Start it with `finance-tools pipeui` first.")
        raise typer.Exit(1)

    if step == "setup":
        for line in I.setup_pipeline(client, keys) or ["already set up — nothing to change"]:
            console.print(f"  {line}", markup=False)
    elif step == "check":
        for key in keys:
            try:
                built, lines = I.check_build(client, I.COUNTRIES[key], month, account_current)
            except (LookupError, RuntimeError) as exc:
                console.print(f"{I.COUNTRIES[key].report}: {exc}", markup=False)
                continue
            for f in built["files"]:
                console.print(f"[green]Wrote[/green] {f['path']} ({f['rows']:,} rows)")
            console.print("\n".join(lines), markup=False, highlight=False)
    else:
        console.print(f"[red]Unknown step {step!r}.[/red] Use setup, check, transactions, customer-type or zurich-crime.")
        raise typer.Exit(1)


############################
# BDX SUPPORT
############################
@app.command()
def bdx_checks(
        month: Annotated[str, typer.Option(help="AC month, YYYY-MM. Default: the month 15 days ago (the last one sent)")] = None,
        day: Annotated[int, typer.Option(help="the Day folder: 1, 3, 5, 10 or 15")] = 5,
        folder: Annotated[str, typer.Option(help="the Account Current folder. Default: directory_config")] = None,
        tolerance: Annotated[float, typer.Option(help="how far a total may be from its parts")] = 0.03,
        out: Annotated[str, typer.Option(help="where to write the HTML. Default: ~/Downloads/BDX Checks - <month> - Day <N>.html")] = None,
        master: Annotated[str, typer.Option(help="the Cyber Masterfile to tie to. Default: the newest in Account Current/<month>")] = None,
        open_report: Annotated[bool, typer.Option("--open/--no-open", help="open the report in the browser")] = True,
        serve: Annotated[bool, typer.Option("--serve", help="serve the page locally and recheck it whenever a file "
                                                           "of the Day is saved (Ctrl-C to stop)")] = False,
        port: Annotated[int, typer.Option(help="--serve: the local port (0 = any free one)")] = 0,
):
    """Checks the files in Account Current/<month>/Day N and writes an HTML report: an overview (what
    to fix, fill in by hand or move to NA/; one card per report) with the drill-down in each card:
    1. Deliverables: each split of the Day, with its file and Master lines; splits with no
       transactions (move the file to NA/, log N/A) come first, then missing files.
    2. Tie-out: one row per Tie-Out tab row, AC (the files) against the Master side computed from
       the Masterfile's Master sheet, ready to type into the Tie-Out tab.
    3. File checks: the tax fields tie to the file's total-tax column; international Allianz files'
       taxes tie, row by row, to the Master; lines filled by hand (package keys, NYFTZ, State Fee).
    With --serve the page rechecks itself when a file is saved. More checks go in
    finance_tools/bdx_checks/checks.py."""
    import webbrowser
    from datetime import timedelta
    from pathlib import Path

    from finance_tools.bdx_checks import report as R
    from finance_tools.io._config import directory_config

    month = month or (date.today() - timedelta(days=15)).strftime("%Y-%m")
    root = Path(folder).expanduser() if folder else Path(directory_config["account_current"])
    target = Path(out).expanduser() if out else Path.home() / "Downloads" / f"BDX Checks - {month} - Day {day}.html"
    master_path = Path(master).expanduser() if master else None
    live = None
    try:
        if serve:
            from finance_tools.bdx_checks.serve import LiveReport

            live = LiveReport(root, month, day, tolerance, master_path, target)
            report = live.report
        else:
            report = R.run(root, month, day, tolerance, master_path)
    except FileNotFoundError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(1)
    from finance_tools.bdx_checks import master as M

    tie = report.master
    console.print(f"Masterfile: {tie.path.name if tie.path else '—'}" + (f"  [red]{tie.note}[/red]" if tie.note else ""))
    console.print("\n[bold]Reports[/bold]")
    colours = {R.FIX: "red", R.FILL: "yellow", R.MOVE: "yellow", R.READY: "green", R.NOT_APPLICABLE: "dim"}
    for card in R.build_cards(report):
        counts = ", ".join(f"{n} {R.CARD_STATUS_TEXT[level].lower()}" for level, n in card.counts.items() if n)
        colour = colours[card.status]
        console.print(f"  [{colour}]{R.CARD_STATUS_TEXT[card.status]:16}[/{colour}] {card.name:32} {counts}")
    console.print("\n[bold]1. Deliverables[/bold]")
    for d in tie.deliverables:
        colour = "yellow" if d.status in M.NEEDS_MOVE else "red" if d.status in M.PROBLEMS else \
            "dim" if d.status.startswith("N/A") or d.status == M.IN_UNSPLIT else "green"
        master_lines = "—" if d.master_count is None else f"{d.master_count:,}"
        console.print(f"  [{colour}]{d.status:54}[/{colour}] {d.split.key:42} file {d.file_count:>6,} / Master {master_lines:>6}")
    for f in tie.other_files:
        console.print(f"  [dim]{'not computed from the Master':54}[/dim] {f.name} ({f.count:,} line{'' if f.count == 1 else 's'})")
    console.print("\n[bold]2. Tie-out (AC vs Master)[/bold]")
    for row in tie.tie_rows:
        colour = "green" if row.status == M.TIES else "red"
        master_text = "—" if row.master_count is None else f"{row.master_count:,} / {row.master_premium:,.2f}"
        console.print(f"  [{colour}]{row.status:8}[/{colour}] {row.label:42} AC {row.ac_count:>6,} / {row.ac_premium:>15,.2f}"
                      f"   Master {master_text}")
    console.print("\n[bold]3. File checks[/bold]")
    for entry in report.files:
        if entry.error:
            console.print(f"  [red]error[/red]  {entry.name}: {entry.error}")
        for result in entry.results:
            if result.summary == "no tax fields":
                continue
            colour = {"pass": "green", "fail": "red", "review": "yellow"}.get(result.status, "dim")
            console.print(f"  [{colour}]{result.status:6}[/{colour}] {entry.name}: {result.summary}")
    target.write_text(R.render_html(report), encoding="utf-8")
    failed = sum(f.failed for f in report.files)
    console.print(f"\n{len(report.files)} files · {len(tie.to_move)} N/A to move · {len(tie.problems)} deliverables to look at · "
                  f"{tie.off} tie-outs off · {failed} files with check rows off · "
                  f"{sum(any(r.status == 'review' for r in f.results) for f in report.files)} files with lines to fill / review → {target}")
    if live is not None:
        from finance_tools.bdx_checks.serve import serve as start

        server = start(live, port)
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        console.print(f"\n[bold]Live:[/bold] {url} rechecks when a file of Day {day} is saved. Ctrl-C to stop.")
        if open_report:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            console.print("Stopped.")
        finally:
            server.server_close()
        return
    if open_report:
        webbrowser.open(target.as_uri())


@app.command()
def validate_bdx():
    """Function for running the validations log for available BDX reports"""
    download_validation_log(f)


@app.command()
def lloyds_risk_bdx(
        period: Annotated[
            str,
            typer.Option(
                "--period",
                "-p",
                help="month being reported, like `2026.09`. Defaults to last month; reads the month before it.",
            )
        ] = None,
        old_dir: Annotated[str, typer.Option(help="override the folder searched (with subfolders) for last month's sent files")] = None,
        out_dir: Annotated[str, typer.Option(help="override the folder the deliverables are written to")] = None,
        port: int = 8765,
):
    """Opens the Lloyds Risk BDX page: upload the UK / Canada Looker downloads and it writes the 4 deliverables
    into `Day 5/Risk`, keeping each policy on the UMR it was sent under last month.
    """
    import threading
    import webbrowser
    from pathlib import Path

    import uvicorn
    from dateutil.relativedelta import relativedelta

    from finance_tools.lloyds_risk.server import create_app

    if period is None:
        current, previous = f.MASTER_FOLDER.path, f.PREVIOUS_MASTER_FOLDER.path
    else:
        _year, _month = _convert_date_string_to_folder(period)
        _previous = date(_year, _month, 1) + relativedelta(months=-1)
        current = f.ACCOUNT_CURRENT / f"{_year:04d}-{_month:02d}"
        previous = f.ACCOUNT_CURRENT / _previous.strftime("%Y-%m")

    # the sent files' subfolder is named differently each month (Supplemental / Risk / Lloyds Risk BDX - …),
    # so search all of last month's Day 5
    old_path = Path(old_dir).expanduser() if old_dir else Path(previous) / "Day 5"
    out_path = Path(out_dir).expanduser() if out_dir else Path(current) / "Day 5" / "Risk"
    url = f"http://127.0.0.1:{port}"
    console.print(f"[green]Last month's files:[/green] {old_path}")
    console.print(f"[green]Writing to:[/green] {out_path}")
    console.print(f"[green]Open[/green] {url}  (Ctrl+C to stop)")

    threading.Timer(1.0, webbrowser.open, [url]).start()  # give uvicorn a moment to bind first
    uvicorn.run(create_app(old_path, out_path), host="127.0.0.1", port=port, log_level="warning")


@app.command()
def generate_hartford_itd():
    """IMPORTANT: Needed to create the Hartford Report. NEED: to add previous Hartford Reports to Desktop folders.
    """
    folder = Folder(f.DESKTOP / "Hartford")
    df = folder.find_and_combine(recurse=True)
    df.to_excel(f.DOWNLOADS / f"Hartford ITD Report - {date.today()}.xlsx")


@app.command()
def generate_aspen_soft_delete_sheet():
    """IMPORTANT: Needed to create the Aspen BDX Report. NEED: ADD MASTER file to Desktop Masters folder
    """
    # Soft Delete File For Aspen
    df1 = f.get_master_log(tab="soft_deletes")
    df2 = f.get_master_log(tab="binder_edits")
    df3 = f.get_master_log(tab="zero_dollar")

    df = pd.concat([df1, df2, df3])

    file_path = f.DOWNLOADS / f"All Master Log - Not Reported - {date.today()}.xlsx"
    df.to_excel(file_path)

# /Users/shomendoza/Library/CloudStorage/GoogleDrive-sho.mendoza@coalitioninc.com/Shared drives/Finance/OTC/Data Analysis

############################
# NETSUITE UPLOADS
############################
@app.command()
def daily_checks():
    """function for running the `Daily Checks` on Netsuite transactions and returning
    policies that need to be updated or further reviewed. NEED: POLICY LIST in the Downloads folder.

    Currently, runs the following checks:
        1. find_term_extension_transaction: for finding future endorsements that causes negative balance
        2.
    """
    df = f.get_policy_list()
    opl = f.DOWNLOADS.open_recent("v4 - indexer")

    # Term Extension
    log = find_term_extension_transaction(df, opl)
    log.to_csv(f.DOWNLOADS / f"Daily Check - {date.today()} - 1.csv")


@app.command()
def generate_reported(
        period: Annotated[
            str,
            typer.Option(
                "--period",
                "-p",
                help="masterfile month to pull, like `2026.05`. Defaults to last month.",
            )
        ] = None
):
    """Generates the reported upload for Netsuite. NEED: the Masterfile in Production Account Current folder.
    """
    # the period lets us re-run a closed month; without it we stay on the current MASTER_FOLDER
    if period is None:
        master_folder_path = f.MASTER_FOLDER.path
        name_suffix = ""
    else:
        _year, _month = _convert_date_string_to_folder(period)
        master_folder_path = f.ACCOUNT_CURRENT / f"{_year:04d}-{_month:02d}"
        name_suffix = f"{_year:04d}-{_month:02d} - "
    console.print(f"[green]Reading masterfiles from[/green] {master_folder_path}")

    cyber = export_masterfile_reported(f, period=period)
    mpl = export_masterfile_reported(f, "mpl", period=period)

    cyber.to_csv(f / f"Reported Masterfile - Cyber - {name_suffix}{date.today()}.csv")
    mpl.to_csv(f / f"Reported Masterfile - MPL - {name_suffix}{date.today()}.csv")

    # itd master
    cyber.to_csv(f / f"Reported Masterfile - Cyber - {name_suffix}{date.today()}.csv")


@app.command()
def generate_arch_upload(limit: int = 8):
    """Generates the reported upload for Netsuite. NEED: Arch Policy Number email files in DOWNLOADS folder.
    """
    f.download_arch_number_upload(limit=limit)


############################
# AD-HOC
############################
@app.command()
def sre_policy_docs():
    file = f.DOWNLOADS.open_recent("SwissRe Doc Namer")
    swissre_doc_namer(file)


@app.command()
def add_sre_doc_file(
        use: Annotated[str, typer.Option("--use", "-u")]
):
    """creates the template file so you can fill it out with the information you need

    :param use: the document to use for the base Internal ID
    :return:
    """
    # Grabbing the File and Finding Internal ID
    required_columns = [
        "Internal ID",
        "Transaction Description",
        "Full Policy",
        "Coalition Policy Number",
        "Endorsement Number",
        "Transaction Type",
        "Policy UUID",
        "Endorsement UUID (endts only)",
    ]

    # Checking which columns are available
    df = f.DOWNLOADS.open_recent(use)
    if "Internal ID" not in df.columns:
        raise KeyError("Internal ID column not found, but is required.")
    columns = set(df.columns)  # get the available columns from whatever report you just pulled
    available = columns & set(required_columns)  # gives you what's available in the df

    # Check to see if we need anything from the Policy List
    need_from_pl = set(required_columns) - columns
    deliverable = df[list(available)].copy()
    if need_from_pl:
        pl = f.get_policy_list(set_index=True)
        deliverable = deliverable.set_index("Internal ID")

        for col in need_from_pl:
            deliverable[col] = pl[col]
        deliverable = deliverable.reset_index(drop=False)

    # Finally, align the columns in the order we expect
    deliverable["filepath"] = None  # user will need to fill this in
    deliverable = deliverable.rename(columns={"Full Policy": "Carrier Policy Number"})
    file_format = [
        "Internal ID",
        "Transaction Description",
        "filepath",
        "Carrier Policy Number",
        "Coalition Policy Number",
        "Endorsement Number",
        "Transaction Type",
        "Policy UUID",
        "Endorsement UUID (endts only)"
    ]
    deliverable = deliverable[file_format].copy()
    filename = f"SwissRe Doc Namer File - {date.today()}.xlsx"
    deliverable.to_excel(f.DOWNLOADS / filename, index=False)


@app.command()
def get_itd(
        carrier: str,
        segment: Annotated[
            str,
            typer.Option(
                "--segment",
                "-s",
                help="handles nested folder like `Lloyds/ER`",
                case_sensitive=True
            )
        ] = None
):
    """uses find and combine to get the itd from the desktop folders"""
    if carrier == "master":
        df1 = f.get_master_log(tab="master")
        df1.to_csv(f.DOWNLOADS / f"Master - ITD - {date.today()}.csv")
        return

    elif carrier == "antares sho":
        path = f.DESKTOP / f"Antares Looker"
        df = Folder(path).find_and_combine(recurse=True)
        df.to_csv(path / f"Antares (Sho Copy) - ITD - {date.today()}.csv")
        return

    else:
        path = f.DESKTOP / str(carrier).capitalize()
        filename = f"ITD - ran {date.today()} - {carrier}.csv"

        if segment:
            path = path / segment
            filename = f"ITD - ran {date.today()} - {carrier} - {segment}.csv"

        files = Folder(path).find_and_combine(recurse=True)
        files.to_csv(path / filename)


@app.command()
def get_not_reported():
    df = current_reported(f.get_policy_list())
    folder = Folder(f.DESKTOP / "SwissRe/2023")
    itd_df = folder.open("ITD - ran 2025-10-16 - SwissRe - 2023.csv")

    df = compare_to_itd(df, itd_df)
    df.to_excel(f.DOWNLOADS / f"SwissRe Non-Reported - With ITD Info - {date.today()}.xlsx")
