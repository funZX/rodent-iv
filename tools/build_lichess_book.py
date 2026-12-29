# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "chess",
#     "requests",
# ]
# ///

import argparse
import json
import os
import signal
import struct
import sys
import time
from collections.abc import Callable
import requests
import chess
import chess.polyglot

API_URL = "https://explorer.lichess.ovh/lichess"
USER_AGENT = "rodent-iv-book-builder/1.0"
MAX_ATTEMPTS = 5
MAX_DELAY = 30.0


def build_headers(token: str | None) -> dict:
    """Build request headers, including a descriptive User-Agent and optional token."""
    token = token or os.environ.get("LICHESS_API_TOKEN")
    headers = {"User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def retry_after_seconds(resp: requests.Response) -> float:
    """Extract a wait time from Retry-After, defaulting to Lichess's recommended 60s."""
    try:
        return max(5.0, float(resp.headers.get("Retry-After", 60)))
    except ValueError:
        return 60.0


def make_fetcher(token: str | None, delay: float, pacing: dict | None = None):
    """Create a paced explorer fetcher that adapts to rate limits.

    `pacing` is a mutable dict (shared with checkpointing) holding the current
    "delay" and a "safe_floor" learned from 429 responses.
    """
    headers = build_headers(token)
    min_delay = max(delay, 0.0)
    state = pacing if pacing is not None else {}
    state.setdefault("delay", min_delay)
    state.setdefault("safe_floor", min_delay)

    def fetch_explorer_json(params: dict) -> dict:
        attempts = 0
        while attempts < MAX_ATTEMPTS:
            if state["delay"] > 0:
                time.sleep(state["delay"])

            started = time.monotonic()
            try:
                resp = requests.get(API_URL, params=params, headers=headers, timeout=15)
            except requests.exceptions.RequestException as err:
                attempts += 1
                print(f"Network error (attempt {attempts}/{MAX_ATTEMPTS}): {err}", flush=True)
                time.sleep(2**attempts)
                continue
            latency = time.monotonic() - started

            if resp.status_code == 429:
                pre_delay = state["delay"]
                state["safe_floor"] = min(MAX_DELAY, max(state["safe_floor"], pre_delay * 1.25))
                state["delay"] = min(
                    MAX_DELAY, max(pre_delay * 1.5, 2.0, state["safe_floor"])
                )
                wait = max(retry_after_seconds(resp), state["delay"])
                print(
                    f"Rate limited (429) after {latency:.2f}s latency. Sleeping {wait:.0f}s "
                    f"(pre-delay {pre_delay:.2f}s -> delay {state['delay']:.2f}s, "
                    f"safe floor {state['safe_floor']:.2f}s)...",
                    flush=True,
                )
                time.sleep(wait)
                continue
            if resp.status_code == 401:
                raise RuntimeError(
                    "Explorer API returned 401 Unauthorized. "
                    "Pass --token or set LICHESS_API_TOKEN to an API token with explorer access."
                )
            resp.raise_for_status()
            state["delay"] = max(
                min_delay, state["safe_floor"], state["delay"] * 0.9995
            )
            return resp.json()

        raise RuntimeError(f"Explorer API unreachable after {MAX_ATTEMPTS} attempts")

    return fetch_explorer_json


def load_checkpoint(path: str, config: dict) -> tuple[dict, dict]:
    """Load cached position data and pacing state if the checkpoint matches this crawl."""
    if not os.path.exists(path):
        return {}, {}

    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as err:
        print(f"Could not read checkpoint {path}: {err}. Starting fresh.", flush=True)
        return {}, {}

    if data.get("config") != config:
        print(f"Checkpoint {path} was created with different settings. Starting fresh.", flush=True)
        return {}, {}

    nodes = {
        int(key): [tuple(entry) for entry in entries]
        for key, entries in data.get("nodes", {}).items()
    }
    pacing: dict = {}
    saved_pacing = data.get("pacing") or {}
    try:
        if "delay" in saved_pacing:
            pacing["delay"] = float(saved_pacing["delay"])
        if "safe_floor" in saved_pacing:
            pacing["safe_floor"] = float(saved_pacing["safe_floor"])
    except (TypeError, ValueError):
        pacing = {}
    print(
        f"Resumed from checkpoint {path}: {len(nodes)} cached positions"
        + (f", delay {pacing['delay']:.2f}s" if "delay" in pacing else "")
        + ".",
        flush=True,
    )
    return nodes, pacing


def save_checkpoint(path: str, config: dict, nodes: dict, pacing: dict):
    """Atomically write crawl progress to disk."""
    payload = {
        "config": config,
        "pacing": {
            "delay": round(float(pacing.get("delay", 0.0)), 4),
            "safe_floor": round(float(pacing.get("safe_floor", 0.0)), 4),
        },
        "nodes": {str(key): [list(entry) for entry in entries] for key, entries in nodes.items()},
    }
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w") as f:
        json.dump(payload, f)
    os.replace(tmp_path, path)


def make_checkpoint_saver(
    path: str, config: dict, nodes: dict, pacing: dict, interval: float = 30.0
):
    """Create a throttled checkpoint saver callable."""
    last_saved = {"time": time.monotonic()}

    def maybe_save(force: bool = False):
        now = time.monotonic()
        if not force and now - last_saved["time"] < interval:
            return
        save_checkpoint(path, config, nodes, pacing)
        last_saved["time"] = now
        print(f"Checkpoint saved ({len(nodes)} positions) to {path}", flush=True)

    return maybe_save


def encode_polyglot_move(board: chess.Board, move: chess.Move) -> int:
    """Encodes a python-chess Move into the 16-bit Polyglot integer format."""
    to_sq = move.to_square
    from_sq = move.from_square

    # Polyglot encodes castling as king-captures-rook
    if board.is_castling(move):
        if move.to_square == chess.G1:
            to_sq = chess.H1
        elif move.to_square == chess.C1:
            to_sq = chess.A1
        elif move.to_square == chess.G8:
            to_sq = chess.H8
        elif move.to_square == chess.C8:
            to_sq = chess.A8

    promo = 0
    if move.promotion:
        promo_map = {
            chess.KNIGHT: 1,
            chess.BISHOP: 2,
            chess.ROOK: 3,
            chess.QUEEN: 4,
        }
        promo = promo_map[move.promotion]

    return to_sq | (from_sq << 6) | (promo << 12)


def crawl(
    board: chess.Board,
    nodes: dict,
    explored: set,
    min_share: float,
    min_games: int,
    max_ply: int,
    ratings: str,
    speeds: str,
    fetch: Callable[[dict], dict],
    maybe_save: Callable[[], None],
    ply: int = 0,
):
    if ply >= max_ply:
        return

    key = chess.polyglot.zobrist_hash(board)
    if key in explored:
        return  # Handles transpositions automatically
    explored.add(key)

    entries = nodes.get(key)
    if entries is None:
        params = {
            "fen": board.fen(),
            "ratings": ratings,
            "speeds": speeds,
            "moves": 20,
            "topGames": 0,
            "recentGames": 0,
        }

        data = fetch(params)

        total_games = data["white"] + data["draws"] + data["black"]
        entries = []
        if total_games >= min_games:
            for m in data.get("moves", []):
                move_games = m["white"] + m["draws"] + m["black"]
                share = move_games / total_games
                if share >= min_share and move_games > 0:
                    move = chess.Move.from_uci(m["uci"])
                    raw_move = encode_polyglot_move(board, move)
                    weight = max(1, min(65535, int(round(share * 10000))))
                    entries.append((raw_move, weight, m["uci"]))

        nodes[key] = entries
        if len(nodes) % 25 == 0:
            print(f"Explored {len(nodes)} unique positions (current depth: {ply} ply)...", flush=True)
        maybe_save()

    for _raw_move, _weight, uci in entries:
        board.push(chess.Move.from_uci(uci))
        crawl(
            board, nodes, explored, min_share, min_games, max_ply,
            ratings, speeds, fetch, maybe_save, ply + 1,
        )
        board.pop()


def write_polyglot_bin(filename: str, nodes: dict):
    entries = []
    for key, moves in nodes.items():
        for raw_move, weight, _uci in moves:
            entries.append((key, raw_move, weight, 0))

    # Polyglot specification requires entries sorted strictly by uint64 Zobrist key
    entries.sort(key=lambda e: (e[0], -e[2]))

    with open(filename, "wb") as f:
        for key, raw_move, weight, learn in entries:
            f.write(struct.pack(">QHHI", key, raw_move, weight, learn))

    print(f"Done! Wrote {len(entries)} book moves across {len(nodes)} positions to {filename}", flush=True)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Build a Polyglot (.bin) opening book from the Lichess Opening Explorer API.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-o", "--output",
        default="lichess_10pct.bin",
        help="Output Polyglot .bin file path",
    )
    parser.add_argument(
        "-s", "--min-share",
        type=float,
        default=0.10,
        help="Minimum move frequency share at a position (0.0 to 1.0, e.g. 0.10 = 10%%)",
    )
    parser.add_argument(
        "-g", "--min-games",
        type=int,
        default=50,
        help="Minimum total games in a position required to continue expanding",
    )
    parser.add_argument(
        "-p", "--max-ply",
        type=int,
        default=24,
        help="Maximum tree depth in half-moves (plies)",
    )
    parser.add_argument(
        "-r", "--ratings",
        default="1600,1800,2000,2200,2500",
        help="Comma-separated Lichess rating brackets (400,1000,1200,1400,1600,1800,2000,2200,2500)",
    )
    parser.add_argument(
        "-t", "--speeds",
        default="blitz,rapid,classical",
        help="Comma-separated time controls (ultraBullet,bullet,blitz,rapid,classical,correspondence)",
    )
    parser.add_argument(
        "--fen",
        default=chess.STARTING_FEN,
        help="Starting position FEN (useful for building a repertoire for a specific opening)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Initial/minimum delay in seconds between API requests (adapts upward on 429s)",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Lichess API token (falls back to the LICHESS_API_TOKEN environment variable)",
    )
    parser.add_argument(
        "--checkpoint",
        default=None,
        help="Checkpoint file path (default: <output>.checkpoint.json)",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Ignore and overwrite any existing checkpoint",
    )
    return parser.parse_args()


