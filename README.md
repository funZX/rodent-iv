# Rodent IV

Rodent IV is a UCI-compatible chess engine derived from Sungorus 1.4. The project includes the engine source, Polyglot opening books, and personality files that configure distinct playing styles.

## Personalities

Available personality aliases are registered in `personalities/basic.ini`.

### Amanda

First and foremost, an attacker; her second consideration is piece activity. Plays gambit openings.

### Ampere

A sharp, hyper-aggressive attacking style designed to play energetic, high-voltage chess.

### Balanced

Balanced personality, likely to sacrifice modest amount of material, often goes for active defence in the endgame.

### Cloe

Cloe likes closed positions, pawn storms and sound pawn structure. The only thing she prefers to a closed position is a closed position with a single open file, owned by her rooks. She is a proud practitioner of the French and King’s Indian defenses.

### Deborah

Picture her as a dark-haired, slender, melancholy woman. She is a defensive player who likes bishops.

### Defender

Imagine him in an expensive suit, looking more like a CEO than a chess player. Strong, rational, if mildly pessimistic personality. Plays solid openings. Ready to take draw in dead equal positions.

### Dynamic

A Grandmaster-strength style built around piece mobility, open lines, and active, flexible play.

### Grumpy

Imagine him as a player already past his prime, disrespectful towards his opponents and still quite dangerous. Grumpy likes restricting enemy movement and attacking, enjoys closed positions and expects to win. Because of his age, he plays mostly not too modern openings (for example, he likes Tarrasch defense).

### Partisan

He starts slowly, using openings that do not occupy much space in the center, but don’t be lulled in a false sense of security. Later he goes for a vicious attacks.

### Pawnsacker

Picture him as a young, up-and-coming grandmaster, who has not yet reached his true potential. Thin, energetic, likes flashy moves a bit too much. He tends to part with his pawns from time to time.

### Pedrita

Pedrita stands for “pawns, defense, restraint”. She plays solid openings and thinks defense first, but don’t be deceived! She can attack all right if position demands it, and with solid pawn play she is a hard nut to crack.

### Preston

Mildly materialistic, but fighting for the initiative and close enough to default to avoid unsound plans. Likes to create pressure against enemy pieces. Plays closed openings as white, Slav and Caro-Kann defenses as black. Perhaps the best setup against the weaker engines.

### Simple

Plays without more advanced facets of evaluation function, applying sensible default. Slight preference for exchanging queens, in dead equal positions will go for a draw. Perhaps the most computer-like personality.

### Spitfire

Picture him as a tall man in a brown leather jacket. He likes active play but detests being under attack. Likes keeping queens on the board.

### Strangler

Based on Rodent III personality by Brendan J. Norman. Plays boa constrictor style, but has strong preference for attack, likely to sacrifice for positional reasons. Much more temperamental version of Grumpy, very human-like play. May be overoptimistic in endgames with queens.

### Swapper

A Grandmaster-strength configuration designed to aggressively exchange pieces and simplify the board, resulting in a high draw rate.

## Tools

Python tools in `tools/` use PEP 723 inline dependency metadata, so they can
be run directly with `uv`:

```bash
# Build a Polyglot book from the Lichess opening explorer.
# Set LICHESS_TOKEN (or pass --token) for API access; progress is
# checkpointed and resumes automatically if interrupted.
uv run tools/build_lichess_book.py \
  --fen "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1" \
  --max-ply 30 --min-share 0.10 --min-games 50 \
  --speeds blitz,rapid,classical \
  --output books/lichess_10pct_30ply.bin

# Inspect responses for a position in a Polyglot book
uv run tools/inspect_book.py books/rodent.bin "e4 c5 Nf3"

# Show the continuation tree to 3 plies
uv run tools/inspect_book.py books/rodent.bin "e4 e5" --depth 3

# Export openings as chapters (one PGN game per opening with all book
# variations) for import into a Lichess study
uv run tools/polyglot_to_study.py books/rodent.bin \
  --chapter "Ruy Lopez: e4 e5 Nf3 Nc6 Bb5" \
  --chapter "Sicilian: e4 c5" \
  --max-ply 8 --output books/repertoire.pgn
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

## WebAssembly release artifact

Versioned releases also attach `RodentIV-WebAssembly.zip`, built by the
tag-triggered `.github/workflows/release.yml` workflow using the fork-owned
Emscripten recipe. The archive contains the single-threaded Rodent loader,
Worker scripts, Wasm module, preloaded book/personality data, GPL license, and
build manifest. The tagged repository source is the corresponding source for
that artifact. The manual feasibility workflow remains separate and does not
publish releases.

## License

Rodent IV is distributed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
