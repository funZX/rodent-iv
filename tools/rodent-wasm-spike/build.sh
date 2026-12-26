#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/../.." && pwd)"
build_dir="${RODENT_SPIKE_BUILD_DIR:-$repo_root/.tmp/rodent-wasm-spike-build}"
evidence_dir="$build_dir/evidence"

if ! command -v em++ >/dev/null 2>&1; then
  printf '%s\n' 'em++ is required; provision the pinned Emscripten SDK with the dispatchable CI workflow.' >&2
  exit 1
fi

for asset in \
  books/guide.bin \
  books/guide/active.bin \
  books/rodent.bin \
  personalities/basic.ini \
  personalities/default.txt \
  personalities/dynamic.txt; do
  if [[ ! -s "$repo_root/$asset" ]]; then
    printf 'Missing or empty fork asset: %s\n' "$asset" >&2
    exit 1
  fi
done

mkdir -p "$build_dir" "$evidence_dir"
source_commit="$(git -C "$repo_root" rev-parse HEAD)"
baseline_commit="d8f43ae76c9103f41e3d2d76186e781ab9d911c4"

python3 - "$repo_root/personalities/basic.ini" "$repo_root/personalities" <<'PY' \
  | tee "$evidence_dir/personality-manifest.txt"
from pathlib import Path
import sys
import re

config_path = Path(sys.argv[1])
personalities_dir = Path(sys.argv[2])
mappings = []
mapping_pattern = re.compile(r"([A-Za-z0-9_-]+)=([A-Za-z0-9_.-]+\.txt)")

for line_number, line in enumerate(config_path.read_text(encoding="utf-8").splitlines(), 1):
    if "=" not in line:
        continue
    mapping = mapping_pattern.fullmatch(line)
    if mapping is None:
        raise SystemExit(f"Unsupported personality mapping syntax on line {line_number}: {line}")
    personality, filename = mapping.groups()
    path = personalities_dir / filename
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Missing or empty personality file on line {line_number}: {filename}")
    mappings.append((personality, filename))

if not mappings:
    raise SystemExit(f"No .txt personality mappings found in {config_path}")

for personality, filename in mappings:
    print(f"{personality}={filename}")
print(f"Verified {len(mappings)} personality mappings.")
PY

# Rodent's recursive search uses large per-ply stack frames, and Asyncify must
# save the whole live stack at every cooperative sleep. Emscripten's 64 KiB
# stack and 4 KiB Asyncify buffer overflow into the heap during real searches,
# so size both for the engine's worst-case search depth.
em++ "$repo_root"/sources/src/*.cpp \
  -std=c++14 \
  -O3 \
  -DNDEBUG \
  -DNO_THREADS \
  -DRODENT_WASM_SPIKE_DIAGNOSTICS \
  -DBOOKSPATH=/books/ \
  -DPERSONALITIESPATH=/personalities/ \
  -sASYNCIFY=1 \
  -sASYNCIFY_STACK_SIZE=1048576 \
  -sSTACK_SIZE=1048576 \
  -sINVOKE_RUN=0 \
  -sEXIT_RUNTIME=0 \
  -sEXPORTED_FUNCTIONS=['_rodent_run'] \
  -sEXPORTED_RUNTIME_METHODS=['ccall'] \
  -sALLOW_MEMORY_GROWTH=1 \
  -sENVIRONMENT=web,worker \
  --preload-file "$repo_root/books@/books" \
  --preload-file "$repo_root/personalities@/personalities" \
  -o "$build_dir/rodent.js"

mkdir -p "$build_dir/harness"
install -m 0644 "$script_dir/engine-worker.js" "$build_dir/harness/engine-worker.js"
install -m 0644 "$script_dir/worker-bootstrap.js" "$build_dir/harness/worker-bootstrap.js"
install -m 0644 "$script_dir/harness.html" "$build_dir/harness/index.html"
cp "$repo_root/LICENSE" "$evidence_dir/LICENSE"
{
  printf 'Rodent fork: https://github.com/funZX/rodent-iv\n'
  printf 'Source baseline: %s\n' "$baseline_commit"
  printf 'Checked-out source commit: %s\n' "$source_commit"
  printf 'License: GPL-3.0-or-later (see LICENSE)\n'
  printf 'Emscripten SDK: 4.0.10 (emsdk commit 62a853cd3b3134398ce85cde8bb5cbb2ef0194cb)\n'
  printf 'Threading: -DNO_THREADS; pthreads omitted (Emscripten default)\n'
  printf 'Data: guide.bin, guide/active.bin, rodent.bin, basic.ini, default.txt; all mapped personalities verified\n'
  printf '\n'
  em++ --version
  printf '\n'
  sha256sum "$build_dir/rodent.js" "$build_dir/rodent.wasm" "$build_dir/rodent.data"
} | tee "$evidence_dir/build-manifest.txt"
