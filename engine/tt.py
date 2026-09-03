"""
Transposition Table (TT) with Zobrist key hashing, score normalization for checkmates,
and replacement schemes.
"""

from dataclasses import dataclass
from typing import Final, Optional

# Node bound types
TT_EXACT: Final[int] = 0        # PV-node: exact evaluation
TT_LOWERBOUND: Final[int] = 1   # Cut-node: beta cutoff (score >= beta)
TT_UPPERBOUND: Final[int] = 2   # All-node: fail-low (score <= alpha)

# Mate score thresholds for ply-relative adjustments
MATE_SCORE: Final[int] = 30000
MATE_THRESHOLD: Final[int] = 29000


@dataclass(slots=True)
class TTEntry:
    """Entry stored in the Transposition Table."""

    key: int
    depth: int
    score: int
    flag: int
    best_move: Optional[int]
    age: int


class TranspositionTable:
    """
    Transposition Table indexed by 64-bit Zobrist keys.
    Supports mate score normalization relative to root ply and age-based replacement.
    """

    def __init__(self, max_entries: int = 1_000_000) -> None:
        self.table: dict[int, TTEntry] = {}
        self.max_entries: int = max_entries
        self.generation: int = 0

    def clear(self) -> None:
        """Clear all entries in the table."""
        self.table.clear()
        self.generation = 0

    def new_search(self) -> None:
        """Increment generation counter before starting a new search."""
        self.generation += 1

    @staticmethod
    def score_to_tt(score: int, ply: int) -> int:
        """Adjust mate score from ply-relative to root-relative for storage."""
        if score >= MATE_THRESHOLD:
            return score + ply
        if score <= -MATE_THRESHOLD:
            return score - ply
        return score

    @staticmethod
    def score_from_tt(score: int, ply: int) -> int:
        """Adjust mate score from root-relative to ply-relative upon retrieval."""
        if score >= MATE_THRESHOLD:
            return score - ply
        if score <= -MATE_THRESHOLD:
            return score + ply
        return score

    def probe(
        self, key: int, depth: int, alpha: int, beta: int, ply: int
    ) -> tuple[Optional[int], Optional[int]]:
        """
        Probe TT for a match.

        Returns:
            (cutoff_score, best_move):
            - cutoff_score is the valid score if bounds match; otherwise None.
            - best_move is the stored move (if any) for move ordering.
        """
        entry = self.table.get(key)
        if entry is None:
            return None, None

        best_move = entry.best_move

        # Depth sufficiency check for score cutoff
        if entry.depth >= depth:
            score = self.score_from_tt(entry.score, ply)

            if entry.flag == TT_EXACT:
                return score, best_move
            if entry.flag == TT_LOWERBOUND and score >= beta:
                return score, best_move
            if entry.flag == TT_UPPERBOUND and score <= alpha:
                return score, best_move

        return None, best_move

    def store(
        self,
        key: int,
        depth: int,
        score: int,
        flag: int,
        best_move: Optional[int],
        ply: int,
    ) -> None:
        """
        Store or update an entry in the TT.
        Employs depth-preferred + aging replacement.
        """
        existing = self.table.get(key)

        # Replacement condition: replace if slot empty, from older generation, or deeper depth
        if (
            existing is None
            or existing.age != self.generation
            or depth >= existing.depth
        ):
            # If replacing an existing entry without a move, preserve the old best move if available
            stored_move = best_move if best_move is not None else (existing.best_move if existing else None)

            # Eviction if table is full
            if existing is None and len(self.table) >= self.max_entries:
                # Evict an older entry
                self.table.pop(next(iter(self.table)))

            self.table[key] = TTEntry(
                key=key,
                depth=depth,
                score=self.score_to_tt(score, ply),
                flag=flag,
                best_move=stored_move,
                age=self.generation,
            )
