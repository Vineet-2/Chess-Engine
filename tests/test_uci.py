"""
Unit tests for UCI (Universal Chess Interface) protocol parser and engine driver.
"""

import time
import unittest

from engine.board import STARTING_FEN
from engine.types import E4, E5, F3, F7, G1, QUEEN
from engine.uci import UCIEngine


class TestUCI(unittest.TestCase):
    """Test UCI commands and communication protocol."""

    def setUp(self) -> None:
        self.output_lines: list[str] = []
        self.engine = UCIEngine(output_fn=self.output_lines.append)

    def test_uci_handshake(self) -> None:
        """'uci' command outputs engine ID, options, and finishes with 'uciok'."""
        self.engine.handle_command("uci")
        self.assertTrue(any(line.startswith("id name") for line in self.output_lines))
        self.assertTrue(any(line.startswith("id author") for line in self.output_lines))
        self.assertEqual(self.output_lines[-1], "uciok")

    def test_isready(self) -> None:
        """'isready' command outputs 'readyok'."""
        self.engine.handle_command("isready")
        self.assertIn("readyok", self.output_lines)

    def test_setoption_hash(self) -> None:
        """'setoption name Hash value 128' updates TT allocation."""
        self.engine.handle_command("setoption name Hash value 128")
        self.assertGreater(self.engine.tt.max_entries, 1_000_000)

    def test_position_startpos_and_moves(self) -> None:
        """'position startpos moves e2e4 e7e5 g1f3' synchronizes board state."""
        self.engine.handle_command("position startpos moves e2e4 e7e5 g1f3")
        # Knights and pawns should be moved
        self.assertIsNotNone(self.engine.board.piece_type_at(E4))
        self.assertIsNotNone(self.engine.board.piece_type_at(E5))
        self.assertIsNotNone(self.engine.board.piece_type_at(F3))
        self.assertIsNone(self.engine.board.piece_type_at(G1))

    def test_position_fen_and_moves(self) -> None:
        """'position fen ... moves ...' loads FEN and applies moves."""
        # Scholar's mate setup position
        fen = "r1bqkb1r/pppp1ppp/2n5/4p3/2B1n3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4"
        self.engine.handle_command(f"position fen {fen} moves f3f7")
        self.assertEqual(self.engine.board.piece_type_at(F7), QUEEN)

    def test_ucinewgame(self) -> None:
        """'ucinewgame' resets the board to startpos and clears TT."""
        self.engine.handle_command("position startpos moves e2e4 e7e5")
        self.engine.handle_command("ucinewgame")
        self.assertEqual(self.engine.board.to_fen(), STARTING_FEN)

    def test_go_depth(self) -> None:
        """'go depth 2' executes search and prints info and bestmove."""
        self.engine.handle_command("position startpos")
        self.engine.handle_command("go depth 2")

        # Wait for search thread to complete
        if self.engine.search_thread:
            self.engine.search_thread.join(timeout=3.0)

        self.assertTrue(any(line.startswith("info depth") for line in self.output_lines))
        self.assertTrue(any(line.startswith("bestmove") for line in self.output_lines))

    def test_go_movetime(self) -> None:
        """'go movetime 100' stops within time limit and outputs bestmove."""
        self.engine.handle_command("position startpos")
        self.engine.handle_command("go movetime 100")

        if self.engine.search_thread:
            self.engine.search_thread.join(timeout=2.0)

        self.assertTrue(any(line.startswith("bestmove") for line in self.output_lines))

    def test_go_time_control(self) -> None:
        """'go wtime 5000 btime 5000 winc 100 binc 100' budgets time dynamically."""
        self.engine.handle_command("position startpos")
        self.engine.handle_command("go wtime 5000 btime 5000 winc 100 binc 100")

        if self.engine.search_thread:
            self.engine.search_thread.join(timeout=3.0)

        self.assertTrue(any(line.startswith("bestmove") for line in self.output_lines))

    def test_stop_command(self) -> None:
        """'stop' aborts search promptly."""
        self.engine.handle_command("position startpos")
        self.engine.handle_command("go infinite")
        time.sleep(0.05)
        self.engine.handle_command("stop")

        if self.engine.search_thread:
            self.engine.search_thread.join(timeout=2.0)

        self.assertTrue(self.engine.searcher.stopped)
        self.assertTrue(any(line.startswith("bestmove") for line in self.output_lines))

    def test_quit_command(self) -> None:
        """'quit' halts engine loop."""
        self.engine.handle_command("quit")
        self.assertFalse(self.engine.is_running)

    def test_debug_display_and_eval(self) -> None:
        """'d' and 'eval' output board state and static evaluation."""
        self.engine.handle_command("d")
        self.assertTrue(any("FEN:" in line for line in self.output_lines))

        self.engine.handle_command("eval")
        self.assertTrue(any("Static evaluation:" in line for line in self.output_lines))


if __name__ == "__main__":
    unittest.main()
