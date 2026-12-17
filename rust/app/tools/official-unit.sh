#!/usr/bin/env bash
# Official Rust Anything flow: intentionally does not enable a port or lift desktop.
# Use a disposable Opensky checkout, Linux/WSL, Node and Rust/Cargo installed.
set -euo pipefail
if [[ $# != 2 ]]; then echo 'Usage: official-unit.sh ORIGINAL_CHECKOUT UNIT (e.g. gateway)' >&2; exit 2; fi
HERE=$(cd "$(dirname "$0")" && pwd)
ORIGINAL=$(cd "$1" && pwd)
UNIT=$2
case "$UNIT" in commands|gateway|languages|pointer|services|pointing|speech|linux|updates|providers|visibility|gemini-wire|i18n|overlay|catalog|config|permission-policy|vision-marker) ;; *) echo 'Unknown unit'; exit 2;; esac
for tool in rust-anything cargo node python3; do command -v "$tool" >/dev/null || { echo "BLOCKED: $tool missing" >&2; exit 2; }; done
cd "$ORIGINAL"
rust-anything doctor
rust-anything analyze . --whole-app
rust-anything rules .
if [[ ! -f migration-oracles/$UNIT.ts ]]; then python3 "$HERE/prepare-official-bridge.py" "$ORIGINAL"; fi
NAME="opensky-$UNIT-oracle-rs"
rust-anything bridge . "migration-oracles/$UNIT.ts" --kind napi --name "$NAME" --end-state scaffold
CRATE="rust/$NAME"
rust-anything record "$CRATE" --count 0 --inputs "migration-oracles/$UNIT.inputs.jsonl" --messages
rust-anything cases "$CRATE" --stats
python3 "$HERE/install-official-port.py" "$CRATE" "migration-oracles/$UNIT.ops.json"
rust-anything build "$CRATE"
rust-anything diff "$CRATE"
rust-anything gate "$CRATE"
rust-anything confidence "$CRATE"
# The complete desktop migration still needs native E2E, remaining units, and review.
