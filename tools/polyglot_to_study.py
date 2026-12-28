# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "chess",
# ]
# ///

import argparse
import re
import sys
from pathlib import Path

import chess
import chess.pgn
import chess.polyglot


def parse_move_sequence(move_string: str) -> tuple[list[chess.Move], chess.Board]:
    """Parse a SAN/UCI move sequence from the starting position."""
    board = chess.Board()
    moves: list[chess.Move] = []
    cleaned = re.sub(r"\d+\.+", " ", move_string).strip()
    for token in cleaned.split():
        try:
            move = board.parse_san(token)
        except ValueError:
            try:
                move = chess.Move.from_uci(token)
            except ValueError as err:
                raise ValueError(f"Invalid move '{token}'") from err
        if move not in board.legal_moves:
            raise ValueError(f"Illegal move '{token}' at {board.fen()}")
        board.push(move)
        moves.append(move)
    return moves, board


def parse_chapter_spec(spec: str) -> tuple[str, str]:
    """Split a 'Name: moves' chapter specification."""
    if ":" not in spec:
        raise ValueError(f"Chapter '{spec}' must be in the form 'Name: moves'")
    name, moves = spec.split(":", 1)
    name = name.strip()
    if not name:
        raise ValueError(f"Chapter '{spec}' is missing a name")
    return name, moves.strip()


def build_chapter_pgn(
    reader: chess.polyglot.MemoryMappedReader,
    name: str,
    moves: list[chess.Move],
    max_ply: int | None,
    dedupe: bool,
) -> chess.pgn.Game:
    """Build a PGN game whose variations mirror the book subtree at `moves`."""
    game = chess.pgn.Game()
    game.headers["Event"] = name
    game.headers["ChapterName"] = name
    game.headers["Site"] = "Lichess opening book"
    game.headers["Result"] = "*"

    board = chess.Board()
    node = game
    for move in moves:
        node = node.add_variation(move)
        board.push(move)

    if not list(reader.find_all(board)):
        raise ValueError(f"No book entries at position {board.fen()}")

    seen: set[int] = set()

    def expand(current: chess.pgn.ChildNode, current_board: chess.Board, ply: int) -> None:
        key = chess.polyglot.zobrist_hash(current_board)
        if dedupe:
            if key in seen:
                return
            seen.add(key)
        if max_ply is not None and ply >= max_ply:
            return

        entries = sorted(reader.find_all(current_board), key=lambda e: e.weight, reverse=True)
        for entry in entries:
            child = current.add_variation(entry.move)
            current_board.push(entry.move)
            expand(child, current_board, ply + 1)
            current_board.pop()

    expand(node, board, 0)
    return game


def read_chapter_specs(args) -> list[tuple[str, str]]:
    specs = list(args.chapter or [])
    if args.chapters_file:
        with open(args.chapters_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    specs.append(line)
    return [parse_chapter_spec(spec) for spec in specs]


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Convert a Polyglot book into Lichess-study-ready PGN: one chapter "
            "per opening, with all book variations as a nested move tree."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("book", type=Path, help="Path to the Polyglot .bin file")
    parser.add_argument(
        "--chapter",
        action="append",
        metavar="'Name: moves'",
        help="Opening chapter specification, repeatable (e.g. 'Ruy Lopez: e4 e5 Nf3 Nc6 Bb5')",
    )
    parser.add_argument(
        "--chapters-file",
        type=Path,
        help="File with one 'Name: moves' chapter specification per line",
    )
    parser.add_argument(
        "--max-ply",
        type=int,
        default=None,
        help="Maximum book depth (in plies) to expand from each chapter's root",
    )
    parser.add_argument(
        "--no-dedupe",
        action="store_true",
        help="Do not skip repeated (transposed) subtree expansions within a chapter",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=Path("repertoire.pgn"),
        help="Output PGN file path",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not args.book.is_file():
        print(f"Error: File not found: {args.book}", file=sys.stderr)
        sys.exit(1)

    try:
        chapter_specs = read_chapter_specs(args)
    except (OSError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)

    if not chapter_specs:
        print(
            "Error: no chapters specified. Use --chapter 'Name: moves' or --chapters-file.",
            file=sys.stderr,
        )
        sys.exit(1)

    with chess.polyglot.open_reader(args.book) as reader:
        games = []
        for name, move_string in chapter_specs:
            try:
                moves, _ = parse_move_sequence(move_string)
                game = build_chapter_pgn(
                    reader,
                    name,
                    moves,
                    max_ply=args.max_ply,
                    dedupe=not args.no_dedupe,
                )
                games.append(game)
            except ValueError as err:
                print(f"Error in chapter '{name}': {err}", file=sys.stderr)
                sys.exit(1)

    with open(args.output, "w") as f:
        for game in games:
            f.write(str(game).rstrip() + "\n\n")

    print(
        f"Wrote {len(games)} chapter(s) to {args.output} "
        f"(import into a Lichess study via its Import PGN feature or the study API).",
        flush=True,
    )


if __name__ == "__main__":
    main()
