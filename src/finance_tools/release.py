"""Build the analyst release of PipeUI: one zip, double-click ``PipeUI.command``, nothing to pre-install.

The dev checkout installs pipeui from ``../pipeui`` (editable) and dirlin from GitHub. Analysts
have neither the sibling repo nor, often, ``git``. So the release vendors both as wheels under
``vendor/``, rewrites ``[tool.uv.sources]`` to point at them, and re-locks. It also bundles the
builder's PipeUI setup (sources, joins and reports, no data) as ``setup/pipeui-setup.json``.
The launcher imports that file into a new analyst's database on first run.

Kept free of ``finance_tools.cli`` imports: the launcher runs ``python -m finance_tools.release
import-setup`` and must work without Google Drive or ``finance_tools.config.json``.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

RELEASE_NAME = "PipeUI"
SETUP_FILE = "setup/pipeui-setup.json"
VERSION_FILE = "VERSION.txt"
VENDORED = ("pipeui", "dirlin")

# Repo paths (relative, posix) never shipped. Machine-specific config, local databases and
# dev-only files; the launcher writes fresh configs on the analyst's Mac.
EXCLUDED = (
    "tests/*",
    "wiki/*",
    "scratch.py",
    "local.py",
    "pipeui.config.json",
    "finance_tools.config.json",
    "pipeui.db",
    "pipeui.db.*",
    "*.bak",
    ".venv/*",
    "dist/*",
    "*.egg-info/*",
    ".idea/*",
    ".vscode/*",
)


class ReleaseError(RuntimeError):
    """The release can't be built; the message says what to fix."""


@dataclass(frozen=True)
class GitState:
    branch: str
    sha: str
    dirty: bool

    def describe(self) -> str:
        return f"{self.branch} @ {self.sha[:8]}{' (uncommitted changes)' if self.dirty else ''}"


def is_shipped(rel_path: str) -> bool:
    """Whether a repo-relative path goes in the release."""
    return not any(fnmatch.fnmatch(rel_path, pattern) for pattern in EXCLUDED)


def _run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise ReleaseError(f"`{' '.join(cmd)}` failed:\n{result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def git_state(repo: Path) -> GitState:
    return GitState(
        branch=_run(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo).strip(),
        sha=_run(["git", "rev-parse", "HEAD"], repo).strip(),
        dirty=bool(_run(["git", "status", "--porcelain"], repo).strip()),
    )


def release_files(repo: Path) -> list[str]:
    """Tracked plus untracked-but-not-ignored files that ship, as repo-relative posix paths."""
    listed = _run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], repo).splitlines()
    return sorted(p for p in set(listed) if is_shipped(p) and (repo / p).is_file())


def locked_git_source(lock_text: str, package: str) -> tuple[str, str]:
    """``(repo_url, commit)`` of a git-sourced package in ``uv.lock``."""
    for pkg in tomllib.loads(lock_text).get("package", []):
        if pkg.get("name") == package and "git" in pkg.get("source", {}):
            url, _, commit = pkg["source"]["git"].partition("#")
            return url.split("?", 1)[0], commit
    raise ReleaseError(f"uv.lock has no git source for {package!r}.")


def vendor_sources(pyproject_text: str, wheels: dict[str, str]) -> str:
    """``pyproject.toml`` with each ``[tool.uv.sources]`` entry in ``wheels`` pointing at its wheel."""
    lines = pyproject_text.splitlines(keepends=True)
    in_sources, seen = False, set()
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("["):
            in_sources = stripped == "[tool.uv.sources]"
            continue
        match = re.match(r"([A-Za-z0-9_.-]+)\s*=", stripped)
        if in_sources and match and match.group(1) in wheels:
            name = match.group(1)
            lines[i] = f'{name} = {{ path = "{wheels[name]}" }}\n'
            seen.add(name)
    missing = set(wheels) - seen
    if missing:
        raise ReleaseError(f"pyproject.toml [tool.uv.sources] has no entry for {sorted(missing)}.")
    return "".join(lines)


def build_wheel(project_dir: Path, out_dir: Path) -> Path:
    before = set(out_dir.glob("*.whl"))
    _run(["uv", "build", "--wheel", "--quiet", "--out-dir", str(out_dir), str(project_dir)])
    built = set(out_dir.glob("*.whl")) - before
    if len(built) != 1:
        raise ReleaseError(f"Expected one wheel from {project_dir}, got {sorted(p.name for p in built)}.")
    return built.pop()


def export_setup(url: str, db_path: Path) -> dict:
    """Every source, join and report in the builder's PipeUI, as a validated setup file.

    Asks the running PipeUI when there is one (DuckDB won't share an open database), else
    reads ``db_path`` read-only.
    """
    import requests

    try:
        response = requests.post(f"{url}/setup/export", json={"everything": True}, timeout=60)
        response.raise_for_status()
        setup = response.json()
    except requests.ConnectionError:
        if not db_path.is_file():
            raise ReleaseError(f"PipeUI isn't running at {url} and {db_path} doesn't exist.")
        import duckdb
        from pipeui.backend.domain.setup.export import export_setup as _export

        conn = duckdb.connect(str(db_path), read_only=True)
        try:
            setup = json.loads(json.dumps(_export(conn, everything=True), default=str))
        finally:
            conn.close()

    from pipeui.backend.domain.setup.format import SetupFileError, validate_setup

    try:
        validate_setup(setup)
    except SetupFileError as exc:
        raise ReleaseError("The exported setup doesn't validate: " + " ".join(exc.problems)) from None
    return setup


