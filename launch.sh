#!/usr/bin/env bash
set -eu

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
doctor_python="$(command -v python3 || command -v python || true)"
if [ -z "$doctor_python" ] || ! "$doctor_python" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
  printf '%s\n' 'Unity Asset Doctor requires Python 3.10 or newer.' >&2
  exit 2
fi

if [ "$#" -eq 0 ]; then
  exec "$doctor_python" -m unity_asset_doctor --demo
else
  exec "$doctor_python" -m unity_asset_doctor --ui "$@"
fi
