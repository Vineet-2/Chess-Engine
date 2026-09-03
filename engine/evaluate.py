"""
Static evaluation function: Material weights, Piece-Square Tables (PSTs),
Phase tapering (MiddleGame / EndGame interpolation), Bishop pair, and Pawn structure.
"""

from typing import Final

from engine.bitboard import bitboard_to_squares, count_bits
from engine.board import Board
from engine.types import (
    BISHOP,
    BLACK,
    KING,
    KNIGHT,
    PAWN,
    QUEEN,
    ROOK,
    WHITE,
    square_file,
    square_rank,
)

# Material Constants (Centipawns)
PIECE_VALUES_MG: Final[list[int]] = [100, 320, 330, 500, 900, 20000]
PIECE_VALUES_EG: Final[list[int]] = [120, 300, 330, 500, 900, 20000]

# Phase Weights for Tapered Evaluation (Total = 24)
PHASE_WEIGHTS: Final[list[int]] = [0, 1, 1, 2, 4, 0]
MAX_PHASE: Final[int] = 24

# Positional Bonuses
BISHOP_PAIR_BONUS_MG: Final[int] = 30
BISHOP_PAIR_BONUS_EG: Final[int] = 45
DOUBLED_PAWN_PENALTY: Final[int] = 15
ISOLATED_PAWN_PENALTY: Final[int] = 15

# Piece-Square Tables (LERF: a1=0 ... h8=63, White perspective)

# fmt: off
# PAWN PST (MG & EG)
PAWN_PST_MG: Final[list[int]] = [
      0,   0,   0,   0,   0,   0,   0,   0,
      5,  10,  10, -20, -20,  10,  10,   5,
      5,  -5, -10,   0,   0, -10,  -5,   5,
      0,   0,   0,  20,  20,   0,   0,   0,
      5,   5,  10,  25,  25,  10,   5,   5,
     10,  10,  20,  30,  30,  20,  10,  10,
     50,  50,  50,  50,  50,  50,  50,  50,
      0,   0,   0,   0,   0,   0,   0,   0,
]

PAWN_PST_EG: Final[list[int]] = [
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
     10,  10,  10,  10,  10,  10,  10,  10,
     20,  20,  20,  20,  20,  20,  20,  20,
     35,  35,  35,  35,  35,  35,  35,  35,
     55,  55,  55,  55,  55,  55,  55,  55,
     80,  80,  80,  80,  80,  80,  80,  80,
      0,   0,   0,   0,   0,   0,   0,   0,
]

# KNIGHT PST (MG & EG)
KNIGHT_PST_MG: Final[list[int]] = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

KNIGHT_PST_EG: Final[list[int]] = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -30, -10,   0,   0,   0,   0, -10, -30,
    -20,   0,  10,  10,  10,  10,   0, -20,
    -10,   5,  15,  20,  20,  15,   5, -10,
    -10,   5,  15,  20,  20,  15,   5, -10,
    -20,   0,  10,  10,  10,  10,   0, -20,
    -30, -10,   0,   0,   0,   0, -10, -30,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

# BISHOP PST (MG & EG)
BISHOP_PST_MG: Final[list[int]] = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   5,   0,   0,   0,   0,   5, -10,
    -10,  10,  10,  10,  10,  10,  10, -10,
    -10,   0,  10,  15,  15,  10,   0, -10,
    -10,   5,   5,  15,  15,   5,   5, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

BISHOP_PST_EG: Final[list[int]] = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

# ROOK PST (MG & EG)
ROOK_PST_MG: Final[list[int]] = [
      0,   0,   0,   5,   5,   0,   0,   0,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
      5,  10,  10,  10,  10,  10,  10,   5,
      0,   0,   0,   0,   0,   0,   0,   0,
]

ROOK_PST_EG: Final[list[int]] = [
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
     10,  10,  10,  10,  10,  10,  10,  10,
      0,   0,   0,   0,   0,   0,   0,   0,
]

# QUEEN PST (MG & EG)
QUEEN_PST_MG: Final[list[int]] = [
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   5,   0,   0,   0,   0, -10,
    -10,   5,   5,   5,   5,   5,   0, -10,
      0,   0,   5,   5,   5,   5,   0,  -5,
     -5,   0,   5,   5,   5,   5,   0,  -5,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]

