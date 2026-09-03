"""
Perft (Performance Test) move tree traversal and move generator verification framework.
Provides perft recursion, perft divide, and detailed statistical leaf breakdown.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from engine.move import (
    is_capture,
    is_castling,
    is_en_passant,
    is_promotion,
    move_to_uci,
)
from engine.movegen import generate_legal_moves, is_in_check

if TYPE_CHECKING:
    from engine.board import Board


@dataclass(slots=True)
class PerftResults:
    """Detailed statistics accumulated during a perft run."""

    nodes: int = 0
    captures: int = 0
    en_passants: int = 0
    castles: int = 0
    promotions: int = 0
    checks: int = 0
    checkmates: int = 0

    def __add__(self, other: "PerftResults") -> "PerftResults":
        return PerftResults(
            nodes=self.nodes + other.nodes,
            captures=self.captures + other.captures,
            en_passants=self.en_passants + other.en_passants,
            castles=self.castles + other.castles,
            promotions=self.promotions + other.promotions,
            checks=self.checks + other.checks,
            checkmates=self.checkmates + other.checkmates,
        )


def perft(board: "Board", depth: int) -> int:
    """
    Recursively count all leaf nodes in the legal move tree to the specified depth.

    Args:
        board: The Board instance to evaluate.
        depth: The search depth in ply (half-moves).

    Returns:
        The total number of legal move paths (leaf nodes) at the target depth.
    """
    if depth <= 0:
        return 1

    moves = generate_legal_moves(board)
    if depth == 1:
        return len(moves)

    nodes = 0
    for move in moves:
        board.make_move(move)
        nodes += perft(board, depth - 1)
        board.unmake_move(move)

    return nodes


def perft_divide(board: "Board", depth: int) -> dict[str, int]:
    """
    Divide move counts at the root level for diagnosing move generation discrepancies.

    Args:
        board: The Board instance to evaluate.
        depth: The search depth in ply.

    Returns:
        A dictionary mapping UCI move strings to the count of resulting subnodes.
    """
    if depth < 1:
        return {}

    moves = generate_legal_moves(board)
    results: dict[str, int] = {}

    for move in moves:
        uci = move_to_uci(move)
        board.make_move(move)
        sub_nodes = perft(board, depth - 1) if depth > 1 else 1
        board.unmake_move(move)
        results[uci] = sub_nodes

    return results


def print_perft_divide(board: "Board", depth: int) -> int:
    """
    Run and pretty-print perft divide breakdown to stdout.

    Args:
        board: The Board instance to evaluate.
        depth: The search depth in ply.

    Returns:
        The total node count.
    """
    divide_map = perft_divide(board, depth)
    total_nodes = 0

    print(f"\n--- Perft Divide (Depth {depth}) ---")
    for uci, count in sorted(divide_map.items()):
        print(f"  {uci}: {count}")
        total_nodes += count
    print(f"\nTotal moves: {len(divide_map)}")
    print(f"Total nodes: {total_nodes}\n")

    return total_nodes


def perft_detailed(board: "Board", depth: int) -> PerftResults:
    """
    Compute comprehensive leaf-node breakdown (captures, en-passant, castles,
    promotions, checks, and checkmates) at target depth.

    Args:
        board: The Board instance to evaluate.
        depth: The search depth in ply.

    Returns:
        PerftResults instance containing cumulative statistics.
    """
    if depth <= 0:
        return PerftResults(nodes=1)

    moves = generate_legal_moves(board)

    if depth == 1:
        res = PerftResults()
        for move in moves:
            res.nodes += 1
            if is_capture(move):
                res.captures += 1
            if is_en_passant(move):
                res.en_passants += 1
            if is_castling(move):
                res.castles += 1
            if is_promotion(move):
                res.promotions += 1

            board.make_move(move)
            if is_in_check(board, board.side_to_move):
                res.checks += 1
                if len(generate_legal_moves(board)) == 0:
                    res.checkmates += 1
            board.unmake_move(move)

        return res

    accumulated = PerftResults()
    for move in moves:
        board.make_move(move)
        child_res = perft_detailed(board, depth - 1)
        accumulated += child_res
        board.unmake_move(move)

    return accumulated
