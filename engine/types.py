"""
Core types, constants, and mapping utilities for the chess engine.
"""

from typing import Final, Optional

# Color Definitions
WHITE: Final[int] = 0
BLACK: Final[int] = 1
COLORS: Final[tuple[int, int]] = (WHITE, BLACK)
COLOR_NAMES: Final[tuple[str, str]] = ("White", "Black")


def opponent(color: int) -> int:
    """Return the opponent color (WHITE -> BLACK, BLACK -> WHITE)."""
    return color ^ 1


# Piece Type Definitions
PAWN: Final[int] = 0
KNIGHT: Final[int] = 1
BISHOP: Final[int] = 2
ROOK: Final[int] = 3
QUEEN: Final[int] = 4
KING: Final[int] = 5

NUM_PIECE_TYPES: Final[int] = 6
PIECE_TYPES: Final[tuple[int, ...]] = (PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING)
PIECE_NAMES: Final[tuple[str, ...]] = (
    "Pawn",
    "Knight",
    "Bishop",
    "Rook",
    "Queen",
    "King",
)
PIECE_CHARS: Final[list[str]] = ["P", "N", "B", "R", "Q", "K"]

PIECE_CHAR_TO_TYPE: Final[dict[str, int]] = {
    "p": PAWN,
    "n": KNIGHT,
    "b": BISHOP,
    "r": ROOK,
    "q": QUEEN,
    "k": KING,
}

TYPE_TO_PIECE_CHAR: Final[dict[int, str]] = {
    PAWN: "p",
    KNIGHT: "n",
    BISHOP: "b",
    ROOK: "r",
    QUEEN: "q",
    KING: "k",
}

UNICODE_PIECES: Final[dict[int, list[str]]] = {
    WHITE: ["♙", "♘", "♗", "♖", "♕", "♔"],
    BLACK: ["♟", "♞", "♝", "♜", "♛", "♚"],
}

# Castling Bitflags (4-bit mask)
WHITE_OO: Final[int] = 1 << 0   # 1  - White Kingside
WHITE_OOO: Final[int] = 1 << 1  # 2  - White Queenside
BLACK_OO: Final[int] = 1 << 2   # 4  - Black Kingside
BLACK_OOO: Final[int] = 1 << 3  # 8  - Black Queenside

CASTLE_WHITE: Final[int] = WHITE_OO | WHITE_OOO   # 3
CASTLE_BLACK: Final[int] = BLACK_OO | BLACK_OOO   # 12
CASTLE_ALL: Final[int] = CASTLE_WHITE | CASTLE_BLACK  # 15

# Square Names and Coordinates (LERF: Little-Endian Rank-File, A1 = 0 ... H8 = 63)
SQUARES: Final[list[str]] = [
    f"{f}{r}" for r in range(1, 9) for f in ["a", "b", "c", "d", "e", "f", "g", "h"]
]
SQUARE_MAP: Final[dict[str, int]] = {name: idx for idx, name in enumerate(SQUARES)}

# Named Square Constants (0 to 63)
A1, B1, C1, D1, E1, F1, G1, H1 = range(0, 8)
A2, B2, C2, D2, E2, F2, G2, H2 = range(8, 16)
A3, B3, C3, D3, E3, F3, G3, H3 = range(16, 24)
A4, B4, C4, D4, E4, F4, G4, H4 = range(24, 32)
A5, B5, C5, D5, E5, F5, G5, H5 = range(32, 40)
A6, B6, C6, D6, E6, F6, G6, H6 = range(40, 48)
A7, B7, C7, D7, E7, F7, G7, H7 = range(48, 56)
A8, B8, C8, D8, E8, F8, G8, H8 = range(56, 64)


def square_name(sq: Optional[int]) -> str:
    """Return algebraic square name (e.g. 'e4') or '-' if None."""
    if sq is None or not (0 <= sq < 64):
        return "-"
    return SQUARES[sq]


def square_index(name: str) -> Optional[int]:
    """Return square index (0..63) from algebraic name, or None if invalid."""
    return SQUARE_MAP.get(name.lower(), None)


def square_rank(sq: int) -> int:
    """Return 0-indexed rank (0 for rank 1, 7 for rank 8)."""
    return sq >> 3


def square_file(sq: int) -> int:
    """Return 0-indexed file (0 for file a, 7 for file h)."""
    return sq & 7


def make_square(file: int, rank: int) -> int:
    """Construct square index (0..63) from 0-indexed file and rank."""
    return (rank << 3) | file


# Rank Bitboards
RANK_1: Final[int] = 0x00000000000000FF
RANK_2: Final[int] = RANK_1 << 8
RANK_3: Final[int] = RANK_1 << 16
RANK_4: Final[int] = RANK_1 << 24
RANK_5: Final[int] = RANK_1 << 32
RANK_6: Final[int] = RANK_1 << 40
RANK_7: Final[int] = RANK_1 << 48
RANK_8: Final[int] = RANK_1 << 56
RANKS: Final[tuple[int, ...]] = (
    RANK_1, RANK_2, RANK_3, RANK_4, RANK_5, RANK_6, RANK_7, RANK_8
)

# File Bitboards
FILE_A: Final[int] = 0x0101010101010101
FILE_B: Final[int] = FILE_A << 1
FILE_C: Final[int] = FILE_A << 2
FILE_D: Final[int] = FILE_A << 3
FILE_E: Final[int] = FILE_A << 4
FILE_F: Final[int] = FILE_A << 5
FILE_G: Final[int] = FILE_A << 6
FILE_H: Final[int] = FILE_A << 7
FILES: Final[tuple[int, ...]] = (
    FILE_A, FILE_B, FILE_C, FILE_D, FILE_E, FILE_F, FILE_G, FILE_H
)

# Castling Rights Update Table (for updating castling rights after moves)
CASTLING_RIGHTS_UPDATE: Final[list[int]] = [15] * 64
CASTLING_RIGHTS_UPDATE[A1] = 15 & ~WHITE_OOO
CASTLING_RIGHTS_UPDATE[H1] = 15 & ~WHITE_OO
CASTLING_RIGHTS_UPDATE[E1] = 15 & ~CASTLE_WHITE
CASTLING_RIGHTS_UPDATE[A8] = 15 & ~BLACK_OOO
CASTLING_RIGHTS_UPDATE[H8] = 15 & ~BLACK_OO
CASTLING_RIGHTS_UPDATE[E8] = 15 & ~CASTLE_BLACK
