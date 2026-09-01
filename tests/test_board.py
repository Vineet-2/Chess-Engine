"""
Unit tests for Board state inspection, undo history, Zobrist hashing, and draw detection.
"""

import sys
import unittest
from pathlib import Path

# Ensure engine package is importable when running directly as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.board import Board, STARTING_FEN
from engine.types import (
    A1,
    BLACK,
    C1,
    E1,
    E8,
    F1,
    KING,
    KNIGHT,
    BISHOP,
    PAWN,
    QUEEN,
    ROOK,
    WHITE,
    WHITE_OO,
    WHITE_OOO,
)
from engine.zobrist import compute_zobrist


class TestBoard(unittest.TestCase):
    def test_piece_queries(self):
        board = Board(STARTING_FEN)

        # White King at E1
        self.assertEqual(board.piece_at(E1), (KING, WHITE))
        self.assertEqual(board.piece_type_at(E1), KING)
        self.assertEqual(board.color_at(E1), WHITE)
        self.assertTrue(board.has_piece_at(E1))

        # Black King at E8
        self.assertEqual(board.piece_at(E8), (KING, BLACK))
        self.assertEqual(board.piece_type_at(E8), KING)
        self.assertEqual(board.color_at(E8), BLACK)

        # Empty square at E4 (28)
        self.assertEqual(board.piece_at(28), (None, None))
        self.assertIsNone(board.piece_type_at(28))
        self.assertIsNone(board.color_at(28))
        self.assertFalse(board.has_piece_at(28))

        # King square lookups
        self.assertEqual(board.king_square(WHITE), E1)
        self.assertEqual(board.king_square(BLACK), E8)

    def test_board_copy(self):
        board = Board()
        board_copy = board.copy()

        self.assertEqual(board.to_fen(), board_copy.to_fen())
        self.assertEqual(board.zobrist_key, board_copy.zobrist_key)

        # Modify original and ensure copy is unaffected
        board.side_to_move = BLACK
        self.assertEqual(board_copy.side_to_move, WHITE)

    def test_state_push_and_pop(self):
        board = Board(STARTING_FEN)
        orig_key = board.zobrist_key
        orig_rights = board.castling_rights
        orig_clock = board.halfmove_clock

        # Push state with a captured pawn
        board.push_state(captured_piece=PAWN)
        self.assertEqual(len(board.state_history), 1)

        # Modify state
        board.castling_rights = 0
        board.halfmove_clock = 5

        # Pop state
        undo = board.pop_state()
        self.assertEqual(undo.captured_piece, PAWN)
        self.assertEqual(board.castling_rights, orig_rights)
        self.assertEqual(board.halfmove_clock, orig_clock)
        self.assertEqual(board.zobrist_key, orig_key)
        self.assertEqual(len(board.state_history), 0)

    def test_zobrist_consistency(self):
        # Ensure compute_zobrist produces non-zero and reproducible keys
        b1 = Board(STARTING_FEN)
        b2 = Board(STARTING_FEN)
        self.assertEqual(b1.zobrist_key, b2.zobrist_key)
        self.assertEqual(b1.zobrist_key, compute_zobrist(b1))

        # Different position -> different hash
        kiwipete = Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
        self.assertNotEqual(b1.zobrist_key, kiwipete.zobrist_key)
        self.assertEqual(kiwipete.zobrist_key, compute_zobrist(kiwipete))

    def test_fifty_move_rule(self):
        board = Board("8/8/8/8/8/8/4k3/4K3 w - - 99 50")
        self.assertFalse(board.is_fifty_moves())

        board = Board("8/8/8/8/8/8/4k3/4K3 w - - 100 50")
        self.assertTrue(board.is_fifty_moves())
        self.assertTrue(board.is_draw())

    def test_threefold_repetition(self):
        board = Board(STARTING_FEN)
        key = board.zobrist_key

        self.assertFalse(board.is_threefold_repetition())

        # Simulate 4 plies of knight moves back and forth (position appears 3 times)
        board.halfmove_clock = 4
        board.repetition_history.append(key)
        self.assertFalse(board.is_threefold_repetition())

        board.repetition_history.append(key)
        self.assertTrue(board.is_threefold_repetition())
        self.assertTrue(board.is_draw())

    def test_insufficient_material_draws(self):
        # 1. K vs K
        board = Board("8/8/8/4k3/8/8/4K3/8 w - - 0 1")
        self.assertTrue(board.is_insufficient_material())
        self.assertTrue(board.is_draw())

        # 2. K+N vs K
        board = Board("8/8/8/4k3/8/5N2/4K3/8 w - - 0 1")
        self.assertTrue(board.is_insufficient_material())

        # 3. K vs K+B
        board = Board("8/8/8/4k3/2b5/8/4K3/8 w - - 0 1")
        self.assertTrue(board.is_insufficient_material())

        # 4. K+B vs K+B (Same square color: e1 is dark, d8 is dark)
        # Rank 8: 3b4 (d8), Rank 1: 4B3 (e1)
        board_same_color_bishops = Board("3b4/8/8/4k3/8/8/4K3/4B3 w - - 0 1")
        self.assertTrue(board_same_color_bishops.is_insufficient_material())

        # 5. K+B vs K+B (Opposite square colors: c8 is light, e1 is dark)
        board_diff_bishops = Board("2b5/8/8/4k3/8/8/4K3/4B3 w - - 0 1")
        self.assertFalse(board_diff_bishops.is_insufficient_material())

        # 6. Sufficient material: K+P vs K
        board_pawn = Board("8/8/8/4k3/4P3/8/4K3/8 w - - 0 1")
        self.assertFalse(board_pawn.is_insufficient_material())

        # 7. Sufficient material: K+R vs K
        board_rook = Board("8/8/8/4k3/8/8/4K3/R7 w - - 0 1")
        self.assertFalse(board_rook.is_insufficient_material())


if __name__ == "__main__":
    unittest.main()
