"""Runs the checks over a Day folder and renders the HTML report."""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment

from finance_tools.bdx_checks.checks import CHECKS, DEFAULT_TOLERANCE, FAIL, NA, REVIEW, CheckResult, master_lookup, tax_ties_to_master
from finance_tools.bdx_checks import master as M
from finance_tools.bdx_checks import splits as S
from finance_tools.bdx_checks.files import day_files, day_folder, read_file
from finance_tools.pipeui_functions.allianz_intl.transforms import _num


@dataclass
class FileReport:
    path: Path
    name: str
    """the path under the Day folder"""
    rows: int = 0
    premium: float | None = None
    """the carrier's share of premium (``master.premium_column``), as the Masterfile tie-out sums it"""
    premium_column: str | None = None
    totals_rows: int = 0
    """rows with no Internal ID (a totals line under the data), left out of the count and premium"""
    results: list[CheckResult] = field(default_factory=list)
    error: str | None = None
    ids: frozenset[str] = frozenset()
    """the file's Internal IDs, to say which lines a tie-out that's off is missing"""

    @property
    def failed(self) -> bool:
        return self.error is not None or any(r.status == FAIL for r in self.results)


@dataclass
class Report:
    month: str
    day: str
    folder: Path
    files: list[FileReport]
    run_at: datetime.datetime
    master: M.MasterTie
    tolerance: float = DEFAULT_TOLERANCE


@dataclass
class Cache:
    """What a recheck (``bdx-checks --serve``) reuses: the Masterfile read, and each file's results,
    by path + modified time + size (and the Masterfile's, for the checks that tie to it)."""
    master: dict = field(default_factory=dict)
    files: dict = field(default_factory=dict)
    reads: int = 0
    """files actually read (for tests and the recheck note)"""


def _signature(path: Path) -> tuple:
    stat = path.stat()
    return (str(path), stat.st_mtime_ns, stat.st_size)


def _read_master(master_path: Path | None, cache: Cache | None):
    """``(note, sheet, labels, lookup)`` for the Masterfile, from the cache when it hasn't changed."""
    if master_path is None:
        return "No Masterfile-Cyber-*.xlsx in the month's folder: the Master side isn't computed", None, [], None
    key = _signature(master_path) if master_path.exists() else (str(master_path),)
    if cache is not None and key in cache.master:
        return cache.master[key]
    try:
        sheet = S.read_master(master_path)
        found = (None, sheet, M.tie_out_labels(master_path), master_lookup(sheet))
    except Exception as error:  # an unreadable Masterfile is reported, not fatal
        found = (f"Couldn't read the Masterfile: {type(error).__name__}: {error}", None, [], None)
    if cache is not None:
        cache.master = {key: found}
    return found


def check_file(path: Path, name: str, tolerance: float, lookup) -> FileReport:
    """One file of the Day: its lines, premium and every check's results."""
    entry = FileReport(path, name)
    try:
        df = read_file(path)
        entry.rows = len(df)
        data = df[df["Internal ID"].notna()] if "Internal ID" in df.columns else df
        entry.totals_rows = len(df) - len(data)
        entry.ids = frozenset(data["Internal ID"].map(S.id_text)) if "Internal ID" in data.columns else frozenset()
        entry.premium_column = M.premium_column(df)
        if entry.premium_column is not None:
            entry.premium = round(float(_num(data[entry.premium_column]).fillna(0).sum()), 2)
        for check in CHECKS:
            entry.results += check(df, entry.name, tolerance)
        to_master = tax_ties_to_master(df, entry.name, tolerance, lookup)
        if any(r.status != NA for r in to_master):  # the Master tie replaces "no total column to tie to"
            entry.results = [r for r in entry.results if not (r.status == NA and r.check == to_master[0].check
                                                              or r.summary.startswith("no total column"))]
        entry.results += to_master
    except Exception as error:  # a file that can't be read is reported, not fatal
        entry.error = f"{type(error).__name__}: {error}"
        if path.suffix.lower() == ".xlsx":
            entry.error += " (still open or half-saved in Excel? It's rechecked on the next save.)"
    return entry


