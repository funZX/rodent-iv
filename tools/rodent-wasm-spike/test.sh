#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/../.." && pwd)"
build_dir="${RODENT_SPIKE_BUILD_DIR:-$repo_root/.tmp/rodent-wasm-spike-build}"
evidence_dir="$build_dir/evidence"
chrome_bin="${CHROME_BIN:-}"
port="${RODENT_SPIKE_PORT:-8765}"
server_log="$evidence_dir/http-server.log"
browser_log="$evidence_dir/browser-stderr.log"
dom_output="$evidence_dir/worker-test-dom.html"
summary_output="$evidence_dir/worker-test-summary.txt"
startup_log="$evidence_dir/worker-startup.log"
browser_timeout="${RODENT_SPIKE_BROWSER_TIMEOUT:-120s}"

if [[ -z "$chrome_bin" || ! -x "$chrome_bin" ]]; then
  printf '%s\n' 'Set CHROME_BIN to an executable headless Chrome binary (the CI workflow provisions it).' >&2
  exit 1
fi
for asset in rodent.js rodent.wasm rodent.data harness/index.html harness/engine-worker.js harness/worker-bootstrap.js; do
  if [[ ! -s "$build_dir/$asset" ]]; then
    printf 'Missing build output: %s\n' "$build_dir/$asset" >&2
    exit 1
  fi
done
mkdir -p "$evidence_dir"
: > "$startup_log"
: > "$dom_output"
: > "$summary_output"

python3 "$script_dir/serve.py" \
  --port "$port" \
  --directory "$build_dir" \
  --startup-log "$startup_log" \
  >"$server_log" 2>&1 &
server_pid=$!
cleanup() {
  kill "$server_pid" 2>/dev/null || true
  wait "$server_pid" 2>/dev/null || true
}
trap cleanup EXIT

python3 - "$port" <<'PY'
import sys
import time
import urllib.error
import urllib.request

url = f"http://127.0.0.1:{sys.argv[1]}/harness/index.html"
for _ in range(50):
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            if response.status == 200:
                break
    except (OSError, urllib.error.URLError):
        time.sleep(0.1)
else:
    raise SystemExit("Local harness server did not become ready.")
PY

if timeout --signal=TERM --kill-after=5s "$browser_timeout" \
  env \
    CHROME_BIN="$chrome_bin" \
    RODENT_SPIKE_BROWSER_TIMEOUT="$browser_timeout" \
    RODENT_SPIKE_URL="http://127.0.0.1:$port/harness/index.html" \
    RODENT_SPIKE_DOM_OUTPUT="$dom_output" \
    RODENT_SPIKE_SUMMARY_OUTPUT="$summary_output" \
    node "$script_dir/run-browser-test.cjs" 2>&1 | tee "$browser_log"; then
  browser_status=0
else
  browser_status=$?
fi

if (( browser_status != 0 )); then
  printf 'Puppeteer browser test exited with status %s.\n' "$browser_status" >&2
  if [[ -s "$dom_output" ]]; then
    printf '%s\n' 'Last captured browser DOM:' >&2
    cat "$dom_output" >&2
  fi
  if [[ -s "$startup_log" ]]; then
    cat "$startup_log" >&2
  else
    printf '%s\n' 'No Worker startup telemetry was captured.' >&2
  fi
  exit "$browser_status"
fi
