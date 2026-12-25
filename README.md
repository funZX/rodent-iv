# Rodent IV

Rodent IV is a UCI-compatible chess engine derived from Sungorus 1.4. The project includes the engine source, Polyglot opening books, and personality files that configure distinct playing styles. It is legacy software; small, carefully tested changes are preferred.

## Build on Linux

The engine is written in C++14 and builds with GNU Make and `g++`:

```sh
mkdir -p mac
make -C sources
```

The executable is written to `mac/rodentIV`. The `books/` and `personalities/` directories are separate runtime data; keep them accessible alongside the engine or configure the paths supported by Rodent.

## Human-like play

Rodent's experimental HumanLike mode varies its choice among searched root moves and adjusts clock-based thinking time using a simple position-complexity heuristic. It is controlled by the UCI check option `HumanLike`, which defaults to `false`. Enable it and set its skill with:

```text
setoption name HumanLike value true
setoption name HumanLikeSkill value 35
```

`HumanLikeSkill` is a UCI spin option with default `50` and range `0` to `100`. At 0, Rodent chooses uniformly among the searched candidates; at 100, it always chooses the best-scoring candidate. Intermediate settings increasingly favor the best candidate. The mode may add up to 12% to clock-based thinking time, within the usable clock budget. Explicit `movetime`, `depth`, and `nodes` limits, as well as `infinite` and `ponder`, are unchanged. This behavior is experimental and has not been calibrated against human-game data.

## Releases

Push a version tag in the form `vX.Y.Z` (for example, `v1.2.3`) to trigger the GitHub Actions release workflow. The workflow builds Windows and Linux binaries, then publishes them with a separate `data.zip` containing the opening books, personalities, and files from `exe/`.

## Inspect a Polyglot book

`tools/check_book.py` inspects a Polyglot `.bin` opening book using [`python-chess`](https://python-chess.readthedocs.io/). Run it with [uv](https://docs.astral.sh/uv/), which installs the script's declared dependency:

```sh
uv run tools/check_book.py book.bin "e4"
```

The optional move sequence accepts SAN or UCI moves. Omit it to inspect the starting position. Use `--depth N` to display a continuation tree deeper than one ply; for example:

```sh
uv run tools/check_book.py book.bin "e4 c5" --depth 3
```

## Contributing

If you add something to Rodent IV, keep the following in mind:

1. Prefer small patches; they are easier to review and safer to fix.
2. Starting with bug fixes reduces the risk of building features on faulty behavior.
3. Keep useful diagnostic code, perhaps behind a compile-time flag.
4. For non-functional changes, run the `bench` command and compare node counts.
5. For Elo-focused changes, test at least 1,000 games when practical.
6. Strength is not the only goal: personalities and playing style are important to Rodent.
7. Treat Rodent as legacy software and tread carefully when refactoring.
8. Avoid overdoing automatic tuning; it can remove the engine's style.
9. Preserve the quirks and features that make Rodent what it is.
10. Enjoy—Rodent is meant to be fun.

## License

Rodent IV is distributed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