def run(account_current: Path, month: str, day: int | str, tolerance: float = DEFAULT_TOLERANCE,
        master: Path | None = None, cache: Cache | None = None) -> Report:
    """Runs every check on every file of the Day, then compares the files with the Master side
    computed from the month's Cyber Masterfile (``master``, default the one in ``<month>/``).
    With a ``cache`` (``--serve``), only the files and Masterfile that changed are read again."""
    folder = day_folder(account_current, month, day)
    master_path = Path(master) if master else M.master_file(account_current, month)
    note, sheet, labels, lookup = _read_master(master_path, cache)
    master_key = _signature(master_path) if master_path is not None and master_path.exists() else None
    files, kept = [], {}
    for path in day_files(account_current, month, day):
        key = (_signature(path), master_key, tolerance)
        entry = cache.files.get(key) if cache is not None else None
        if entry is None:
            entry = check_file(path, str(path.relative_to(folder)), tolerance, lookup)
            if cache is not None:
                cache.reads += 1
        kept[key] = entry
        files.append(entry)
    if cache is not None:
        cache.files = kept
    sent = [M.SentFile(f.name, f.rows - f.totals_rows, f.premium, f.premium_column,
                       f"{f.totals_rows} row{'s' if f.totals_rows > 1 else ''} without an Internal ID left out"
                       if f.totals_rows else "", f.ids)
            for f in files if not f.error]
    tie = M.tie_out(sent, sheet, int(day), tolerance, master_path, labels)
    tie.note = note
    return Report(month, str(day), folder, files, datetime.datetime.now(), tie, tolerance)


def folder_signature(account_current: Path, month: str, day: int | str, master: Path | None = None) -> tuple:
    """Changes when a file of the Day (or the Masterfile) is saved, added or removed."""
    paths = list(day_files(account_current, month, day))
    master_path = Path(master) if master else M.master_file(account_current, month)
    if master_path is not None and master_path.exists():
        paths.append(master_path)
    return tuple(_signature(p) for p in paths if p.exists())


# --- Report cards: one per report (carrier family), for the overview and the drill-down -------------

FIX, FILL, MOVE, READY, NOT_APPLICABLE = "fix", "fill", "move", "ready", "n/a"
CARD_STATUS_TEXT = {FIX: "Fix", FILL: "Fill in by hand", MOVE: "Move to NA/", READY: "Ready", NOT_APPLICABLE: "N/A"}
PALETTE = ("#3b6fb6", "#2a8c82", "#7b5ea7", "#4a6274", "#1f7a99", "#8e5572", "#5a7d2a", "#6a4c93", "#3d5a80",
           "#7a6a4f")
"""Report colours: muted and away from the status colours (red / amber / green), alternating down the page."""


@dataclass
class Todo:
    level: str
    """fix / fill / move"""
    text: str


@dataclass
class ReportCard:
    name: str
    slug: str
    colour: str
    deliverables: list = field(default_factory=list)
    tie_rows: list = field(default_factory=list)
    files: list = field(default_factory=list)
    other_files: list = field(default_factory=list)
    todos: list[Todo] = field(default_factory=list)

    @property
    def status(self) -> str:
        levels = {t.level for t in self.todos}
        for level in (FIX, FILL, MOVE):
            if level in levels:
                return level
        if self.deliverables and all(d.status.startswith("N/A") for d in self.deliverables) and not self.other_files:
            return NOT_APPLICABLE
        return READY

    @property
    def needs_attention(self) -> bool:
        return self.status in (FIX, FILL, MOVE)

    def _sum(self, attribute: str):
        values = [getattr(r, attribute) for r in self.tie_rows if getattr(r, attribute) is not None]
        return sum(values) if values else None

    @property
    def ac_count(self):
        return self._sum("ac_count")

    @property
    def ac_premium(self):
        return self._sum("ac_premium")

    @property
    def master_count(self):
        return self._sum("master_count")

    @property
    def master_premium(self):
        return self._sum("master_premium")

    @property
    def variance(self):
        if self.master_premium is None or self.ac_premium is None:
            return None
        return round(self.master_premium - self.ac_premium, 2)

    @property
    def sent_files(self) -> int:
        return sum(1 for f in self.files if not M.SentFile(f.name, 0, None).in_na)

    @property
    def counts(self) -> dict[str, int]:
        return {level: sum(t.level == level for t in self.todos) for level in (FIX, FILL, MOVE)}


