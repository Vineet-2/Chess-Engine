"""
Perft performance benchmark suite.
Measures move generation speed in Nodes Per Second (NPS) across standardized positions.
"""

import sys
import time
from pathlib import Path
from typing import NamedTuple

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.board import Board
from engine.perft import perft


class BenchmarkSuite(NamedTuple):
    name: str
    fen: str
    depth: int
    expected_nodes: int


BENCHMARK_POSITIONS: list[BenchmarkSuite] = [
    BenchmarkSuite(
        name="Position 1 (Startpos)",
        fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        depth=4,
        expected_nodes=197_281,
    ),
    BenchmarkSuite(
        name="Position 2 (Kiwipete)",
        fen="r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        depth=3,
        expected_nodes=97_862,
    ),
    BenchmarkSuite(
        name="Position 3 (Endgame)",
        fen="8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        depth=4,
        expected_nodes=43_238,
    ),
    BenchmarkSuite(
        name="Position 4 (Discovered Checks)",
        fen="r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        depth=4,
        expected_nodes=422_333,
    ),
    BenchmarkSuite(
        name="Position 5 (Talkchess)",
        fen="rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        depth=3,
        expected_nodes=62_379,
    ),
    BenchmarkSuite(
        name="Position 6 (Quiet Middlegame)",
        fen="r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        depth=3,
        expected_nodes=89_890,
    ),
]


def run_benchmark() -> None:
    """Run all benchmarks and display detailed timing and NPS results."""
    print("=" * 80)
    print("CHESS ENGINE MOVE GENERATION PERFT BENCHMARK")
    print("=" * 80)
    print(f"{'Position Name':<28} | {'Depth':<5} | {'Nodes':<10} | {'Time (s)':<9} | {'NPS':<10} | {'Status':<6}")
    print("-" * 80)

    total_nodes = 0
    total_time = 0.0
    all_passed = True

    for pos in BENCHMARK_POSITIONS:
        board = Board(pos.fen)
        start = time.perf_counter()
        nodes = perft(board, pos.depth)
        elapsed = time.perf_counter() - start

        passed = (nodes == pos.expected_nodes)
        if not passed:
            all_passed = False

        status = "PASS" if passed else "FAIL"
        nps = int(nodes / elapsed) if elapsed > 0 else 0

        total_nodes += nodes
        total_time += elapsed

        print(
            f"{pos.name:<28} | "
            f"{pos.depth:<5} | "
            f"{nodes:<10,d} | "
            f"{elapsed:<9.4f} | "
            f"{nps:<10,d} | "
            f"{status:<6}"
        )

    overall_nps = int(total_nodes / total_time) if total_time > 0 else 0
    print("=" * 80)
    print(
        f"{'TOTAL / OVERALL':<28} | "
        f"{'-':<5} | "
        f"{total_nodes:<10,d} | "
        f"{total_time:<9.4f} | "
        f"{overall_nps:<10,d} | "
        f"{'PASS' if all_passed else 'FAIL':<6}"
    )
    print("=" * 80)

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    run_benchmark()
