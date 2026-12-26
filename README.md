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

Push a version tag in the form `vX.Y.Z` (for example, `v1.2.3`) to trigger the GitHub Actions release workflow. The workflow builds Windows and Linux binaries, then publishes them with a separate `data.zip` containing the `books/` and `personalities/` runtime data.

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

## Personality creator

If you ask what happened to creating new personalities – now this is done either with JavaScript-based personality editor, located in tools folder, or by manually editing text files. Personality editor can be used offline.

> **Figure 3.** Rodent IV personality editor.

## Registering personalities

There is `basic.ini` file in personalities folder. If you create new personality, you should register it there, so that it appears on the list. File looks like that:

> **Historical/source example:** This listing is reproduced from the PDF and may be outdated.

```ini
HIDE_OPTIONS
PERSONALITY_BOOKS
UCI_ELO
HIDE_PERSFILE

Amanda=amanda.txt
Ampere=ampere.txt
Cloe=cloe.txt
Deborah=deborah.txt
Defender=defender.txt
Grumpy=grumpy.txt
Morphy=morphy.txt
Nimzowitsch=nimzowitsch.txt
Partisan=partisan.txt
Pawnsacker=pawnsacker.txt
Pedrita=pedrita.txt
Preston=preston.txt
Simple=simple.txt
Spitfire=spitfire.txt
Strangler=strangler.txt
Tal=tal.txt
```

## What’s new

The last version of Rodent is also the most evaluation-heavy one. I have added several new patterns and one outlandish idea that gave a bit less than it promised, but just enough to justify adding it in. I guess I wanted to show it in public before implementing it in a closed course project some time in the future.

Another addition that I like is space evaluation. It returns rather high scores, but they tend to cancel out, and make the engine’s play in the center more ambitious. Only after adding this feature I dared to create Morphy personality (which, by the way, uses also “forward” piece/square table set).

The engine uses two piece/square sets, primary and secondary, that can be chosen out of five. This alone allows creation of many more unique personalities, but it is not the end of the story. Weights of these tables are adjusted at runtime, depending which set scores better. It means that the engine can adjust its style as it plays. The rough outline of the algorithm – which may well be used for other evaluation parameters such as mobility – will be shown in the appendix.

## Predefined personalities

Since its inception, Rodent project has been about creating an engine that allows modification of its playing style – just like ChessMaster series, only better. Code changes in the new version meant that old personalities are no longer usable, so I felt the need for creating a new set. I hope you will find it interesting.

### Amanda

First and foremost, an attacker; her second consideration is piece activity. Plays gambit openings.

### Cloe

Cloe likes closed positions, pawn storms and sound pawn structure. The only thing she prefers to a closed position is a closed position with a single open file, owned by her rooks. She is a proud practitioner of the French and King’s Indian defenses.

### Deborah

Picture her as a dark-haired, slender, melancholy woman. She is a defensive player who likes bishops.

### Defender

Imagine him in an expensive suit, looking more like a CEO than a chess player. Strong, rational, if mildly pessimistic personality. Plays solid openings. Ready to take draw in dead equal positions.

### Grumpy

Imagine him as a player already past his prime, disrespectful towards his opponents and still quite dangerous. Grumpy likes restricting enemy movement and attacking, enjoys closed positions and expects to win. Because of his age, he plays mostly not too modern openings (for example, he likes Tarrasch defense).

### Morphy

Impersonation of Paul Morphy. Emphasizes mobility, then king attack, prefers open positions.

### Partisan

He starts slowly, using openings that do not occupy much space in the center, but don’t be lulled in a false sense of security. Later he goes for a vicious attacks.

### Pawnsacker

Picture him as a young, up-and-coming grandmaster, who has not yet reached his true potential. Thin, energetic, likes flashy moves a bit too much. He tends to part with his pawns from time to time.

Balanced personality, likely to sacrifice modest amount of material, often goes for active defence in the endgame.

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

## Appendix: Algorithm used for interpolation between competing piece/square scores

1. Two competing parameters describing the same aspect of evaluated chess position are needed. They will be called `hypothesis1` and `hypothesis2`. It helps if these scores are large, therefore in the first experiment piece/square table score has been used.

2. Each of the hypotheses has initial weight associated with it: `percentage1` and `percentage2`. The weights need not to be equal or to sum up to 100.

3. We calculate a difference between both hypotheses, henceforth called `delta`:

   ```cpp
   delta = std::abs(hypothesis1 - hypothesis2);
   ```

4. Value of `delta` is used to calculate the shift factor. The first formula that worked has been:

   ```cpp
   shift = std::min(sqrt(delta), 20);
   ```

   Later, maximum percentage shift value has been raised to 25. It is possible that sigmoid or logarithmic function will work better. All that is needed is a reasonable way of using `delta` to arrive at a value not greater than either of percentages.

5. We apply shift as follows:

   ```cpp
   if (hypothesis1 > hypothesis2)
       rebalanced = hypothesis1 * (percentage1-shift)
                  + hypothesis2 * (percentage2+shift)
   if (hypothesis1 < hypothesis2)
       rebalanced = hypothesis1 * (percentage1+shift)
                  + hypothesis2 * (percentage2-shift)
   ```

   Note that in example code hypothesis that proposes higher score is less trusted and its score diminished accordingly. This approach has certain philosophical appeal (evaluation function would be awarded for not trusting itself), but should not be treated as inherent property of the algorithm.