def report_name(group: str) -> str:
    """The report a split group belongs to: Allianz UK's Primary / Excess and Australia's two formats
    are one report each."""
    name = re.sub(r" - (Primary|Excess)$", "", group)
    name = re.sub(r"^Allianz - AUSTRALIA UK$", "Allianz - AUSTRALIA", name)
    return name.replace("AUSTRALIA", "Australia")


OTHER = "Other files"


def _file_group(name: str) -> str:
    splits, _ = S.splits_for(name)
    return report_name(splits[0].group) if splits else OTHER


def _short(name: str) -> str:
    return Path(name).name


def build_cards(report: Report) -> list[ReportCard]:
    """One card per report, in the Tie-Out tab's order, with what to do first in each."""
    t = report.master
    by_label = {M.normalise(s.tie_label): report_name(s.group) for s in S.SPLITS}
    order: list[str] = []
    cards: dict[str, ReportCard] = {}

    def card(name: str) -> ReportCard:
        if name not in cards:
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            cards[name] = ReportCard(name, slug, "")
            order.append(name)
        return cards[name]

    for row in t.tie_rows:
        card(by_label.get(M.normalise(row.label), _file_group(row.files[0]) if row.files else OTHER)).tie_rows.append(row)
    for d in t.deliverables:
        card(report_name(d.split.group)).deliverables.append(d)
    for f in report.files:
        card(_file_group(f.name)).files.append(f)
    for f in t.other_files:
        card(_file_group(f.name)).other_files.append(f)

    for c in cards.values():
        for d in c.deliverables:
            if d.status in M.PROBLEMS:
                c.todos.append(Todo(FIX, f"{d.split.key}: {d.status.lower()}"))
            elif d.status in M.NEEDS_MOVE:
                c.todos.append(Todo(MOVE, f"{d.split.key}: no transactions, move the file to NA/ and log N/A"))
        for row in c.tie_rows:
            if row.status in (M.OFF, M.NO_FILE):
                lines = f", {row.count_variance:+,} lines" if row.count_variance else ""
                variance = f" by {row.variance:,.2f}" if row.variance is not None else ""
                c.todos.append(Todo(FIX, f"{row.label}: tie-out {row.status}{variance}{lines}"))
        for f in c.files:
            if f.error:
                c.todos.append(Todo(FIX, f"{_short(f.name)}: can't read it"))
            for r in f.results:
                if r.status == FAIL:
                    c.todos.append(Todo(FIX, f"{_short(f.name)}: {r.check}, {r.off} row{'s' if r.off != 1 else ''} off"))
                elif r.status == REVIEW:
                    c.todos.append(Todo(FILL, f"{_short(f.name)}: {r.check}, {r.off} line{'s' if r.off != 1 else ''}"))
    result = [cards[name] for name in order]
    for i, c in enumerate(result):
        c.colour = PALETTE[i % len(PALETTE)]
    return result


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BDX Checks - {{ r.month }} - Day {{ r.day }}</title>
<style>
 :root { --fix: #c62828; --fix-bg: #fdecea; --fill: #9a6700; --fill-bg: #fff4cc; --move: #a15c00; --move-bg: #ffecd6;
   --ok: #1a7f37; --ok-bg: #e6f4ea; --na: #6e7781; --na-bg: #f0f1f3; --line: #e3e5e8; --muted: #6e7781; }
 * { box-sizing: border-box; }
 body { font: 14px/1.45 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; margin: 0; color: #1d1d1f; background: #f6f7f9; }
 main { max-width: 1320px; margin: 0 auto; padding: 0 1.5rem 3rem; }
 header.bar { position: sticky; top: 0; z-index: 5; background: #fff; border-bottom: 1px solid var(--line);
   padding: .7rem 1.5rem; display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; }
 header.bar h1 { font-size: 1.15rem; margin: 0; }
 header.bar .meta { color: var(--muted); font-size: .85rem; }
 header.bar .controls { margin-left: auto; display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; font-size: .85rem; }
 button { font: inherit; font-size: .85rem; border: 1px solid #cfd3d8; background: #fff; border-radius: 6px; padding: .25rem .6rem; cursor: pointer; }
 button:hover { background: #f0f2f5; } button.primary { background: #1d1d1f; color: #fff; border-color: #1d1d1f; }
 h2 { font-size: 1.05rem; margin: 2rem 0 .6rem; }
 .how { color: var(--muted); font-size: .85rem; margin: -.3rem 0 .7rem; max-width: 70rem; }
 .pill { display: inline-block; padding: .05rem .55rem; border-radius: 999px; font-size: .78rem; font-weight: 600; white-space: nowrap; }
 .pill.fix { background: var(--fix-bg); color: var(--fix); } .pill.fill { background: var(--fill-bg); color: var(--fill); }
 .pill.move { background: var(--move-bg); color: var(--move); } .pill.ready, .pill.pass { background: var(--ok-bg); color: var(--ok); }
 .pill.na, .pill.n\/a { background: var(--na-bg); color: var(--na); } .pill.review { background: var(--fill-bg); color: var(--fill); }
 .pill.big { font-size: .9rem; padding: .2rem .8rem; }
 .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr)); gap: .8rem; margin: 1.2rem 0 .4rem; }
 .tile { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: .7rem 1rem; text-decoration: none; color: inherit; border-top: 4px solid var(--na); }
 .tile b { display: block; font-size: 1.6rem; line-height: 1.2; } .tile span { color: var(--muted); font-size: .85rem; }
 .tile.fix { border-top-color: var(--fix); } .tile.fix b { color: var(--fix); }
 .tile.fill { border-top-color: var(--fill); } .tile.fill b { color: var(--fill); }
 .tile.move { border-top-color: var(--move); } .tile.move b { color: var(--move); }
 .tile.ready { border-top-color: var(--ok); } .tile.ready b { color: var(--ok); }
 .todo { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: .4rem 0; }
 .todo h3 { font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; margin: .6rem 1rem .2rem; }
 .todo h3.fix { color: var(--fix); } .todo h3.fill { color: var(--fill); } .todo h3.move { color: var(--move); }
 .todo ul { list-style: none; margin: 0; padding: 0; }
 .todo li { display: flex; gap: .6rem; align-items: baseline; padding: .25rem 1rem; }
 .todo li:hover { background: #f6f7f9; }
 .todo a.report { min-width: 11rem; font-weight: 600; text-decoration: none; color: var(--c); border-left: 4px solid var(--c); padding-left: .5rem; }
 .empty { color: var(--ok); padding: .6rem 1rem; }
 .card { background: #fff; border: 1px solid var(--line); border-left: 6px solid var(--c); border-radius: 10px; margin: .7rem 0; scroll-margin-top: 4.5rem; }
 .card > details > summary { list-style: none; cursor: pointer; padding: .65rem 1rem; display: flex; gap: .8rem; align-items: center; flex-wrap: wrap;
   background: color-mix(in srgb, var(--c) 8%, white); border-radius: 0 9px 9px 0; }
 .card > details[open] > summary { border-bottom: 1px solid var(--line); border-radius: 0 9px 0 0; }
 .card > details > summary::-webkit-details-marker { display: none; }
 .card > details > summary::before { content: "▸"; color: var(--c); font-size: .9rem; width: .8rem; }
 .card > details[open] > summary::before { content: "▾"; }
 .card .name { font-weight: 700; font-size: 1rem; color: var(--c); min-width: 12rem; }
 .card .facts { color: #444; font-size: .85rem; font-variant-numeric: tabular-nums; }
 .card .facts .sep { color: #c3c7cc; margin: 0 .35rem; }
 .card .counts { margin-left: auto; display: flex; gap: .3rem; }
 .card .body { padding: .2rem 1rem .8rem; }
 .card h4 { font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); margin: .9rem 0 .3rem; }
 table { border-collapse: collapse; width: 100%; background: #fff; }
 th, td { border-bottom: 1px solid var(--line); padding: .3rem .5rem; text-align: left; vertical-align: top; }
 th { background: #f5f6f8; font-weight: 600; font-size: .82rem; }
 td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
 td.file, .muted { color: var(--muted); } td.file { font-size: .82rem; }
 tr.fix td { background: #fff7f7; } tr.fill td, tr.review td { background: #fffbea; } tr.move td { background: #fff8ef; } tr.na td { color: var(--na); }
 details.rows { margin: .4rem 0 .2rem; border: 1px solid var(--line); border-radius: 8px; }
 details.rows > summary { cursor: pointer; padding: .35rem .7rem; font-size: .88rem; }
 details.rows > div { overflow-x: auto; padding: 0 .4rem .4rem; }
 .tieout td:first-child { border-left: 5px solid var(--c); }
 .hide-ok .card[data-attention="0"] { display: none; }
 .note { color: var(--fix); font-weight: 600; }
 footer { color: var(--muted); font-size: .8rem; margin-top: 2rem; }
 @media print { header.bar { position: static; } .controls { display: none; }
   details:not([open]) > *:not(summary) { display: block; } .card { break-inside: avoid; } }
</style></head>
<body>
<header class="bar">
 <h1>BDX Checks · {{ r.month }} · Day {{ r.day }}</h1>
 <span class="pill big {{ 'ready' if not todo_count else 'fix' if counts.fix else 'fill' }}">
  {{ 'Ready to send' if not todo_count else todo_count ~ (' thing' if todo_count == 1 else ' things') ~ ' to do' }}</span>
 <span class="meta">{% if t.path %}{{ t.path.name }} · {% endif %}checked {{ r.run_at.strftime("%H:%M:%S") }}{% if changed %} · rechecked: {{ changed|join(", ") }}{% endif %}</span>
 <div class="controls">
  <label><input type="checkbox" id="attention"> Needs attention only</label>
  <button type="button" id="expand">Expand all</button><button type="button" id="collapse">Collapse all</button>
  {% if live %}<label title="Recheck when a file in the Day folder is saved"><input type="checkbox" id="auto" checked> Auto-recheck</label>
  <button type="button" class="primary" id="recheck">Recheck</button>
  {% else %}<span class="muted" title="Run it with --serve to recheck from the page">Live recheck: <code>finance-tools bdx-checks --serve</code></span>{% endif %}
 </div>
</header>
<main>
{% if t.note %}<p class="note">{{ t.note }}</p>{% endif %}

<div class="tiles">
 <a class="tile {{ 'fix' if counts.fix else 'ready' }}" href="#todo"><b>{{ counts.fix }}</b><span>to fix</span></a>
 <a class="tile {{ 'fill' if counts.fill else 'ready' }}" href="#todo"><b>{{ counts.fill }}</b><span>to fill in by hand</span></a>
 <a class="tile {{ 'move' if counts.move else 'ready' }}" href="#todo"><b>{{ counts.move }}</b><span>to move to NA/</span></a>
 <a class="tile ready" href="#reports"><b>{{ ready }}<span> / {{ cards|length }}</span></b><span>reports ready</span></a>
</div>

<h2 id="todo">To do</h2>
<div class="todo">
{% if not todo_count %}<div class="empty">Nothing to do: every report ties and passes its checks.</div>{% endif %}
{% for level, title in (('fix', 'Fix'), ('fill', 'Fill in by hand'), ('move', 'Move to NA/ and log N/A')) %}
 {% set items = todos|selectattr('1.level', 'equalto', level)|list %}
 {% if items %}<h3 class="{{ level }}">{{ title }} · {{ items|length }}</h3><ul>
 {% for c, item in items %}<li style="--c: {{ c.colour }}"><a class="report" href="#{{ c.slug }}" data-open="{{ c.slug }}">{{ c.name }}</a><span>{{ item.text }}</span></li>{% endfor %}
 </ul>{% endif %}
{% endfor %}
</div>

<h2 id="reports">Reports</h2>
<div class="how">One card per report, in the Tie-Out tab's order. Cards that need something are open; click a header to open or close it.
 Master lines are computed from the Masterfile's Master sheet (the carrier's quota share &gt; 0 on its subsidiary; bound premium = Total Bound Premium × quota share).</div>
{% for c in cards %}
<section class="card" id="{{ c.slug }}" style="--c: {{ c.colour }}" data-attention="{{ 1 if c.needs_attention else 0 }}">
<details id="d-{{ c.slug }}" {{ 'open' if c.needs_attention else '' }}>
 <summary>
  <span class="name">{{ c.name }}</span>
  <span class="pill {{ c.status }}">{{ status_text[c.status] }}</span>
  <span class="facts">
   {{ c.sent_files }} file{{ '' if c.sent_files == 1 else 's' }}
   {% if c.ac_count is not none %}<span class="sep">|</span>AC {{ "{:,}".format(c.ac_count) }} lines · {{ "{:,.2f}".format(c.ac_premium) }}
   <span class="sep">|</span>Master {% if c.master_count is not none %}{{ "{:,}".format(c.master_count) }} lines · {{ "{:,.2f}".format(c.master_premium) }}{% else %}—{% endif %}
   {% if c.variance is not none %}<span class="sep">|</span>Variance {{ "{:,.2f}".format(c.variance) }}{% endif %}{% endif %}
  </span>
  <span class="counts">{% for level in ('fix', 'fill', 'move') %}{% if c.counts[level] %}<span class="pill {{ level }}">{{ c.counts[level] }} {{ status_text[level]|lower }}</span>{% endif %}{% endfor %}</span>
 </summary>
 <div class="body">
 {% if c.todos %}<h4>To do</h4><ul>{% for item in c.todos %}<li><span class="pill {{ item.level }}">{{ status_text[item.level] }}</span> {{ item.text }}</li>{% endfor %}</ul>{% endif %}

 {% if c.tie_rows %}<h4>Tie-out</h4>
 <table><thead><tr><th>Tie-Out row</th><th class="num">AC lines</th><th class="num">AC premium</th><th class="num">Master lines</th><th class="num">Master premium</th><th class="num">Variance</th><th>Status</th></tr></thead><tbody>
 {% for row in c.tie_rows %}{% set bad = row.status in ('off', 'no file') %}
  <tr class="{{ 'fix' if bad else '' }}"><td>{{ row.label }}{% if not row.on_tie_out %} <span class="muted">(no Tie-Out row)</span>{% endif %}</td>
  <td class="num">{{ "{:,}".format(row.ac_count) }}</td><td class="num">{{ "{:,.2f}".format(row.ac_premium) }}</td>
  <td class="num">{{ "{:,}".format(row.master_count) if row.master_count is not none else "—" }}</td>
  <td class="num">{{ "{:,.2f}".format(row.master_premium) if row.master_premium is not none else "—" }}</td>
  <td class="num">{{ "{:,.2f}".format(row.variance) if row.variance is not none else "" }}</td>
  <td><span class="pill {{ 'fix' if bad else 'pass' }}">{{ row.status }}</span>{% if row.count_variance %} <span class="{{ 'note' if bad else 'muted' }}">{{ "{:+,}".format(row.count_variance) }} lines</span>{% endif %}
   {% if row.note %}<div class="muted">{{ row.note }}</div>{% endif %}</td></tr>
 {% endfor %}</tbody></table>{% endif %}

 {% if c.deliverables or c.other_files %}<h4>Files</h4>
 <table><thead><tr><th>Deliverable</th><th>What to do</th><th class="num">File lines</th><th class="num">Master lines</th><th>File</th></tr></thead><tbody>
 {% for d in c.deliverables %}
  {% set kind = 'move' if d.status in needs_move else ('fix' if d.status in problems else ('na' if d.status.startswith('N/A') else '')) %}
  <tr class="{{ kind }}"><td>{{ d.split.key }}</td><td><span class="pill {{ kind or 'pass' }}">{{ d.status }}</span></td>
  <td class="num">{{ "{:,}".format(d.file_count) if d.files else "—" }}</td>
  <td class="num">{{ "{:,}".format(d.master_count) if d.master_count is not none else "—" }}</td>
  <td class="file">{% if d.unsplit_file %}{{ d.unsplit_file }}{% else %}{{ d.files|map(attribute='name')|join(", ") }}{% endif %}</td></tr>
 {% endfor %}
 {% for f in c.other_files %}
  <tr class="{{ 'na' if f.in_na else '' }}"><td class="muted">—</td><td><span class="pill na">not computed from the Master{{ ": in NA/" if f.in_na else (": 0 lines, N/A?" if not f.count else "") }}</span></td>
  <td class="num">{{ "{:,}".format(f.count) }}</td><td class="num">—</td><td class="file">{{ f.name }}</td></tr>
 {% endfor %}</tbody></table>{% endif %}

 {% set issues = [] %}{% set passed = [] %}
 {% for f in c.files %}{% if f.error %}{% if issues.append((f, none)) %}{% endif %}{% endif %}
  {% for x in f.results if x.summary != 'no tax fields' %}{% if x.status in ('fail', 'review') %}{% if issues.append((f, x)) %}{% endif %}{% else %}{% if passed.append((f, x)) %}{% endif %}{% endif %}{% endfor %}
 {% endfor %}
 {% if issues or passed %}<h4>Checks</h4>{% endif %}
 {% if issues %}<table><thead><tr><th>File</th><th>Check</th><th>Status</th><th>Result</th></tr></thead><tbody>
 {% for f, x in issues %}
  {% if x is none %}<tr class="fix"><td class="file">{{ f.name }}</td><td>read</td><td><span class="pill fix">error</span></td><td>{{ f.error }}</td></tr>
  {% else %}<tr class="{{ 'fix' if x.status == 'fail' else 'fill' }}"><td class="file">{{ f.name }}</td><td>{{ x.check }}</td>
  <td><span class="pill {{ 'fix' if x.status == 'fail' else 'fill' }}">{{ 'to fill' if x.status == 'review' else x.status }}</span></td><td>{{ x.summary }}</td></tr>{% endif %}
 {% endfor %}</tbody></table>{% endif %}
 {% if passed %}<details class="rows" id="p-{{ c.slug }}"><summary><span class="pill pass">{{ passed|length }} passed</span> checks with nothing to do</summary>
 <div><table><thead><tr><th>File</th><th>Check</th><th>Status</th><th>Result</th></tr></thead><tbody>
 {% for f, x in passed %}<tr><td class="file">{{ f.name }}</td><td>{{ x.check }}</td>
  <td><span class="pill {{ 'pass' if x.status == 'pass' else 'na' }}">{{ x.status }}</span></td><td>{{ x.summary }}</td></tr>{% endfor %}
 </tbody></table></div></details>{% endif %}
 {% for f in c.files %}{% set fi = loop.index %}{% for x in f.results if x.status in ('fail', 'review') and x.rows is not none and x.rows|length %}
 <details class="rows" id="r-{{ c.slug }}-{{ fi }}-{{ loop.index }}" open>
  <summary><span class="pill {{ 'fix' if x.status == 'fail' else 'fill' }}">{{ x.off }} line{{ '' if x.off == 1 else 's' }}</span> {{ x.check }} · <span class="muted">{{ f.name }}</span></summary>
    <div><table><thead><tr>{% for col in x.rows.columns %}<th{% if x.rows[col].dtype.kind == 'f' %} class="num"{% endif %}>{{ col }}</th>{% endfor %}</tr></thead><tbody>
  {% for row in x.rows.itertuples(index=False) %}<tr>{% for v in row %}
   {% if v is float and v == v %}<td class="num">{{ "{:,.2f}".format(v) }}</td>{% else %}<td>{{ '' if v is none or v != v else v }}</td>{% endif %}
  {% endfor %}</tr>{% endfor %}</tbody></table></div>
 </details>
 {% endfor %}{% endfor %}
 </div>
</details>
</section>
{% endfor %}

<h2 id="tieout">Tie-Out tab entry</h2>
<div class="how">The Tie-Out tab's rows, order and column names, ready to type in. Variance = Master − AC, as the tab's formula.
 The coloured band matches each report's card.</div>
<table class="tieout"><thead><tr><th>Carrier</th><th class="num">AC - Bound Premium</th><th class="num">AC - Count</th>
 <th class="num">Master - Bound Premium</th><th class="num">Master - Count</th><th class="num">Variance</th><th>Status</th></tr></thead><tbody>
{% for c, row in tie_entry %}{% set bad = row.status in ('off', 'no file') %}
 <tr class="{{ 'fix' if bad else '' }}" style="--c: {{ c.colour }}">
 <td>{{ row.label }}{% if not row.on_tie_out %} <span class="muted">(no Tie-Out row)</span>{% endif %}</td>
 <td class="num">{{ "{:,.2f}".format(row.ac_premium) }}</td><td class="num">{{ "{:,}".format(row.ac_count) }}</td>
 <td class="num">{{ "{:,.2f}".format(row.master_premium) if row.master_premium is not none else "—" }}</td>
 <td class="num">{{ "{:,}".format(row.master_count) if row.master_count is not none else "—" }}</td>
 <td class="num">{{ "{:,.2f}".format(row.variance) if row.variance is not none else "" }}</td>
 <td><span class="pill {{ 'fix' if bad else 'pass' }}">{{ row.status }}</span></td></tr>
{% endfor %}</tbody></table>
<div class="muted" style="margin-top:.4rem">Not computed yet (enter from the Calculation tab): {{ not_computed|join(", ") }}.</div>
<footer>{{ r.folder }} · {{ r.files|length }} files · tolerance {{ "{:.2f}".format(tolerance) }} · run {{ r.run_at.strftime("%Y-%m-%d %H:%M:%S") }}</footer>
</main>
<script>
(() => {
  const live = {{ 'true' if live else 'false' }}, version = {{ version|tojson }};
  const key = "bdx-checks-{{ r.month }}-{{ r.day }}";
  const all = () => [...document.querySelectorAll("details[id]")];
  const save = () => sessionStorage.setItem(key, JSON.stringify({
    open: all().filter(d => d.open).map(d => d.id), scroll: window.scrollY,
    attention: document.getElementById("attention").checked,
    auto: live ? document.getElementById("auto").checked : true }));
  try {
    const state = JSON.parse(sessionStorage.getItem(key) || "null");
    if (state) {
      all().forEach(d => { d.open = state.open.includes(d.id); });
      document.getElementById("attention").checked = state.attention;
      if (live) document.getElementById("auto").checked = state.auto;
      window.scrollTo(0, state.scroll);
    }
  } catch (e) {}
  const attention = document.getElementById("attention");
  const applyAttention = () => document.body.classList.toggle("hide-ok", attention.checked);
  attention.addEventListener("change", () => { applyAttention(); save(); }); applyAttention();
  document.getElementById("expand").onclick = () => { all().forEach(d => d.open = true); save(); };
  document.getElementById("collapse").onclick = () => { all().forEach(d => d.open = false); save(); };
  document.querySelectorAll("a[data-open]").forEach(a => a.addEventListener("click", () => {
    const d = document.getElementById("d-" + a.dataset.open); if (d) d.open = true; }));
  all().forEach(d => d.addEventListener("toggle", save));
  window.addEventListener("beforeunload", save);
  if (!live) return;
  document.getElementById("recheck").onclick = () => { save(); location.href = "/recheck"; };
  setInterval(async () => {
    if (!document.getElementById("auto").checked) return;
    try { const r = await fetch("/version", {cache: "no-store"}); const j = await r.json();
      if (j.version !== version) { save(); location.reload(); } } catch (e) {}
  }, 4000);
})();
</script>
</body></html>
"""


def render_html(report: Report, live: bool = False, version: str = "", changed: list[str] | None = None) -> str:
    """The page: overview (to-do list, one card per report) first, drill-down inside each card.
    ``live`` (``--serve``) adds the Recheck button and the auto-recheck poll of ``/version``."""
    cards = build_cards(report)
    todos = [(c, item) for level in (FIX, FILL, MOVE) for c in cards for item in c.todos if item.level == level]
    counts = {level: sum(item.level == level for _, item in todos) for level in (FIX, FILL, MOVE)}
    tie_entry = [(c, row) for row in report.master.tie_rows for c in cards if row in c.tie_rows]
    return Environment(autoescape=True).from_string(TEMPLATE).render(
        r=report, t=report.master, cards=cards, todos=todos, counts=counts, todo_count=len(todos),
        ready=sum(c.status in (READY, NOT_APPLICABLE) for c in cards), status_text=CARD_STATUS_TEXT,
        tie_entry=tie_entry, tolerance=report.tolerance, needs_move=M.NEEDS_MOVE, problems=M.PROBLEMS,
        not_computed=S.NOT_COMPUTED, live=live, version=version, changed=changed or [])
