"""
Unit tests for bit manipulation primitives and coordinate conversions.
"""

import sys
import unittest
from pathlib import Path

# Ensure engine package is importable when running directly as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.bitboard import (
    ALL_SQUARES_BB,
    EMPTY_BB,
    SQUARE_BB,
    bitboard_to_squares,
    clear_bit,
    count_bits,
    get_bit,
    get_lsb,
    get_msb,
    pop_lsb,
    set_bit,
    toggle_bit,
)
from engine.types import (
    A1,
    A8,
    E4,
    FILE_A,
    FILE_H,
    H1,
    H8,
    RANK_1,
    RANK_8,
    make_square,
    opponent,
    square_file,
    square_index,
    square_name,
    square_rank,
    WHITE,
    BLACK,
)


class TestBitboard(unittest.TestCase):
    def test_square_constants_and_mapping(self):
        self.assertEqual(A1, 0)
        self.assertEqual(H1, 7)
        self.assertEqual(A8, 56)
        self.assertEqual(H8, 63)
        self.assertEqual(E4, 28)

        self.assertEqual(square_name(0), "a1")
        self.assertEqual(square_name(63), "h8")
        self.assertEqual(square_name(28), "e4")
        self.assertEqual(square_name(None), "-")

        self.assertEqual(square_index("a1"), 0)
        self.assertEqual(square_index("h8"), 63)
        self.assertEqual(square_index("E4"), 28)
        self.assertIsNone(square_index("z9"))

    def test_rank_and_file_helpers(self):
        for sq in range(64):
            rank = square_rank(sq)
            file = square_file(sq)
            self.assertEqual(make_square(file, rank), sq)
            self.assertTrue(0 <= rank < 8)
            self.assertTrue(0 <= file < 8)

    def test_set_clear_get_bit(self):
        bb = EMPTY_BB
        self.assertFalse(get_bit(bb, E4))

        bb = set_bit(bb, E4)
        self.assertTrue(get_bit(bb, E4))
        self.assertEqual(bb, 1 << E4)

        bb = set_bit(bb, A1)
        self.assertTrue(get_bit(bb, A1))
        self.assertTrue(get_bit(bb, E4))

        bb = clear_bit(bb, E4)
        self.assertFalse(get_bit(bb, E4))
        self.assertTrue(get_bit(bb, A1))
        self.assertEqual(bb, 1 << A1)

    def test_toggle_bit(self):
        bb = EMPTY_BB
        bb = toggle_bit(bb, H8)
        self.assertTrue(get_bit(bb, H8))
        bb = toggle_bit(bb, H8)
        self.assertFalse(get_bit(bb, H8))

    def test_count_bits(self):
        self.assertEqual(count_bits(EMPTY_BB), 0)
        self.assertEqual(count_bits(ALL_SQUARES_BB), 64)
        self.assertEqual(count_bits(RANK_1), 8)
        self.assertEqual(count_bits(FILE_A), 8)
        self.assertEqual(count_bits((1 << A1) | (1 << H8) | (1 << E4)), 3)

    def test_get_lsb_and_msb(self):
        self.assertEqual(get_lsb(0), -1)
        self.assertEqual(get_msb(0), -1)

        bb = (1 << 5) | (1 << 42)
        self.assertEqual(get_lsb(bb), 5)
        self.assertEqual(get_msb(bb), 42)

        self.assertEqual(get_lsb(1 << 0), 0)
        self.assertEqual(get_lsb(1 << 63), 63)
        self.assertEqual(get_msb(1 << 63), 63)

    def test_pop_lsb(self):
        bb = (1 << 3) | (1 << 17) | (1 << 55)

        sq1, bb = pop_lsb(bb)
        self.assertEqual(sq1, 3)
        self.assertEqual(count_bits(bb), 2)

        sq2, bb = pop_lsb(bb)
        self.assertEqual(sq2, 17)
        self.assertEqual(count_bits(bb), 1)

        sq3, bb = pop_lsb(bb)
        self.assertEqual(sq3, 55)
        self.assertEqual(bb, 0)

        sq4, bb = pop_lsb(bb)
        self.assertEqual(sq4, -1)
        self.assertEqual(bb, 0)

    def test_bitboard_to_squares(self):
        squares = [0, 7, 28, 56, 63]
        bb = 0
        for sq in squares:
            bb |= SQUARE_BB[sq]

        extracted = list(bitboard_to_squares(bb))
        self.assertEqual(extracted, squares)

    def test_opponent_color(self):
        self.assertEqual(opponent(WHITE), BLACK)
        self.assertEqual(opponent(BLACK), WHITE)


if __name__ == "__main__":
    unittest.main()
