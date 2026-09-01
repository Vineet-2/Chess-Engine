"""
Unit tests for 16-bit move encoding, flag manipulation, and UCI conversions.
"""

import sys
import unittest
from pathlib import Path

# Ensure engine package is importable when running directly as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.board import Board, STARTING_FEN
from engine.move import (
    FLAG_CAPTURE,
    FLAG_DOUBLE_PAWN_PUSH,
    FLAG_EP_CAPTURE,
    FLAG_KING_CASTLE,
    FLAG_PROMO_BISHOP,
    FLAG_PROMO_CAP_QUEEN,
    FLAG_PROMO_KNIGHT,
    FLAG_PROMO_QUEEN,
    FLAG_PROMO_ROOK,
    FLAG_QUEEN_CASTLE,
    FLAG_QUIET,
    encode_move,
    from_square,
    is_capture,
    is_castling,
    is_en_passant,
    is_promotion,
    move_flags,
    move_from_uci,
    move_to_uci,
    promotion_piece_type,
    to_square,
)
from engine.types import (
    B1,
    BISHOP,
    C3,
    D4,
    D5,
    D8,
    E1,
    E2,
    E4,
    E7,
    E8,
    G1,
    KNIGHT,
    QUEEN,
    ROOK,
)


class TestMove(unittest.TestCase):
    def test_encode_decode_quiet(self):
        move = encode_move(E2, E4, FLAG_DOUBLE_PAWN_PUSH)
        self.assertEqual(from_square(move), E2)
        self.assertEqual(to_square(move), E4)
        self.assertEqual(move_flags(move), FLAG_DOUBLE_PAWN_PUSH)
        self.assertFalse(is_capture(move))
        self.assertFalse(is_promotion(move))
        self.assertFalse(is_castling(move))
        self.assertFalse(is_en_passant(move))
        self.assertIsNone(promotion_piece_type(move))

    def test_encode_decode_capture(self):
        move = encode_move(E4, D5, FLAG_CAPTURE)
        self.assertEqual(from_square(move), E4)
        self.assertEqual(to_square(move), D5)
        self.assertTrue(is_capture(move))
        self.assertFalse(is_promotion(move))

    def test_encode_decode_castling(self):
        move_k = encode_move(E1, G1, FLAG_KING_CASTLE)
        self.assertTrue(is_castling(move_k))
        self.assertFalse(is_capture(move_k))

        move_q = encode_move(E1, C3, FLAG_QUEEN_CASTLE)
        self.assertTrue(is_castling(move_q))

    def test_encode_decode_en_passant(self):
        move_ep = encode_move(E4, D5, FLAG_EP_CAPTURE)
        self.assertTrue(is_en_passant(move_ep))
        self.assertTrue(is_capture(move_ep))
        self.assertFalse(is_promotion(move_ep))

    def test_encode_decode_promotions(self):
        # Quiet promotions
        move_q = encode_move(E7, E8, FLAG_PROMO_QUEEN)
        self.assertTrue(is_promotion(move_q))
        self.assertFalse(is_capture(move_q))
        self.assertEqual(promotion_piece_type(move_q), QUEEN)

        move_r = encode_move(E7, E8, FLAG_PROMO_ROOK)
        self.assertEqual(promotion_piece_type(move_r), ROOK)

        move_b = encode_move(E7, E8, FLAG_PROMO_BISHOP)
        self.assertEqual(promotion_piece_type(move_b), BISHOP)

        move_n = encode_move(E7, E8, FLAG_PROMO_KNIGHT)
        self.assertEqual(promotion_piece_type(move_n), KNIGHT)

        # Capture promotion
        move_cap_q = encode_move(E7, D8, FLAG_PROMO_CAP_QUEEN)
        self.assertTrue(is_promotion(move_cap_q))
        self.assertTrue(is_capture(move_cap_q))
        self.assertEqual(promotion_piece_type(move_cap_q), QUEEN)

    def test_move_to_uci(self):
        self.assertEqual(move_to_uci(encode_move(E2, E4, FLAG_DOUBLE_PAWN_PUSH)), "e2e4")
        self.assertEqual(move_to_uci(encode_move(B1, C3, FLAG_QUIET)), "b1c3")
        self.assertEqual(move_to_uci(encode_move(E7, E8, FLAG_PROMO_QUEEN)), "e7e8q")
        self.assertEqual(move_to_uci(encode_move(E7, E8, FLAG_PROMO_KNIGHT)), "e7e8n")

    def test_move_from_uci(self):
        board = Board(STARTING_FEN)
        move = move_from_uci(board, "e2e4")
        self.assertIsNotNone(move)
        self.assertEqual(from_square(move), E2)
        self.assertEqual(to_square(move), E4)
        self.assertEqual(move_flags(move), FLAG_DOUBLE_PAWN_PUSH)

        # Invalid move from starting position
        self.assertIsNone(move_from_uci(board, "e2e5"))
        self.assertIsNone(move_from_uci(board, "invalid"))


if __name__ == "__main__":
    unittest.main()
