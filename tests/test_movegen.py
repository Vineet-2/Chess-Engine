"""
Unit tests for attack tables, ray casting, check detection,
move generation, and make/unmake move state reversibility.
"""

import sys
import unittest
from pathlib import Path

# Ensure engine package is importable when running directly as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.bitboard import SQUARE_BB, count_bits, get_bit
from engine.board import Board, STARTING_FEN
from engine.move import (
    FLAG_DOUBLE_PAWN_PUSH,
    FLAG_EP_CAPTURE,
    FLAG_KING_CASTLE,
    FLAG_PROMO_QUEEN,
    FLAG_QUEEN_CASTLE,
    from_square,
    is_castling,
    is_en_passant,
    is_promotion,
    move_to_uci,
    to_square,
)
from engine.movegen import (
    KING_ATTACKS,
    KNIGHT_ATTACKS,
    PAWN_ATTACKS,
    generate_legal_moves,
    generate_pseudo_legal_moves,
    get_bishop_attacks,
    get_queen_attacks,
    get_rook_attacks,
    is_in_check,
    is_square_attacked,
)
from engine.types import (
    A1,
    A8,
    B1,
    BLACK,
    C1,
    C3,
    C4,
    D1,
    D4,
    D5,
    E1,
    E2,
    E4,
    E7,
    E8,
    F1,
    F3,
    F7,
    G1,
    G8,
    H1,
    H8,
    WHITE,
)


