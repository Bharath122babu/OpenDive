#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# xvfb-run uses an isolated X server, not your real desktop.
OPENDIVE_ISOLATED_TEST=1 xvfb-run -a -s '-screen 0 800x600x24' sh -ec '
export OPENDIVE_TEST_DISPLAY="$DISPLAY" PYTHONPATH=.
python tests/native_smoke.py
python tests/ui_smoke.py
'
