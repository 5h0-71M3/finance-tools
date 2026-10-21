#!/bin/zsh
# Double-click in Finder to start PipeUI and open it in your browser.
# Keep this Terminal window open while you use the app. To stop, close it and click Terminate
# when Terminal asks (or press Ctrl-C).
#
# First run sets everything up: installs uv (no admin needed), which downloads Python 3.12
# and the dependencies, and writes pipeui.config.json / finance_tools.config.json.

cd "${0:A:h}" || exit 1
# Finder-launched shells may miss Homebrew / uv's installer locations on PATH.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.cargo/bin:$PATH"
# A virtualenv activated in the user's shell profile only makes uv print a warning here.
unset VIRTUAL_ENV

fail() {
  print -P "%F{red}$1%f"
  print "See PIPEUI.md for help. Press Return to close."
  read
  exit 1
}

# --- uv (also installs Python) -------------------------------------------------------------
if ! command -v uv >/dev/null; then
  print "First run: installing uv into ~/.local/bin ..."
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh \
    || fail "Could not install uv. Check your internet connection and try again."
  command -v uv >/dev/null || fail "uv installed but was not found on PATH."
fi

# --- finance_tools.config.json (only the finance-tools CLI commands need it) ---------------
if [[ ! -f finance_tools.config.json ]]; then
  drives=(~/Library/CloudStorage/GoogleDrive-*(N/))
  # Drive for Desktop can leave a dated duplicate, e.g. "GoogleDrive-<email> (9-3-26 11:39)".
  drives=(${drives:#* \(*\)})
  if (( ${#drives} == 1 )); then
    email=${${drives[1]:t}#GoogleDrive-}
    sed "s/<your email>/$email/" finance_tools.config.example.json > finance_tools.config.json
    print "Created finance_tools.config.json for Google Drive account $email."
  else
    print -P "%F{yellow}Note:%f finance_tools.config.json not created (Google Drive for Desktop"
    print "      not found, or more than one account). PipeUI works without it; the"
    print "      finance-tools commands need it. See PIPEUI.md, step 4."
  fi
fi

# --- pipeui.config.json --------------------------------------------------------------------
if [[ ! -f pipeui.config.json ]]; then
  print "First run: installing Python and dependencies. This can take a few minutes ..."
  uv run --quiet python - <<'EOF' || fail "Could not create pipeui.config.json."
import json
from pathlib import Path

functions = Path("src/finance_tools/pipeui_functions").resolve()
config = {
    "db_path": "pipeui.db",
    "functions_paths": [str(functions / name) for name in
                        ("shared", "vantage", "allianz_us", "allianz_aus", "msig_aus")],
    "watch_paths": [str(Path("~/Downloads").expanduser())],
    "watch_interval_s": 300,
    "watch_enabled": True,
    "watch_max_age_days": 14,
    "output_dir": "~/Downloads",
}
Path("pipeui.config.json").write_text(json.dumps(config, indent=2))
print("Created pipeui.config.json.")
EOF
fi

host=$(plutil -extract host raw -o - pipeui.config.json 2>/dev/null || print 127.0.0.1)
port=$(plutil -extract port raw -o - pipeui.config.json 2>/dev/null || print 8000)
url="http://$host:$port"

if curl -s -o /dev/null "$url"; then
  print "PipeUI is already running at $url; opening it."
  open "$url"
  exit 0
fi

# Once the server answers: register the carrier functions (a new pipeui.db has none, and a
# git pull may add some), then open the browser. Give up after ~5 minutes.
(
  for _ in {1..600}; do
    curl -s -o /dev/null "$url" && { curl -s -o /dev/null -X POST "$url/functions/scan"; open "$url"; exit 0; }
    sleep 0.5
  done
) &

print "Starting PipeUI at $url ..."
# Start pipeui directly (same as `finance-tools pipeui`), so a missing Google Drive or
# finance_tools.config.json can't stop the app from starting.
uv run python -m pipeui.app.cli start
