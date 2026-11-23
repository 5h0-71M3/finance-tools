#!/bin/zsh
# Double-click in Finder to start PipeUI and open it in your browser.
# Keep this Terminal window open while you use the app. To stop, close it and click Terminate
# when Terminal asks (or press Ctrl-C).
#
# First run sets everything up without admin rights: installs uv into ~/.local/bin, which
# downloads Python 3.12 and the dependencies, writes pipeui.config.json, and (in the analyst
# release zip) imports the bundled PipeUI setup. Your database lives in ~/PipeUI, so replacing
# this folder with a newer release keeps your data.

cd "${0:A:h}" || exit 1
APP_DIR=$PWD
DATA_DIR="$HOME/PipeUI"
mkdir -p "$DATA_DIR"
LOG="$DATA_DIR/launch.log"
# Everything printed below also goes to ~/PipeUI/launch.log, so it can be sent to whoever helps.
exec > >(tee -a "$LOG") 2>&1
print "\n=== PipeUI launch $(date '+%Y-%m-%d %H:%M:%S') from $APP_DIR ==="

# Never let the window vanish on an error: pause so the message can be read.
# (130 = stopped with Ctrl-C, which is the normal way to quit.)
on_exit() {
  local rc=$?
  if (( rc != 0 && rc != 130 )); then
    print -P "\n%F{red}PipeUI stopped with an error (exit $rc).%f"
    print "The messages above are also saved in $LOG. See PIPEUI.md for help."
    print "Press Return to close."
    read -r
  fi
}
trap on_exit EXIT

fail() {
  print -P "%F{red}$1%f"
  exit 1
}

# Finder-launched shells may miss Homebrew / uv's installer locations on PATH.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.cargo/bin:$PATH"
# A virtualenv activated in the user's shell profile only makes uv print a warning here.
unset VIRTUAL_ENV

# The analyst release (built by `finance-tools pipeui-release`) has VERSION.txt and vendored wheels.
RELEASE_ID=""
[[ -f VERSION.txt ]] && RELEASE_ID=$(head -n 1 VERSION.txt)
if [[ -n $RELEASE_ID ]]; then
  print "PipeUI release $RELEASE_ID"
  UV_FROZEN=(--frozen)   # install exactly what uv.lock says; never re-resolve on the analyst's Mac
  # Use uv's own Python, not whatever python.org / Homebrew Python the Mac happens to have,
  # so every analyst runs the same interpreter.
  export UV_PYTHON_PREFERENCE=only-managed
else
  UV_FROZEN=()
  # A git clone of finance-tools installs pipeui from a sibling folder that analysts don't have.
  if grep -q 'path = "../pipeui"' pyproject.toml && [[ ! -d ../pipeui ]]; then
    fail "This is a developer copy of finance-tools: it needs the pipeui repo next to it (../pipeui).
Analysts: use the PipeUI release zip from the Finance shared drive instead. See PIPEUI.md."
  fi
fi

# --- uv (also installs Python) -------------------------------------------------------------
# IT's Jamf policy may write a supply-chain cooldown to /etc/uv/uv.toml; uv older than 0.9.17
# can't read it and every command fails. We keep that config and make sure uv is new enough.
UV_MIN=0.9.17
autoload -Uz is-at-least
uv_ok() {
  command -v uv >/dev/null || return 1
  local v=${${(z)"$(uv --version 2>/dev/null)"}[2]}
  [[ -n $v ]] && is-at-least $UV_MIN $v
}
if ! uv_ok; then
  if command -v uv >/dev/null; then
    print "Your uv ($(uv --version)) is older than $UV_MIN; installing a current uv into ~/.local/bin ..."
  else
    print "First run: installing uv into ~/.local/bin ..."
  fi
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 UV_INSTALL_DIR="$HOME/.local/bin" sh \
    || fail "Could not install uv. Check your internet connection (and Jamf Trust VPN) and try again."
  export PATH="$HOME/.local/bin:$PATH"
  hash -r
  uv_ok || fail "uv was installed but $(command -v uv || print uv) is still missing or too old."
fi

# --- Python + dependencies -----------------------------------------------------------------
if [[ ! -d .venv ]]; then
  print "First run: installing Python and dependencies. This can take a few minutes ..."
fi
uv sync $UV_FROZEN || fail "Could not install Python / the dependencies (see the messages above)."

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
    print "      finance-tools commands and the Masterfile need it. See PIPEUI.md."
  fi
fi

# --- pipeui.config.json --------------------------------------------------------------------
if [[ ! -f pipeui.config.json ]]; then
  PIPEUI_DB="pipeui.db"
  [[ -n $RELEASE_ID ]] && PIPEUI_DB="$DATA_DIR/pipeui.db"   # outside the app folder: survives updates
  PIPEUI_DB=$PIPEUI_DB uv run $UV_FROZEN --quiet python - <<'EOF' || fail "Could not create pipeui.config.json."
import json
import os
from pathlib import Path

functions = Path("src/finance_tools/pipeui_functions").resolve()
config = {
    "db_path": os.environ["PIPEUI_DB"],
    # Every carrier folder, so a new carrier is picked up without editing this launcher.
    "functions_paths": sorted(str(p) for p in functions.iterdir()
                              if p.is_dir() and not p.name.startswith(("_", "."))),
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

# Once the server answers: register the carrier functions (a new pipeui.db has none, and an
# update may add some), import the release's bundled setup once per release, then open the
# browser. The import needs the functions registered first. Give up after ~5 minutes.
(
  trap - EXIT
  for _ in {1..600}; do
    if curl -s -o /dev/null "$url"; then
      curl -s -o /dev/null -X POST "$url/functions/scan"
      if [[ -n $RELEASE_ID && -f setup/pipeui-setup.json ]]; then
        uv run $UV_FROZEN --quiet python -m finance_tools.release import-setup \
          "$url" setup/pipeui-setup.json "$RELEASE_ID" "$DATA_DIR/setup-imported.txt"
      fi
      open "$url"
      exit 0
    fi
    sleep 0.5
  done
  print -P "%F{red}PipeUI didn't answer at $url after 5 minutes.%f"
) &

print "Starting PipeUI at $url ..."
# Start pipeui directly (same as `finance-tools pipeui`), so a missing Google Drive or
# finance_tools.config.json can't stop the app from starting.
uv run $UV_FROZEN python -m pipeui.app.cli start
