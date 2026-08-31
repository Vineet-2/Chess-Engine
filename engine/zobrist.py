"""
Deterministic Zobrist hashing for board state representation,
transposition table indexing, and O(1) threefold repetition detection.
"""

import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from engine.board import Board

# Fixed PRNG seed for deterministic 64-bit Zobrist keys across engine runs
_ZOBRIST_SEED = 1070372

_rng = random.Random(_ZOBRIST_SEED)


def _random_u64() -> int:
    return _rng.getrandbits(64)


# 6 Piece types x 2 Colors x 64 Squares
PIECE_KEYS: list[list[list[int]]] = [
    [[_random_u64() for _ in range(64)] for _ in range(2)] for _ in range(6)
]

# 16 Castling rights combinations (0..15)
CASTLING_KEYS: list[int] = [_random_u64() for _ in range(16)]

# 8 En Passant files (0..7 for files a..h)
EP_KEYS: list[int] = [_random_u64() for _ in range(8)]

# Side to move key (XORed when Black to move)
SIDE_KEY: int = _random_u64()


def compute_zobrist(board: "Board") -> int:
    """
    Compute the full 64-bit Zobrist key from scratch for a given board state.
    Used for board initialization and consistency assertions.
    """
    from engine.bitboard import bitboard_to_squares
    from engine.types import BLACK, WHITE

    key = 0

    # 1. Piece positions
    for pt in range(6):
        w_bb = board.pieces[pt] & board.colors[WHITE]
        for sq in bitboard_to_squares(w_bb):
            key ^= PIECE_KEYS[pt][WHITE][sq]

        b_bb = board.pieces[pt] & board.colors[BLACK]
        for sq in bitboard_to_squares(b_bb):
            key ^= PIECE_KEYS[pt][BLACK][sq]

    # 2. Side to move (only if BLACK)
    if board.side_to_move == BLACK:
        key ^= SIDE_KEY

    # 3. Castling rights
    key ^= CASTLING_KEYS[board.castling_rights & 0xF]

    # 4. En passant (only if an en passant square is set)
    if board.en_passant is not None:
        file = board.en_passant & 7
        key ^= EP_KEYS[file]

    return key
