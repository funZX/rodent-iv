# /// script
# dependencies = [
#   "chess",
# ]
# ///

import argparse
import re
import sys
from pathlib import Path
import chess
import chess.polyglot


def parse_moves(board: chess.Board, move_string: str) -> None:
    cleaned = re.sub(r"\d+\.+", " ", move_string).strip()
    if not cleaned:
        return

    for token in cleaned.split():
        try:
            board.push_san(token)
        except ValueError:
            try:
                board.push_uci(token)
            except ValueError as err:
                raise ValueError(f"Invalid or illegal move '{token}' at {board.fen()}") from err


def print_tree(
    reader: chess.polyglot.MemoryMappedReader,
    board: chess.Board,
    max_depth: int,
    current_depth: int = 1,
    prefix: str = "",
) -> None:
    if current_depth > max_depth:
        return

    entries = list(reader.find_all(board))
    if not entries:
        return

    total_weight = sum(e.weight for e in entries)

    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        connector = "└── " if is_last else "├── "

        move_san = board.san(entry.move)
        move_num = f"{board.fullmove_number}." if board.turn == chess.WHITE else f"{board.fullmove_number}..."
        share = f"{(entry.weight / total_weight * 100):.1f}%" if total_weight > 0 else "0.0%"

        print(f"{prefix}{connector}{move_num} {move_san:<6} [w:{entry.weight} | {share}]")

        board.push(entry.move)
        next_prefix = prefix + ("    " if is_last else "│   ")
        print_tree(reader, board, max_depth, current_depth + 1, next_prefix)
        board.pop()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect Polyglot (.bin) opening book responses and continuation trees."
    )
    parser.add_argument("book", type=Path, help="Path to the Polyglot .bin file")
    parser.add_argument(
        "moves",
        nargs="?",
        default="",
        help='Optional move sequence in SAN or UCI (e.g., "e4 c5 Nf3"). Leave empty for starting position.',
    )
    parser.add_argument(
        "-d",
        "--depth",
        type=int,
        default=1,
        help="Ply depth to explore (default: 1 prints the flat table; >1 prints a tree)",
    )
    args = parser.parse_args()

    if args.depth < 1:
        print("Error: --depth must be at least 1.", file=sys.stderr)
        sys.exit(1)

    if not args.book.is_file():
        print(f"Error: File not found: {args.book}", file=sys.stderr)
        sys.exit(1)

    board = chess.Board()
    try:
        parse_moves(board, args.moves)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    with chess.polyglot.open_reader(args.book) as reader:
        entries = list(reader.find_all(board))

        turn_color = "White" if board.turn == chess.WHITE else "Black"
        pos_label = f'after "{args.moves.strip()}"' if args.moves.strip() else "at starting position"

        print(f"Position : {pos_label} ({turn_color} to move)")
        print(f"Responses: {len(entries)} (Depth: {args.depth} ply)\n")

        if not entries:
            print("No book entries found for this position.")
            return

        if args.depth == 1:
            total_weight = sum(e.weight for e in entries)
            print(f"{'Move':<8} | {'Weight':<8} | {'Share':<7} | {'Learn'}")
            print("-" * 40)
            for entry in entries:
                move_san = board.san(entry.move)
                share = f"{(entry.weight / total_weight * 100):.1f}%" if total_weight > 0 else "0.0%"
                print(f"{move_san:<8} | {entry.weight:<8} | {share:<7} | {entry.learn}")
        else:
            print("Root")
            print_tree(reader, board, args.depth)


if __name__ == "__main__":
    main()