QUEEN_PST_EG: Final[list[int]] = [
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
     -5,   0,   5,  10,  10,   5,   0,  -5,
     -5,   0,   5,  10,  10,   5,   0,  -5,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]

# KING PST (MG & EG)
KING_PST_MG: Final[list[int]] = [
     20,  30,  10,   0,   0,  10,  30,  20,
     20,  20,   0,   0,   0,   0,  20,  20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
]

KING_PST_EG: Final[list[int]] = [
    -50, -30, -30, -30, -30, -30, -30, -50,
    -30, -20,   0,   0,   0,   0, -20, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -30,   0,   0,   0,   0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
]
# fmt: on

PST_MG: Final[list[list[int]]] = [
    PAWN_PST_MG,
    KNIGHT_PST_MG,
    BISHOP_PST_MG,
    ROOK_PST_MG,
    QUEEN_PST_MG,
    KING_PST_MG,
]

PST_EG: Final[list[list[int]]] = [
    PAWN_PST_EG,
    KNIGHT_PST_EG,
    BISHOP_PST_EG,
    ROOK_PST_EG,
    QUEEN_PST_EG,
    KING_PST_EG,
]


def evaluate_pawn_structure(board: Board) -> tuple[int, int]:
    """
    Evaluate doubled pawns and isolated pawns.
    Returns (white_score, black_score).
    """
    scores = [0, 0]
    for color in (WHITE, BLACK):
        pawns_bb = board.pieces[PAWN] & board.colors[color]
        pawn_files = [0] * 8
        for sq in bitboard_to_squares(pawns_bb):
            f = square_file(sq)
            pawn_files[f] += 1

        # Penalties
        for f in range(8):
            count = pawn_files[f]
            if count > 1:
                # Doubled pawn penalty
                scores[color] -= (count - 1) * DOUBLED_PAWN_PENALTY

            if count > 0:
                # Check for isolated pawn (no friendly pawns on adjacent files)
                left_has = pawn_files[f - 1] > 0 if f > 0 else False
                right_has = pawn_files[f + 1] > 0 if f < 7 else False
                if not left_has and not right_has:
                    scores[color] -= count * ISOLATED_PAWN_PENALTY

    return scores[WHITE], scores[BLACK]


def evaluate(board: Board) -> int:
    """
    Compute static evaluation of the board state.
    Returns centipawn score relative to `board.side_to_move`:
      - Positive score indicates active player is winning.
      - Negative score indicates active player is losing.
      - 0 indicates a balanced position.
    """
    mg_score = 0
    eg_score = 0
    phase = 0

    # 1. Piece Material and PST evaluation
    for color in (WHITE, BLACK):
        sign = 1 if color == WHITE else -1
        color_bb = board.colors[color]

        for pt in range(6):
            pt_bb = board.pieces[pt] & color_bb
            if not pt_bb:
                continue

            for sq in bitboard_to_squares(pt_bb):
                # Phase
                phase += PHASE_WEIGHTS[pt]

                # Material
                mg_score += sign * PIECE_VALUES_MG[pt]
                eg_score += sign * PIECE_VALUES_EG[pt]

                # PST (rank-mirrored for Black: sq ^ 56)
                pst_sq = sq if color == WHITE else (sq ^ 56)
                mg_score += sign * PST_MG[pt][pst_sq]
                eg_score += sign * PST_EG[pt][pst_sq]

        # Bishop Pair Bonus
        bishop_count = count_bits(board.pieces[BISHOP] & color_bb)
        if bishop_count >= 2:
            mg_score += sign * BISHOP_PAIR_BONUS_MG
            eg_score += sign * BISHOP_PAIR_BONUS_EG

    # 2. Pawn Structure Penalties
    w_pawn_score, b_pawn_score = evaluate_pawn_structure(board)
    mg_score += w_pawn_score - b_pawn_score
    eg_score += w_pawn_score - b_pawn_score

    # 3. Game Phase Tapering (MiddleGame <-> EndGame interpolation)
    phase = min(MAX_PHASE, max(0, phase))
    score = (mg_score * phase + eg_score * (MAX_PHASE - phase)) // MAX_PHASE

    # 4. Return score relative to the side to move (Negamax convention)
    return score if board.side_to_move == WHITE else -score
