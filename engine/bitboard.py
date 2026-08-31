"""
Bitboard primitives, square masks, and bit manipulation intrinsics.
"""

from typing import Final, Iterator

# Precomputed square bitboards: SQUARE_BB[sq] == 1 << sq
SQUARE_BB: Final[list[int]] = [1 << sq for sq in range(64)]

# Constant Bitboards
ALL_SQUARES_BB: Final[int] = 0xFFFFFFFFFFFFFFFF
EMPTY_BB: Final[int] = 0


def set_bit(bb: int, sq: int) -> int:
    """Set bit at square `sq` to 1."""
    return bb | SQUARE_BB[sq]


def clear_bit(bb: int, sq: int) -> int:
    """Clear bit at square `sq` to 0."""
    return bb & ~SQUARE_BB[sq]


def get_bit(bb: int, sq: int) -> bool:
    """Return True if bit at square `sq` is 1, else False."""
    return bool((bb >> sq) & 1)


def toggle_bit(bb: int, sq: int) -> int:
    """Toggle bit at square `sq`."""
    return bb ^ SQUARE_BB[sq]


def count_bits(bb: int) -> int:
    """Return the number of set bits (population count / Hamming weight)."""
    return bb.bit_count()


def get_lsb(bb: int) -> int:
    """Return index of least significant 1-bit (0..63), or -1 if bitboard is 0."""
    if not bb:
        return -1
    return (bb & -bb).bit_length() - 1


def get_msb(bb: int) -> int:
    """Return index of most significant 1-bit (0..63), or -1 if bitboard is 0."""
    if not bb:
        return -1
    return bb.bit_length() - 1


def pop_lsb(bb: int) -> tuple[int, int]:
    """
    Extract the LSB square and return (lsb_square, remaining_bitboard).
    If bb is 0, returns (-1, 0).
    """
    if not bb:
        return -1, 0
    lsb = (bb & -bb).bit_length() - 1
    return lsb, bb & (bb - 1)


def bitboard_to_squares(bb: int) -> Iterator[int]:
    """Iterate through all square indices (0..63) where bits are set to 1."""
    while bb:
        lsb = (bb & -bb).bit_length() - 1
        yield lsb
        bb &= bb - 1


def print_bitboard(bb: int) -> str:
    """Render a 64-bit integer bitboard into an 8x8 ASCII grid string."""
    lines = ["\n  +---+---+---+---+---+---+---+---+"]
    for rank in range(7, -1, -1):
        row = [f"{rank + 1} |"]
        for file in range(8):
            sq = rank * 8 + file
            bit = "1" if get_bit(bb, sq) else "."
            row.append(f" {bit} |")
        lines.append("".join(row))
        lines.append("  +---+---+---+---+---+---+---+---+")
    lines.append("    a   b   c   d   e   f   g   h")
    lines.append(f"  Bitboard: 0x{bb:016X} ({bb})\n")
    return "\n".join(lines)
