"""The analyst release builder's pure helpers (finance_tools.release)."""
import json

import pytest

from finance_tools.release import (
    ReleaseError,
    import_setup,
    is_shipped,
    locked_git_source,
    vendor_sources,
)

PYPROJECT = """\
[project]
name = "finance-tools"
dependencies = ["dirlin", "pipeui"]

[tool.uv.sources]
dirlin = { git = "https://github.com/shotmendoza/directory-handler", rev = "retro" }
pipeui = { path = "../pipeui", editable = true }

[tool.other]
pipeui = "untouched"
"""


def test_vendor_sources_points_both_at_wheels():
    out = vendor_sources(PYPROJECT, {"pipeui": "vendor/pipeui-0.1.0-py3-none-any.whl",
                                     "dirlin": "vendor/dirlin-0.4.4-py3-none-any.whl"})
    assert 'pipeui = { path = "vendor/pipeui-0.1.0-py3-none-any.whl" }' in out
    assert 'dirlin = { path = "vendor/dirlin-0.4.4-py3-none-any.whl" }' in out
    assert "../pipeui" not in out and "git =" not in out
    assert 'pipeui = "untouched"' in out  # only [tool.uv.sources] is rewritten


def test_vendor_sources_missing_entry_is_an_error():
    with pytest.raises(ReleaseError, match="nope"):
        vendor_sources(PYPROJECT, {"nope": "vendor/x.whl"})


@pytest.mark.parametrize("path", [
    "pipeui.config.json", "finance_tools.config.json", "pipeui.db",
    "pipeui.db.2026-11-09-pre-hdi-aus.bak", "tests/test_release.py", "wiki/bdx/README.md",
    "scratch.py", "local.py",
])
def test_machine_specific_and_dev_files_are_not_shipped(path):
    assert not is_shipped(path)


@pytest.mark.parametrize("path", [
    "PipeUI.command", "pyproject.toml", "uv.lock", "PIPEUI.md", "pipeui.help.yaml",
    "finance_tools.config.example.json", "src/finance_tools/pipeui_functions/shared/transforms.py",
])
def test_app_files_are_shipped(path):
    assert is_shipped(path)


def test_locked_git_source_reads_url_and_commit():
    lock = """
[[package]]
name = "dirlin"
version = "0.4.4"
source = { git = "https://github.com/shotmendoza/directory-handler?rev=retro#4a35f063" }
"""
    assert locked_git_source(lock, "dirlin") == ("https://github.com/shotmendoza/directory-handler", "4a35f063")
    with pytest.raises(ReleaseError):
        locked_git_source(lock, "pipeui")


class _Response:
    def __init__(self, body):
        self._body, self.text = body, json.dumps(body)

    def json(self):
        return self._body


def test_import_setup_runs_once_per_release(tmp_path, monkeypatch):
    import requests

    calls = []
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: calls.append(json) or _Response(
        {"ok": True, "created": ["Source 'A'"], "replaced": [], "kept": [], "notes": []}))
    setup = tmp_path / "setup.json"
    setup.write_text('{"format": "pipeui.setup"}')
    marker = tmp_path / "data" / "setup-imported.txt"

    assert import_setup("http://x", setup, "r1", marker) == 0
    assert calls == [{"setup": {"format": "pipeui.setup"}, "choices": {}}]  # default choices: keep
    assert marker.read_text().strip() == "r1"
    assert import_setup("http://x", setup, "r1", marker) == 0
    assert len(calls) == 1  # same release: not imported again
    assert import_setup("http://x", setup, "r2", marker) == 0
    assert len(calls) == 2  # a new release imports again (new items created, existing kept)


def test_failed_import_leaves_no_marker(tmp_path, monkeypatch):
    import requests

    monkeypatch.setattr(requests, "post", lambda *a, **k: _Response({"ok": False, "errors": ["bad"]}))
    setup = tmp_path / "setup.json"
    setup.write_text("{}")
    marker = tmp_path / "setup-imported.txt"
    assert import_setup("http://x", setup, "r1", marker) == 1
    assert not marker.exists()
