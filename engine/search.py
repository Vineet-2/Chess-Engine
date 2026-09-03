"""
Search algorithm pipeline: Negamax with Alpha-Beta pruning, Quiescence search,
Move Ordering (TT move, MVV-LVA, Killers, History), Iterative Deepening, and Time Control.
"""

import time
from dataclasses import dataclass, field
from typing import Callable, Final, Optional

from engine.board import Board
from engine.evaluate import evaluate
from engine.move import (
    FLAG_EP_CAPTURE,
    from_square,
    is_capture,
    is_promotion,
    move_to_uci,
    promotion_piece_type,
    to_square,
)
from engine.movegen import (
    generate_legal_moves,
    generate_pseudo_legal_moves,
    is_in_check,
)
from engine.tt import (
    MATE_SCORE,
    MATE_THRESHOLD,
    TT_EXACT,
    TT_LOWERBOUND,
    TT_UPPERBOUND,
    TranspositionTable,
)
from engine.types import (
    BISHOP,
    BLACK,
    KING,
    KNIGHT,
    PAWN,
    QUEEN,
    ROOK,
    WHITE,
    opponent,
)

# Search Constants
INFINITY: Final[int] = 100_000
MAX_PLY: Final[int] = 64

# Move Ordering Scoring Weights
SCORE_TT_MOVE: Final[int] = 10_000_000
SCORE_PROMO_QUEEN: Final[int] = 9_000_000
SCORE_CAPTURE_BASE: Final[int] = 1_000_000
SCORE_KILLER_1: Final[int] = 800_000
SCORE_KILLER_2: Final[int] = 700_000

# MVV-LVA piece values for ordering (Victim, Attacker)
MVV_VALUES: Final[list[int]] = [100, 320, 330, 500, 900, 20000]
LVA_VALUES: Final[list[int]] = [1, 2, 3, 4, 5, 6]


@dataclass
class SearchResult:
    """Detailed result of an iterative deepening search."""

    best_move: Optional[int]
    score: int
    depth: int
    nodes: int
    time_ms: float
    nps: int
    pv: list[int] = field(default_factory=list)

    @property
    def is_mate(self) -> bool:
        """Return True if the search score represents a forced checkmate."""
        return abs(self.score) >= MATE_THRESHOLD

    @property
    def mate_in_moves(self) -> Optional[int]:
        """Return moves until mate (+N for winning mate, -N for losing mate), or None."""
        if not self.is_mate:
            return None
        ply = MATE_SCORE - abs(self.score)
        moves = (ply + 1) // 2
        return moves if self.score > 0 else -moves