class TestMoveGen(unittest.TestCase):
    def test_knight_attacks(self):
        # Center square E4 (28) has 8 knight moves
        self.assertEqual(count_bits(KNIGHT_ATTACKS[E4]), 8)
        # Corner square A1 (0) has 2 knight moves (b3, c2)
        self.assertEqual(count_bits(KNIGHT_ATTACKS[A1]), 2)
        self.assertTrue(bool(KNIGHT_ATTACKS[A1] & SQUARE_BB[17]))  # B3
        self.assertTrue(bool(KNIGHT_ATTACKS[A1] & SQUARE_BB[10]))  # C2

    def test_king_attacks(self):
        # Center square E4 (28) has 8 king moves
        self.assertEqual(count_bits(KING_ATTACKS[E4]), 8)
        # Corner square A1 (0) has 3 king moves (a2, b1, b2)
        self.assertEqual(count_bits(KING_ATTACKS[A1]), 3)

    def test_pawn_attacks(self):
        # White pawn at E4 attacks d5 (35) and f5 (37)
        self.assertEqual(count_bits(PAWN_ATTACKS[WHITE][E4]), 2)
        self.assertTrue(bool(PAWN_ATTACKS[WHITE][E4] & SQUARE_BB[35]))  # D5
        self.assertTrue(bool(PAWN_ATTACKS[WHITE][E4] & SQUARE_BB[37]))  # F5

        # Black pawn at E4 attacks d3 (19) and f3 (21)
        self.assertEqual(count_bits(PAWN_ATTACKS[BLACK][E4]), 2)
        self.assertTrue(bool(PAWN_ATTACKS[BLACK][E4] & SQUARE_BB[19]))  # D3
        self.assertTrue(bool(PAWN_ATTACKS[BLACK][E4] & SQUARE_BB[21]))  # F3

        # White pawn on A-file (A2) only attacks B3
        self.assertEqual(count_bits(PAWN_ATTACKS[WHITE][8]), 1)
        self.assertTrue(bool(PAWN_ATTACKS[WHITE][8] & SQUARE_BB[17]))

    def test_slider_attacks(self):
        # Rook on empty board at D4 (27)
        attacks = get_rook_attacks(D4, 0)
        self.assertEqual(count_bits(attacks), 14)

        # Bishop on empty board at D4 (27)
        attacks_b = get_bishop_attacks(D4, 0)
        self.assertEqual(count_bits(attacks_b), 13)

        # Queen on empty board at D4 (27)
        attacks_q = get_queen_attacks(D4, 0)
        self.assertEqual(count_bits(attacks_q), 27)

        # Rook with blocker at D6 (43)
        occupied = SQUARE_BB[43]
        blocked_attacks = get_rook_attacks(D4, occupied)
        # Should include D6, but not D7 (51) or D8 (59)
        self.assertTrue(bool(blocked_attacks & SQUARE_BB[43]))
        self.assertFalse(bool(blocked_attacks & SQUARE_BB[51]))
        self.assertFalse(bool(blocked_attacks & SQUARE_BB[59]))

    def test_starting_position_legal_moves(self):
        board = Board(STARTING_FEN)
        legal_moves = generate_legal_moves(board)
        # Standard starting position has exactly 20 legal moves (16 pawn + 4 knight)
        self.assertEqual(len(legal_moves), 20)

    def test_in_check_detection(self):
        # Scholar's mate attack position: Qh5, Bc4 attacking f7
        # FEN with Black in check: "rnb1kbnr/pppp1ppp/8/4p3/5PPq/8/PPPPP2P/RNBQKBNR w KQkq - 1 3" (Fool's mate)
        board = Board("rnb1kbnr/pppp1ppp/8/4p3/5PPq/8/PPPPP2P/RNBQKBNR w KQkq - 1 3")
        self.assertTrue(is_in_check(board, WHITE))
        self.assertFalse(is_in_check(board, BLACK))
        # White has 0 legal moves (checkmate)
        legal_moves = generate_legal_moves(board)
        self.assertEqual(len(legal_moves), 0)

    def test_castling_legality(self):
        # Position with clear path for White castling
        board = Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        legal_moves = generate_legal_moves(board)
        castling_moves = [m for m in legal_moves if is_castling(m)]
        # Both O-O and O-O-O available for White
        self.assertEqual(len(castling_moves), 2)

        # If transit square F1 is attacked by Black rook at F8
        board_attacked = Board("r3kr2/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        legal_attacked = generate_legal_moves(board_attacked)
        castling_attacked = [m for m in legal_attacked if is_castling(m)]
        # Only Queenside castling allowed because F1 is attacked
        self.assertEqual(len(castling_attacked), 1)
        self.assertEqual(to_square(castling_attacked[0]), C1)

    def test_en_passant_move_and_unmake(self):
        # White pawn on e5, Black plays d7-d5 -> EP square d6
        board = Board("rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2")
        legal_moves = generate_legal_moves(board)
        ep_moves = [m for m in legal_moves if is_en_passant(m)]
        self.assertEqual(len(ep_moves), 1)

        ep_move = ep_moves[0]
        init_fen = board.to_fen()
        init_zobrist = board.zobrist_key

        board.make_move(ep_move)
        # Black d5 pawn should be captured
        self.assertIsNone(board.piece_type_at(D5))
        # White pawn should be on D6 (43)
        self.assertEqual(board.piece_at(43), (0, WHITE))

        # Unmake move and verify state is perfectly restored
        board.unmake_move(ep_move)
        self.assertEqual(board.to_fen(), init_fen)
        self.assertEqual(board.zobrist_key, init_zobrist)

    def test_promotion_move_and_unmake(self):
        # White pawn on e7 about to promote
        board = Board("8/4P3/8/8/8/8/8/4K2k w - - 0 1")
        legal_moves = generate_legal_moves(board)
        promo_moves = [m for m in legal_moves if is_promotion(m)]
        # 4 promotion choices: Queen, Rook, Bishop, Knight
        self.assertEqual(len(promo_moves), 4)

        init_fen = board.to_fen()
        init_zobrist = board.zobrist_key

        for promo in promo_moves:
            board.make_move(promo)
            board.unmake_move(promo)
            self.assertEqual(board.to_fen(), init_fen)
            self.assertEqual(board.zobrist_key, init_zobrist)

    def test_make_unmake_all_moves_roundtrip(self):
        # Test all legal moves in Kiwipete position (48 legal moves)
        kiwipete = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
        board = Board(kiwipete)
        moves = generate_legal_moves(board)
        self.assertEqual(len(moves), 48)

        init_fen = board.to_fen()
        init_zobrist = board.zobrist_key

        for move in moves:
            board.make_move(move)
            board.unmake_move(move)
            self.assertEqual(board.to_fen(), init_fen)
            self.assertEqual(board.zobrist_key, init_zobrist)


if __name__ == "__main__":
    unittest.main()
