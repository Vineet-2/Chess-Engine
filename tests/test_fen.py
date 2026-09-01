"""
Unit tests for FEN parsing, serialization, and round-trip consistency.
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
    BLACK_OO,
    BLACK_OOO,
    CASTLE_ALL,
    E1,
    E4,
    KING,
    PAWN,
    ROOK,
    WHITE,
    WHITE_OO,
    WHITE_OOO,
)


class TestFEN(unittest.TestCase):
    def test_starting_fen(self):
        board = Board(STARTING_FEN)
        self.assertEqual(board.to_fen(), STARTING_FEN)
        self.assertEqual(board.side_to_move, WHITE)
        self.assertEqual(board.castling_rights, CASTLE_ALL)
        self.assertIsNone(board.en_passant)
        self.assertEqual(board.halfmove_clock, 0)
        self.assertEqual(board.fullmove_number, 1)

    def test_standard_perft_positions_roundtrip(self):
        # 6 standard positions from README.md
        test_positions = [
            # 1. Starting position
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            # 2. Kiwipete
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            # 3. Position 3
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            # 4. Position 4
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            # 5. Position 5
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            # 6. Position 6
            "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        ]

        for fen in test_positions:
            with self.subTest(fen=fen):
                board = Board(fen)
                self.assertEqual(board.to_fen(), fen)

    def test_castling_rights_permutations(self):
        cases = [
            ("8/8/8/8/8/8/8/4K2k w - - 0 1", 0, "-"),
            ("8/8/8/8/8/8/8/R3K2R w K - 0 1", WHITE_OO, "K"),
            ("8/8/8/8/8/8/8/R3K2R w Q - 0 1", WHITE_OOO, "Q"),
            ("r3k2r/8/8/8/8/8/8/8 b k - 0 1", BLACK_OO, "k"),
            ("r3k2r/8/8/8/8/8/8/8 b q - 0 1", BLACK_OOO, "q"),
            ("r3k2r/8/8/8/8/8/8/R3K2R w Kq - 0 1", WHITE_OO | BLACK_OOO, "Kq"),
            ("r3k2r/8/8/8/8/8/8/R3K2R w Qk - 0 1", WHITE_OOO | BLACK_OO, "Qk"),
        ]

        for fen, expected_rights, expected_str in cases:
            with self.subTest(fen=fen):
                board = Board(fen)
                self.assertEqual(board.castling_rights, expected_rights)
                self.assertIn(f" {expected_str} ", board.to_fen())

    def test_en_passant_parsing(self):
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
        board = Board(fen)
        self.assertEqual(board.en_passant, 20)  # e3 = 20
        self.assertEqual(board.to_fen(), fen)

    def test_invalid_fens(self):
        invalid_fens = [
            "",                                              # empty
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR",   # too few tokens
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x KQkq - 0 1",  # invalid active color
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNZ w KQkq - 0 1",  # unknown piece
            "rnbqkbnr/pppppppp/9/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",  # invalid rank count
        ]

        for fen in invalid_fens:
            with self.subTest(fen=fen):
                with self.assertRaises(ValueError):
                    Board(fen)


if __name__ == "__main__":
    unittest.main()
