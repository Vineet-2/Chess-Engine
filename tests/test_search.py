"""
Unit tests and tactical validation for static evaluation and Negamax search.
Tests material balance, positional heuristics, Mate-in-1, Mate-in-2, and tactical puzzles.
"""

import unittest

from engine.board import Board
from engine.evaluate import evaluate
from engine.move import move_to_uci
from engine.search import Searcher
from engine.types import BLACK, WHITE


class TestEvaluation(unittest.TestCase):
    """Test static evaluation heuristics and symmetry."""

    def test_starting_position_symmetry(self) -> None:
        """Starting position static eval must be 0 (perfect symmetry)."""
        board = Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        self.assertEqual(evaluate(board), 0)

        # Black to move on same symmetrical board
        board_b = Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1")
        self.assertEqual(evaluate(board_b), 0)

    def test_material_advantage(self) -> None:
        """White having an extra queen must yield a large positive evaluation."""
        # White has Queen, Black does not
        board = Board("rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        score = evaluate(board)
        self.assertGreater(score, 800)

    def test_knight_centralization_pst(self) -> None:
        """Centralized knight should evaluate higher than a rim/corner knight."""
        # White Knight on d4 vs White Knight on a1
        board_center = Board("8/8/8/8/3N4/8/8/4K2k w - - 0 1")
        board_corner = Board("8/8/8/8/8/8/8/N3K2k w - - 0 1")
        self.assertGreater(evaluate(board_center), evaluate(board_corner))

    def test_bishop_pair_bonus(self) -> None:
        """Having the bishop pair provides a positional bonus."""
        # White has 2 bishops vs White has 1 bishop and 1 knight (equal base material)
        board_2b = Board("8/8/8/8/8/8/8/2BBK2k w - - 0 1")
        board_bn = Board("8/8/8/8/8/8/8/2BNK2k w - - 0 1")
        self.assertGreater(evaluate(board_2b), evaluate(board_bn))


class TestSearchTactics(unittest.TestCase):
    """Test Negamax Alpha-Beta search on forced mates and tactical combinations."""

    def setUp(self) -> None:
        self.searcher = Searcher()

    def test_mate_in_1_white_scholars(self) -> None:
        """Find immediate Queen checkmate on f7 (Scholar's Mate finish)."""
        board = Board("r1bqkb1r/pppp1ppp/2n5/4p3/2B1n3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4")
        res = self.searcher.search(board, max_depth=2)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "f3f7")
        self.assertTrue(res.is_mate)
        self.assertEqual(res.mate_in_moves, 1)

    def test_mate_in_1_back_rank(self) -> None:
        """Find immediate back-rank rook mate on e8."""
        board = Board("6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1")
        res = self.searcher.search(board, max_depth=2)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "e1e8")
        self.assertTrue(res.is_mate)
        self.assertEqual(res.mate_in_moves, 1)

    def test_mate_in_1_black(self) -> None:
        """Find black back-rank mate in 1 on e1."""
        board = Board("4r1k1/8/8/8/8/8/5PPP/6K1 b - - 0 1")
        res = self.searcher.search(board, max_depth=2)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "e8e1")
        self.assertTrue(res.is_mate)
        self.assertEqual(res.mate_in_moves, 1)

    def test_mate_in_2_forced(self) -> None:
        """Find forced Mate in 2 via knight sacrifice (1. Nd5-f6+ gxf6 2. Bxf7#)."""
        board = Board("r2qkb1r/pp2nppp/3p4/2pNN3/2BnP3/3P4/PPP2PPP/R1BbK2R w KQkq - 1 9")
        res = self.searcher.search(board, max_depth=4)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "d5f6")
        self.assertTrue(res.is_mate)
        self.assertEqual(res.mate_in_moves, 2)

    def test_tactical_fork(self) -> None:
        """Find knight fork Nc7+ picking up the loose rook on a8."""
        board = Board("r3k2r/ppp2ppp/2n5/3N4/8/8/PPP2PPP/R3K2R w KQkq - 0 1")
        res = self.searcher.search(board, max_depth=3)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "d5c7")

    def test_capture_hanging_queen(self) -> None:
        """Capture undefended Queen on e4 with pawn (d5xe4)."""
        board = Board("rnbqkbnr/ppp1pppp/8/3p4/4Q3/8/PPPPPPPP/RNB1KBNR b KQkq - 1 2")
        res = self.searcher.search(board, max_depth=2)
        self.assertIsNotNone(res.best_move)
        self.assertEqual(move_to_uci(res.best_move), "d5e4")

    def test_avoid_stalemate_when_winning(self) -> None:
        """White must choose checkmating move or winning move rather than stalemate."""
        # Black king on a8, White queen on b6, king on c6 -> Qc7# is mate, Qb7 is mate, etc.
        # Moving Ka6 or something causing stalemate without check should be avoided.
        board = Board("k7/8/1KQ5/8/8/8/8/8 w - - 0 1")
        res = self.searcher.search(board, max_depth=2)
        self.assertIsNotNone(res.best_move)
        best_uci = move_to_uci(res.best_move)
        self.assertIn(best_uci, ["c6b7", "c6a8", "c6c8"])
        self.assertTrue(res.is_mate)


if __name__ == "__main__":
    unittest.main()
