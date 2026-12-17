#!/usr/bin/env bash
# Local custom differential gate. It is NOT the official Rust Anything gate.
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in cargo rustc node python3; do command -v "$tool" >/dev/null || { echo "BLOCKED: $tool missing" >&2; exit 2; }; done
if [[ ! -f Cargo.lock ]]; then
  echo 'BLOCKED: run cargo generate-lockfile, review and retain Cargo.lock before gate' >&2; exit 2
fi
python3 simulation/check.py
cargo check --locked --all-targets --all-features
cargo test --locked --all-targets --all-features
cargo build --locked --release --all-features --bins
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ext=.exe ;; *) ext= ;; esac
node tools/replay-binary.cjs "target/release/opensky-core${ext}"
printf 'Local core replay passed. Official Rust Anything and full desktop gates remain separate.\n'