def handle_sigterm(_signum, _frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_sigterm)
    args = parse_args()
    start_board = chess.Board(args.fen)
    checkpoint_path = args.checkpoint or f"{args.output}.checkpoint.json"
    config = {
        "fen": args.fen,
        "min_share": args.min_share,
        "min_games": args.min_games,
        "max_ply": args.max_ply,
        "ratings": args.ratings,
        "speeds": args.speeds,
    }

    if args.fresh and os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)

    nodes, pacing = load_checkpoint(checkpoint_path, config)
    explored = set()
    maybe_save = make_checkpoint_saver(checkpoint_path, config, nodes, pacing)

    print(f"Crawling Lichess explorer (min_share={args.min_share:.0%}, min_games={args.min_games}, max_ply={args.max_ply})...", flush=True)
    try:
        crawl(
            board=start_board,
            nodes=nodes,
            explored=explored,
            min_share=args.min_share,
            min_games=args.min_games,
            max_ply=args.max_ply,
            ratings=args.ratings,
            speeds=args.speeds,
            fetch=make_fetcher(args.token, args.delay, pacing),
            maybe_save=maybe_save,
        )
    except KeyboardInterrupt:
        maybe_save(force=True)
        print(f"Interrupted. Progress saved to {checkpoint_path}. Rerun to resume.", flush=True)
        sys.exit(130)

    write_polyglot_bin(args.output, nodes)
    if os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)

