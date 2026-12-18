#!/bin/sh
set -eu

cd "$(dirname "$0")"
if ! command -v python3.10 >/dev/null 2>&1; then
    printf '%s\n' 'Python 3.10 is required. On macOS, run: brew install python@3.10 ffmpeg' >&2
    exit 1
fi
exec python3.10 -u bootstrap.py "$@"