def build_release(repo: Path, pipeui_dir: Path, out_dir: Path, url: str, db_path: Path,
                  allow_dirty: bool = False, log=print) -> Path:
    """Build ``out_dir/PipeUI-<date>.zip``; returns its path."""
    repo, pipeui_dir, out_dir = repo.resolve(), pipeui_dir.expanduser().resolve(), out_dir.resolve()
    ft_state, pu_state = git_state(repo), git_state(pipeui_dir)
    log(f"finance-tools: {ft_state.describe()}")
    log(f"pipeui:        {pu_state.describe()}")
    dirty = [name for name, st in (("finance-tools", ft_state), ("pipeui", pu_state)) if st.dirty]
    if dirty and not allow_dirty:
        raise ReleaseError(f"{' and '.join(dirty)} has uncommitted changes. Commit them first "
                           f"(or pass --allow-dirty to ship the working tree as-is).")

    stage = out_dir / RELEASE_NAME
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    files = release_files(repo)
    for rel in files:
        dest = stage / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / rel, dest)  # copy2 keeps PipeUI.command's execute bit
    log(f"Copied {len(files)} files.")

    vendor = stage / "vendor"
    vendor.mkdir()
    wheels = {"pipeui": build_wheel(pipeui_dir, vendor)}
    dirlin_url, dirlin_commit = locked_git_source((repo / "uv.lock").read_text(), "dirlin")
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "dirlin"
        _run(["git", "clone", "--quiet", dirlin_url, str(checkout)])
        _run(["git", "checkout", "--quiet", dirlin_commit], checkout)
        wheels["dirlin"] = build_wheel(checkout, vendor)
    log("Vendored " + ", ".join(w.name for w in wheels.values()))

    pyproject = stage / "pyproject.toml"
    pyproject.write_text(vendor_sources(
        pyproject.read_text(), {name: f"vendor/{w.name}" for name, w in wheels.items()}))
    _run(["uv", "lock", "--quiet"], stage)
    lock = (stage / "uv.lock").read_text()
    if "../pipeui" in lock or "git+" in lock or 'git = "' in lock:
        raise ReleaseError("The release uv.lock still references ../pipeui or a git source.")

    setup = export_setup(url, db_path)
    (stage / SETUP_FILE).parent.mkdir(parents=True, exist_ok=True)
    (stage / SETUP_FILE).write_text(json.dumps(setup, indent=2))
    log(f"Bundled setup: {len(setup['sources'])} sources, {len(setup['reports'])} reports.")

    today = dt.date.today().isoformat()
    release_id = f"{today}-{ft_state.sha[:8]}-{pu_state.sha[:8]}{'-dirty' if dirty else ''}"
    (stage / VERSION_FILE).write_text(
        f"{release_id}\n"
        f"built {dt.datetime.now().isoformat(timespec='seconds')}\n"
        f"finance-tools {ft_state.describe()}\n"
        f"pipeui {pu_state.describe()}\n"
    )

    zip_path = out_dir / f"{RELEASE_NAME}-{today}.zip"
    zip_path.unlink(missing_ok=True)
    # ditto (not zip/shutil) keeps execute bits and is what Finder's Archive Utility expects.
    _run(["ditto", "-c", "-k", "--keepParent", str(stage), str(zip_path)])
    return zip_path


# ---------------------------------------------------------------------------------------------
# Launcher side: import the bundled setup into the analyst's running PipeUI
# ---------------------------------------------------------------------------------------------
def import_setup(url: str, setup_path: Path, release_id: str, marker: Path) -> int:
    """Import ``setup_path`` once per release; prints a summary. Returns a process exit code.

    Default choices: anything new is created, anything the analyst already has is kept
    (pipeui's non-destructive default), so their own edits are never overwritten.
    """
    import requests

    if marker.is_file() and marker.read_text().strip() == release_id:
        return 0
    setup = json.loads(setup_path.read_text())
    try:
        response = requests.post(f"{url}/setup/import", json={"setup": setup, "choices": {}}, timeout=300)
        body = response.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"Could not import the PipeUI setup: {exc}")
        return 1
    if not body.get("ok"):
        print("Could not import the PipeUI setup:")
        for problem in body.get("errors") or [body.get("detail") or response.text]:
            print(f"  - {problem}")
        return 1

    def count(key: str) -> int:
        value = body.get(key) or []
        return len(value) if isinstance(value, (list, dict)) else int(value)

    print(f"Imported the PipeUI setup: {count('created')} created, {count('replaced')} replaced, "
          f"{count('kept')} already here (kept).")
    for note in body.get("notes") or []:
        print(f"  note: {note}")
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(release_id + "\n")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 5 and argv[0] == "import-setup":
        _, url, setup_path, release_id, marker = argv
        return import_setup(url, Path(setup_path), release_id, Path(marker).expanduser())
    print("usage: python -m finance_tools.release import-setup URL SETUP_JSON RELEASE_ID MARKER")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
