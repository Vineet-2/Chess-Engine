"""
Chess Engine Entry Point.
Supports UCI communication protocol mode, CLI benchmarks, and developer debug utilities.
"""

import argparse
import sys
from pathlib import Path

# Ensure engine package is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.board import Board, STARTING_FEN
from engine.evaluate import evaluate
from engine.perft import print_perft_divide
from engine.uci import ENGINE_NAME, ENGINE_VERSION, UCIEngine, uci_loop


def main() -> None:
    """Parse CLI arguments and dispatch execution."""
    parser = argparse.ArgumentParser(
        description=f"{ENGINE_NAME} v{ENGINE_VERSION} - A modular Bitboard Chess Engine in Python",
    )
    parser.add_argument(
        "--uci",
        action="store_true",
        help="Run in UCI protocol mode (default if no other mode is specified)",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run the Move Generation Perft benchmark suite",
    )
    parser.add_argument(
        "--perft",
        type=int,
        metavar="DEPTH",
        help="Run perft divide to the specified depth on current or specified FEN",
    )
    parser.add_argument(
        "--fen",
        type=str,
        default=STARTING_FEN,
        help="Custom FEN string for --perft or --eval (default: standard starting position)",
    )
    parser.add_argument(
        "--eval",
        action="store_true",
        help="Evaluate static score of the given FEN and exit",
    )

    args = parser.parse_args()

    # 1. Benchmark Suite
    if args.bench:
        from benchmarks.bench_perft import run_benchmark
        run_benchmark()
        return

    # 2. Perft Mode
    if args.perft is not None:
        board = Board(args.fen)
        print(f"Running Perft at depth {args.perft}...")
        print(f"FEN: {args.fen}")
        print_perft_divide(board, args.perft)
        return

    # 3. Static Eval Mode
    if args.eval:
        board = Board(args.fen)
        score = evaluate(board)
        print(f"\nPosition:")
        print(board)
        print(f"Static evaluation: {score} centipawns ({'White' if board.side_to_move == 0 else 'Black'} to move)\n")
        return

    # 4. Default: UCI Protocol Mode
    uci_loop()


if __name__ == "__main__":
    main()
