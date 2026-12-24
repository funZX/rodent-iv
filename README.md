# Rodent IV

Rodent IV is a UCI-compatible chess engine derived from Sungorus 1.4. The project includes the engine source, Polyglot opening books, and personality files that configure distinct playing styles. It is legacy software; small, carefully tested changes are preferred.

## Build on Linux

The engine is written in C++14 and builds with GNU Make and `g++`:

```sh
mkdir -p mac
make -C sources
```

The executable is written to `mac/rodentIV`. The `books/` and `personalities/` directories are separate runtime data; keep them accessible alongside the engine or configure the paths supported by Rodent.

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