class Searcher:
    """
    Negamax searcher with Alpha-Beta pruning, Transposition Table,
    Quiescence search, Move Ordering, and Iterative Deepening.
    """

    def __init__(self, tt: Optional[TranspositionTable] = None) -> None:
        self.tt: TranspositionTable = tt if tt is not None else TranspositionTable()
        self.nodes: int = 0
        self.stopped: bool = False
        self.start_time: float = 0.0
        self.time_limit: Optional[float] = None
        self.root_best_move: Optional[int] = None

        # Killer Moves: 2 killers per ply
        self.killer_moves: list[list[Optional[int]]] = [[None, None] for _ in range(MAX_PLY)]
        # History Heuristic table: [color][from_sq][to_sq]
        self.history_table: list[list[list[int]]] = [
            [[0 for _ in range(64)] for _ in range(64)] for _ in range(2)
        ]

    def reset_heuristics(self) -> None:
        """Reset killer moves and history tables between independent searches."""
        self.killer_moves = [[None, None] for _ in range(MAX_PLY)]
        self.history_table = [[[0 for _ in range(64)] for _ in range(64)] for _ in range(2)]

    def record_killer(self, ply: int, move: int) -> None:
        """Record quiet move producing a beta cutoff in killer slots."""
        if ply < MAX_PLY:
            if self.killer_moves[ply][0] != move:
                self.killer_moves[ply][1] = self.killer_moves[ply][0]
                self.killer_moves[ply][0] = move

    def record_history(self, color: int, move: int, depth: int) -> None:
        """Increment history heuristic value for quiet move causing cutoff."""
        from_sq = from_square(move)
        to_sq = to_square(move)
        self.history_table[color][from_sq][to_sq] += depth * depth
        # Cap history values
        if self.history_table[color][from_sq][to_sq] > 500_000:
            self.history_table[color][from_sq][to_sq] = 500_000

    def check_time(self) -> None:
        """Check if time allocation has expired."""
        if self.time_limit is not None and (self.nodes & 2047) == 0:
            elapsed = time.perf_counter() - self.start_time
            if elapsed >= self.time_limit:
                self.stopped = True

    def score_move(
        self,
        board: Board,
        move: int,
        tt_move: Optional[int],
        ply: int,
    ) -> int:
        """Assign move ordering score to sort moves most promising first."""
        # 1. TT / Hash move
        if tt_move is not None and move == tt_move:
            return SCORE_TT_MOVE

        # 2. Queen Promotions
        promo = promotion_piece_type(move)
        if promo == QUEEN:
            return SCORE_PROMO_QUEEN

        # 3. Captures (MVV-LVA)
        if is_capture(move):
            from_sq = from_square(move)
            to_sq = to_square(move)
            attacker_pt = board.piece_type_at(from_sq) or PAWN

            if is_promotion(move):
                victim_pt = board.piece_type_at(to_sq) or PAWN
            elif move & 0xF000 == (FLAG_EP_CAPTURE << 12):
                victim_pt = PAWN
            else:
                victim_pt = board.piece_type_at(to_sq) or PAWN

            mvv_lva = (MVV_VALUES[victim_pt] * 10) - LVA_VALUES[attacker_pt]
            return SCORE_CAPTURE_BASE + mvv_lva

        # 4. Killer Moves
        if ply < MAX_PLY:
            if move == self.killer_moves[ply][0]:
                return SCORE_KILLER_1
            if move == self.killer_moves[ply][1]:
                return SCORE_KILLER_2

        # 5. History Heuristic for quiet moves
        from_sq = from_square(move)
        to_sq = to_square(move)
        return self.history_table[board.side_to_move][from_sq][to_sq]

    def quiescence(self, board: Board, alpha: int, beta: int, ply: int) -> int:
        """
        Quiescence Search: Evaluates tactical capture sequences recursively to prevent
        the horizon effect.
        """
        self.nodes += 1
        self.check_time()
        if self.stopped:
            return 0

        # Stand-pat static evaluation
        stand_pat = evaluate(board)
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        if ply >= MAX_PLY:
            return stand_pat

        # Generate capturing pseudo-legal moves
        pseudo_captures = generate_pseudo_legal_moves(board, captures_only=True)
        us = board.side_to_move

        # Filter legality and score
        legal_captures: list[tuple[int, int]] = []
        for move in pseudo_captures:
            board.make_move(move)
            if not is_in_check(board, us):
                score = self.score_move(board, move, None, ply)
                legal_captures.append((score, move))
            board.unmake_move(move)

        # Sort captures by MVV-LVA
        legal_captures.sort(key=lambda x: x[0], reverse=True)

        for _, move in legal_captures:
            board.make_move(move)
            score = -self.quiescence(board, -beta, -alpha, ply + 1)
            board.unmake_move(move)

            if self.stopped:
                return 0

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def negamax(
        self,
        board: Board,
        depth: int,
        alpha: int,
        beta: int,
        ply: int,
        is_root: bool = False,
    ) -> int:
        """
        Core Negamax search with Alpha-Beta pruning, TT probing, check extensions,
        and move ordering heuristics.
        """
        self.nodes += 1
        self.check_time()
        if self.stopped:
            return 0

        # Draw detection (threefold repetition, 50-move rule, insufficient material)
        if not is_root and board.is_draw():
            return 0

        # Transposition Table probe
        tt_score, tt_move = self.tt.probe(board.zobrist_key, depth, alpha, beta, ply)
        if not is_root and tt_score is not None:
            return tt_score

        in_check = is_in_check(board, board.side_to_move)

        # Check Extension: search deeper if in check
        if in_check:
            depth += 1

        # Leaf node reached: dive into Quiescence search
        if depth <= 0:
            return self.quiescence(board, alpha, beta, ply)

        if ply >= MAX_PLY:
            return evaluate(board)

        # Generate legal moves
        moves = generate_legal_moves(board)

        # Terminal state: Checkmate or Stalemate
        if not moves:
            if in_check:
                return -MATE_SCORE + ply  # Prioritize fastest checkmate
            return 0  # Stalemate draw

        # Move ordering
        scored_moves: list[tuple[int, int]] = []
        for move in moves:
            score = self.score_move(board, move, tt_move, ply)
            scored_moves.append((score, move))
        scored_moves.sort(key=lambda x: x[0], reverse=True)

        best_score = -INFINITY
        best_move: Optional[int] = None
        tt_flag = TT_UPPERBOUND

        for _, move in scored_moves:
            board.make_move(move)
            score = -self.negamax(board, depth - 1, -beta, -alpha, ply + 1)
            board.unmake_move(move)

            if self.stopped:
                return 0

            if score > best_score:
                best_score = score
                best_move = move

            if score > alpha:
                alpha = score
                tt_flag = TT_EXACT
                if is_root:
                    self.root_best_move = move

            if alpha >= beta:
                tt_flag = TT_LOWERBOUND
                # Update killer and history heuristics on quiet cutoff
                if not is_capture(move):
                    self.record_killer(ply, move)
                    self.record_history(board.side_to_move, move, depth)
                break

        # Store result in Transposition Table
        self.tt.store(board.zobrist_key, depth, best_score, tt_flag, best_move, ply)

        return best_score

    def extract_pv(self, board: Board, depth: int) -> list[int]:
        """Extract Principal Variation line by traversing TT best moves."""
        pv: list[int] = []
        visited_keys: set[int] = set()
        temp_board = board.copy()

        for _ in range(depth):
            if temp_board.zobrist_key in visited_keys:
                break
            visited_keys.add(temp_board.zobrist_key)

            entry = self.tt.table.get(temp_board.zobrist_key)
            if entry is None or entry.best_move is None:
                break

            move = entry.best_move
            # Verify move legality
            legal_moves = generate_legal_moves(temp_board)
            if move not in legal_moves:
                break

            pv.append(move)
            temp_board.make_move(move)

        return pv

    def search(
        self,
        board: Board,
        max_depth: int = 64,
        time_limit_ms: Optional[float] = None,
        info_callback: Optional[Callable[[SearchResult], None]] = None,
    ) -> SearchResult:
        """
        Execute Iterative Deepening search up to max_depth or time_limit_ms.

        Args:
            board: The root Board position.
            max_depth: Maximum search depth in plies.
            time_limit_ms: Maximum time in milliseconds (None for depth-only).
            info_callback: Optional callback invoked with SearchResult at each completed depth.

        Returns:
            The best SearchResult obtained.
        """
        self.nodes = 0
        self.stopped = False
        self.start_time = time.perf_counter()
        self.time_limit = (time_limit_ms / 1000.0) if time_limit_ms is not None else None
        self.root_best_move = None
        self.tt.new_search()
        self.reset_heuristics()

        legal_moves = generate_legal_moves(board)
        if not legal_moves:
            in_check = is_in_check(board, board.side_to_move)
            score = -MATE_SCORE if in_check else 0
            return SearchResult(
                best_move=None,
                score=score,
                depth=0,
                nodes=0,
                time_ms=0.0,
                nps=0,
                pv=[],
            )

        # Fallback best move if depth 1 fails prematurely
        self.root_best_move = legal_moves[0]
        final_result = SearchResult(
            best_move=self.root_best_move,
            score=0,
            depth=0,
            nodes=0,
            time_ms=0.0,
            nps=0,
            pv=[self.root_best_move],
        )

        for current_depth in range(1, max_depth + 1):
            score = self.negamax(
                board=board,
                depth=current_depth,
                alpha=-INFINITY,
                beta=INFINITY,
                ply=0,
                is_root=True,
            )

            if self.stopped and current_depth > 1:
                break

            elapsed_ms = (time.perf_counter() - self.start_time) * 1000.0
            nps = int(self.nodes / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0
            pv = self.extract_pv(board, current_depth)
            best_move = self.root_best_move or (pv[0] if pv else legal_moves[0])

            final_result = SearchResult(
                best_move=best_move,
                score=score,
                depth=current_depth,
                nodes=self.nodes,
                time_ms=elapsed_ms,
                nps=nps,
                pv=pv,
            )

            if info_callback is not None:
                info_callback(final_result)

            # Check if forced mate found
            if abs(score) >= MATE_THRESHOLD:
                break

            # Time limit check for next iteration
            if self.time_limit is not None:
                elapsed = time.perf_counter() - self.start_time
                # If more than 50% of time used, do not start next depth
                if elapsed >= (self.time_limit * 0.5):
                    break

        return final_result
