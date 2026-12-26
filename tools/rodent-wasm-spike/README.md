# Rodent IV WebAssembly feasibility spike

This fork-owned spike is isolated from consumer repositories and release
workflows. It builds this checked-out Rodent source tree and runs a single-
threaded engine in a browser Worker. Toolchain provisioning is CI-only: manually
dispatch `.github/workflows/rodent-wasm-spike.yml`; the scripts do not install
Emscripten, Rust, Node packages, or browser tooling locally. CI installs the
locked Puppeteer Core browser-test dependency with `npm ci`; the package lock
must be checked in alongside `package.json`.

## Source and redistribution provenance

- Fork: <https://github.com/funZX/rodent-iv>
- Source baseline before this adaptation:
  `d8f43ae76c9103f41e3d2d76186e781ab9d911c4`.
- Actual adapted integration SHA: the workflow records the checked-out
  `git rev-parse HEAD` in its evidence. The baseline above is not that SHA.
- License: GPL-3.0-or-later; preserve the fork's `LICENSE` and source notices.
  The build evidence includes a copy of that license. This spike does not
  publish a compiled engine artifact. Versioned distribution is handled
  separately by `.github/workflows/release.yml`, which builds
  `RodentIV-WebAssembly.zip` from the tagged source and includes the license
  and build manifest.
- The source adaptation is dated 2026-12-26 and limited to Emscripten's
  Worker-backed UCI input poll and cooperative search yield. Native code paths
  remain unchanged behind `__EMSCRIPTEN__`.

## Reproducible CI inputs

- Emscripten SDK 4.0.10 from emsdk commit
  `62a853cd3b3134398ce85cde8bb5cbb2ef0194cb`.
- `browser-actions/setup-chrome` commit
  `c785b87e244131f27c9f19c1a33e2ead956ab7ce`; Chrome for Testing
  `131.0.6778.264`, matched to exact `puppeteer-core@24.0.0`.
- Browser tests use Node.js 18 or newer and launch the installed browser through
  `CHROME_BIN`; Puppeteer does not download or manage Chrome.
- Before the browser test, CI runs
  `npm ci --prefix tools/rodent-wasm-spike --ignore-scripts --no-audit --no-fund`
  against the checked-in lockfile. No local dependency installation is needed
  for build-only validation.
- Workflow actions are pinned to immutable commit SHAs.
- Compile with `-DNO_THREADS`. Emscripten pthreads are off by default; do not
  add `-pthread` or `-sPTHREADS=0`.
- Compile with `-sSTACK_SIZE=1048576` and `-sASYNCIFY_STACK_SIZE=1048576`.
  Rodent’s recursive search uses large per-ply stack frames and cooperative
  Asyncify yields save the whole live stack; Emscripten’s 64 KiB stack and
  4 KiB Asyncify defaults overflow into the heap during clock-managed searches.
- The Worker startup config sets `Ponder` to false; native Rodent defaults are
  unchanged.
- Rodent may still include a `ponder` prediction in `bestmove`; this does not
  enable active pondering. The harness validates the optional move's UCI syntax.
- This C++-only spike does not install or provision Rust or
  `wasm32-unknown-unknown`.

The test selects the fork's `Dynamic` personality, `personalities/dynamic.txt`,
which uses `guide/active.bin` and `rodent.bin`. The build preflight parses all
`.txt` mappings in `personalities/basic.ini` and verifies every mapped file;
the Worker sets `Module.stdin/stdout/stderr` before runtime startup and repeats
those checks in `onRuntimeInitialized`, after preloaded MEMFS is ready. Both
validators require canonical `Alias=filename.txt` syntax because Rodent
consumes these aliases literally. Emscripten preloads the entire
`personalities/` directory, so every mapped personality remains available to
consumers, not just `Dynamic`.

The Worker starts the engine through the explicitly exported C entrypoint
`rodent_run` after `onRuntimeInitialized` and MEMFS validation. That entrypoint
performs Rodent initialization and enters the UCI loop; the Emscripten `main()`
is intentionally a no-op, and startup uses `-sINVOKE_RUN=0`. The Worker awaits
`Module.ccall('rodent_run', null, [], [], { async: true })` and reports
`finished` only when that Promise resolves. `postRun` is not used as an engine
completion signal. The build uses Asyncify mode 1
(`-sASYNCIFY=1`), `-sEXIT_RUNTIME=0`,
`-sEXPORTED_FUNCTIONS=['_rodent_run']`, and
`-sEXPORTED_RUNTIME_METHODS=['ccall']`; the Worker message listener remains
active while the Asyncify call is suspended so it can enqueue `stop`.

## CI-only commands

After the workflow provisions the pinned SDK:

```sh
source "$EMSDK/emsdk_env.sh"
bash tools/rodent-wasm-spike/build.sh
CHROME_BIN=/path/to/chrome bash tools/rodent-wasm-spike/test.sh
```

Outputs and concise run evidence are written under
`.tmp/rodent-wasm-spike-build/`. The build manifest records both the source
baseline and actual checkout SHA, Emscripten version, threading settings, and
artifact checksums. A minimal Worker bootstrap records its start and the
engine-worker import result before handing off to the UCI bridge. Worker startup
stages are captured in
`evidence/worker-startup.log` through a loopback-only telemetry endpoint capped
at 64 KiB with short request reads. The headless Chrome process group has a
120-second timeout by default (`RODENT_SPIKE_BROWSER_TIMEOUT` can override it).
The Puppeteer runner applies shorter real-time launch, navigation, and explicit
`data-status` wait deadlines; it waits for `passed` or `failed`, not a fixed
virtual-time budget. On failure or timeout it reports and saves the current
DOM. Page console and uncaught page errors are supplemental diagnostics; Worker
errors are caught by the harness and surfaced as terminal DOM failure status.
If the outer process-group timeout is reached, DOM capture is best-effort because
Chrome is terminated along with the Node runner.

## Browser checks and hard gate

The Worker harness exercises the engine's actual UCI loop:

1. `uci` / `uciok` and `isready` / `readyok`.
2. Preloaded book and personality files are stat-checked in MEMFS; the engine
   selects `Dynamic` (`dynamic.txt`) and probes `guide/active.bin`.
3. A book-disabled depth-3 real search must report iterations and return a
   valid start-position `bestmove`.
4. The harness posts `stop` to an active infinite search after observing
   `info depth 2`. The Emscripten-only yield lets the Worker process that
   message and the engine must return `bestmove`.
5. Repeated clock-managed searches with the book disabled must survive deep
   Asyncify yields and return a legal `bestmove` for every search.

A successful manually dispatched workflow run is still required before
consumer integration. Local syntax/static validation is not a substitute.
Pushing the fork changes or dispatching the workflow requires separate user
approval.
