"""
16-bit Move encoding, flag definitions, extractors, and UCI conversions.

Move bit layout (16-bit unsigned integer):
  Bits  0..5:  from_square (0..63)
  Bits  6..11: to_square   (0..63)
  Bits 12..15: move flags (4 bits)
"""

from typing import TYPE_CHECKING, Final, Optional

from engine.types import (
    BISHOP,
    KNIGHT,
    PIECE_CHARS,
    QUEEN,
    ROOK,
    SQUARE_MAP,
    SQUARES,
    square_name,
)

if TYPE_CHECKING:
    from engine.board import Board

# Move Flags (4-bit nibble: 0..15)
FLAG_QUIET: Final[int] = 0               # 0000 - Regular non-capture
FLAG_DOUBLE_PAWN_PUSH: Final[int] = 1   # 0001 - Double pawn push (creates EP square)
FLAG_KING_CASTLE: Final[int] = 2        # 0010 - Kingside castling
FLAG_QUEEN_CASTLE: Final[int] = 3       # 0011 - Queenside castling
FLAG_CAPTURE: Final[int] = 4            # 0100 - Normal capture
FLAG_EP_CAPTURE: Final[int] = 5         # 0101 - En passant capture

# Promotions: Bits 12-13 indicate promo (value >= 8), bits 14-15 indicate piece/capture
FLAG_PROMO_KNIGHT: Final[int] = 8       # 1000 - Promotion to Knight
FLAG_PROMO_BISHOP: Final[int] = 9       # 1001 - Promotion to Bishop
FLAG_PROMO_ROOK: Final[int] = 10        # 1010 - Promotion to Rook
FLAG_PROMO_QUEEN: Final[int] = 11       # 1011 - Promotion to Queen

FLAG_PROMO_CAP_KNIGHT: Final[int] = 12  # 1100 - Promotion-capture to Knight
FLAG_PROMO_CAP_BISHOP: Final[int] = 13  # 1101 - Promotion-capture to Bishop
FLAG_PROMO_CAP_ROOK: Final[int] = 14    # 1110 - Promotion-capture to Rook
FLAG_PROMO_CAP_QUEEN: Final[int] = 15   # 1111 - Promotion-capture to Queen

# Bitmasks and Shifts for 16-bit packed moves
FROM_SQ_MASK: Final[int] = 0x3F         # 6 bits (0b111111)
TO_SQ_MASK: Final[int] = 0x3F           # 6 bits (0b111111)
FLAGS_MASK: Final[int] = 0x0F           # 4 bits (0b1111)

TO_SQ_SHIFT: Final[int] = 6
FLAGS_SHIFT: Final[int] = 12

# Mapping from promotion flag to piece type
PROMOTION_FLAG_TO_PIECE: Final[dict[int, int]] = {
    FLAG_PROMO_KNIGHT: KNIGHT,
    FLAG_PROMO_BISHOP: BISHOP,
    FLAG_PROMO_ROOK: ROOK,
    FLAG_PROMO_QUEEN: QUEEN,
    FLAG_PROMO_CAP_KNIGHT: KNIGHT,
    FLAG_PROMO_CAP_BISHOP: BISHOP,
    FLAG_PROMO_CAP_ROOK: ROOK,
    FLAG_PROMO_CAP_QUEEN: QUEEN,
}

# Mapping from (piece_type, is_capture) to promotion flag
PIECE_TO_PROMO_FLAG: Final[dict[tuple[int, bool], int]] = {
    (KNIGHT, False): FLAG_PROMO_KNIGHT,
    (BISHOP, False): FLAG_PROMO_BISHOP,
    (ROOK, False): FLAG_PROMO_ROOK,
    (QUEEN, False): FLAG_PROMO_QUEEN,
    (KNIGHT, True): FLAG_PROMO_CAP_KNIGHT,
    (BISHOP, True): FLAG_PROMO_CAP_BISHOP,
    (ROOK, True): FLAG_PROMO_CAP_ROOK,
    (QUEEN, True): FLAG_PROMO_CAP_QUEEN,
}


def encode_move(from_sq: int, to_sq: int, flags: int = FLAG_QUIET) -> int:
    """Pack from_sq, to_sq, and flags into a 16-bit integer."""
    return (from_sq & FROM_SQ_MASK) | ((to_sq & TO_SQ_MASK) << TO_SQ_SHIFT) | ((flags & FLAGS_MASK) << FLAGS_SHIFT)


def from_square(move: int) -> int:
    """Extract from_square (0..63) from packed move."""
    return move & FROM_SQ_MASK


def to_square(move: int) -> int:
    """Extract to_square (0..63) from packed move."""
    return (move >> TO_SQ_SHIFT) & TO_SQ_MASK


def move_flags(move: int) -> int:
    """Extract 4-bit move flags from packed move."""
    return (move >> FLAGS_SHIFT) & FLAGS_MASK


def is_capture(move: int) -> bool:
    """Return True if move is a capture (normal, EP, or promotion-capture)."""
    flags = move_flags(move)
    return (flags & FLAG_CAPTURE) != 0 or flags == FLAG_EP_CAPTURE


def is_en_passant(move: int) -> bool:
    """Return True if move is an en passant capture."""
    return move_flags(move) == FLAG_EP_CAPTURE


def is_castling(move: int) -> bool:
    """Return True if move is a castling move (kingside or queenside)."""
    flags = move_flags(move)
    return flags == FLAG_KING_CASTLE or flags == FLAG_QUEEN_CASTLE


def is_promotion(move: int) -> bool:
    """Return True if move is a pawn promotion (quiet or capture)."""
    return move_flags(move) >= FLAG_PROMO_KNIGHT


def promotion_piece_type(move: int) -> Optional[int]:
    """Return piece type promoted to (KNIGHT, BISHOP, ROOK, QUEEN), or None."""
    flags = move_flags(move)
    return PROMOTION_FLAG_TO_PIECE.get(flags, None)


def move_to_uci(move: int) -> str:
    """Convert packed move into standard UCI notation (e.g. 'e2e4', 'e7e8q')."""
    from_sq = from_square(move)
    to_sq = to_square(move)
    uci = f"{square_name(from_sq)}{square_name(to_sq)}"
    promo = promotion_piece_type(move)
    if promo is not None:
        uci += PIECE_CHARS[promo].lower()
    return uci


def move_from_uci(board: "Board", uci_str: str) -> Optional[int]:
    """
    Parse a UCI move string (e.g. 'e2e4', 'e7e8q') against current board legal moves.
    Returns the 16-bit move integer, or None if invalid/illegal.
    """
    from engine.movegen import generate_legal_moves

    clean_str = uci_str.strip().lower()
    if len(clean_str) not in (4, 5):
        return None

    from_name = clean_str[0:2]
    to_name = clean_str[2:4]
    promo_char = clean_str[4] if len(clean_str) == 5 else None

    if from_name not in SQUARE_MAP or to_name not in SQUARE_MAP:
        return None

    target_from = SQUARE_MAP[from_name]
    target_to = SQUARE_MAP[to_name]

    legal_moves = generate_legal_moves(board)
    for move in legal_moves:
        if from_square(move) == target_from and to_square(move) == target_to:
            if promo_char is not None:
                promo_type = promotion_piece_type(move)
                if promo_type is not None and PIECE_CHARS[promo_type].lower() == promo_char:
                    return move
            else:
                if not is_promotion(move):
                    return move

    return None
