#!/usr/bin/env bash
# Mac / Linux entry point: makes sure Python 3 is installed, then runs install.py with the same options.
#   bash install.sh [--check] [--dry-run] [--extras] [--whisper]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    brew install python@3.12
  else
    echo "Python 3 is missing. Install Homebrew (https://brew.sh) or Python 3 (https://www.python.org), then run this again." >&2
    exit 1
  fi
fi

exec python3 "$here/install.py" "$@"
