"""
Unit tests and move generation verification using standard Perft test positions.
Covers canonical test suites from Chess Programming Wiki (CPW).
"""

import unittest

from engine.board import Board
from engine.perft import perft, perft_detailed, perft_divide


class TestPerft(unittest.TestCase):
    """Perft validation test suite."""

    def test_position_1_initial(self) -> None:
        """Standard starting position."""
        board = Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        self.assertEqual(perft(board, 1), 20)
        self.assertEqual(perft(board, 2), 400)
        self.assertEqual(perft(board, 3), 8902)
        self.assertEqual(perft(board, 4), 197281)

    def test_position_2_kiwipete(self) -> None:
        """Kiwipete: complex position with many tactical edge cases."""
        board = Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
        self.assertEqual(perft(board, 1), 48)
        self.assertEqual(perft(board, 2), 2039)
        self.assertEqual(perft(board, 3), 97862)

    def test_position_3_endgame_promotions(self) -> None:
        """Position 3: endgame, pawn pushes and promotions."""
        board = Board("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1")
        self.assertEqual(perft(board, 1), 14)
        self.assertEqual(perft(board, 2), 191)
        self.assertEqual(perft(board, 3), 2812)
        self.assertEqual(perft(board, 4), 43238)

    def test_position_4_discovered_checks_and_castling(self) -> None:
        """Position 4: discovered checks, promotions, en-passant, and castling."""
        board = Board("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1")
        self.assertEqual(perft(board, 1), 6)
        self.assertEqual(perft(board, 2), 264)
        self.assertEqual(perft(board, 3), 9467)
        self.assertEqual(perft(board, 4), 422333)

    def test_position_4_mirrored(self) -> None:
        """Position 4 mirrored with colors reversed."""
        board = Board("r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1")
        self.assertEqual(perft(board, 1), 6)
        self.assertEqual(perft(board, 2), 264)
        self.assertEqual(perft(board, 3), 9467)
        self.assertEqual(perft(board, 4), 422333)

    def test_position_5_talkchess(self) -> None:
        """Position 5 (Talkchess / CPW): King in check, multiple promotions."""
        board = Board("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8")
        self.assertEqual(perft(board, 1), 44)
        self.assertEqual(perft(board, 2), 1486)
        self.assertEqual(perft(board, 3), 62379)

    def test_position_6(self) -> None:
        """Position 6: rich middlegame position."""
        board = Board("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10")
        self.assertEqual(perft(board, 1), 46)
        self.assertEqual(perft(board, 2), 2079)
        self.assertEqual(perft(board, 3), 89890)

    def test_perft_divide(self) -> None:
        """Verify perft_divide outputs correct root moves and counts."""
        board = Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        divide = perft_divide(board, 2)
        self.assertEqual(len(divide), 20)
        self.assertEqual(sum(divide.values()), 400)
        self.assertEqual(divide["e2e4"], 20)
        self.assertEqual(divide["b1c3"], 20)
        self.assertEqual(divide["a2a3"], 20)

    def test_perft_detailed_initial(self) -> None:
        """Verify detailed leaf node breakdown for initial position depth 1 & 2."""
        board = Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        res_d1 = perft_detailed(board, 1)
        self.assertEqual(res_d1.nodes, 20)
        self.assertEqual(res_d1.captures, 0)
        self.assertEqual(res_d1.en_passants, 0)
        self.assertEqual(res_d1.castles, 0)
        self.assertEqual(res_d1.promotions, 0)
        self.assertEqual(res_d1.checks, 0)

        res_d2 = perft_detailed(board, 2)
        self.assertEqual(res_d2.nodes, 400)
        self.assertEqual(res_d2.captures, 0)
        self.assertEqual(res_d2.checks, 0)


if __name__ == "__main__":
    unittest.main()
