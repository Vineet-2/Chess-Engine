"""
Move generation pipeline: precomputed attack tables, ray casting,
attack detection, check queries, and legal / pseudo-legal move generators.
"""

from typing import TYPE_CHECKING, Final, Iterator, Optional

from engine.bitboard import (
    ALL_SQUARES_BB,
    SQUARE_BB,
    bitboard_to_squares,
    get_bit,
    set_bit,
)
from engine.move import (
    FLAG_CAPTURE,
    FLAG_DOUBLE_PAWN_PUSH,
    FLAG_EP_CAPTURE,
    FLAG_KING_CASTLE,
    FLAG_PROMO_BISHOP,
    FLAG_PROMO_CAP_BISHOP,
    FLAG_PROMO_CAP_KNIGHT,
    FLAG_PROMO_CAP_QUEEN,
    FLAG_PROMO_CAP_ROOK,
    FLAG_PROMO_KNIGHT,
    FLAG_PROMO_QUEEN,
    FLAG_PROMO_ROOK,
    FLAG_QUEEN_CASTLE,
    FLAG_QUIET,
    encode_move,
)
from engine.types import (
    A1,
    A8,
    B1,
    B8,
    BISHOP,
    BLACK,
    BLACK_OO,
    BLACK_OOO,
    C1,
    C8,
    D1,
    D8,
    E1,
    E8,
    F1,
    F8,
    G1,
    G8,
    H1,
    H8,
    KING,
    KNIGHT,
    PAWN,
    QUEEN,
    RANK_2,
    RANK_3,
    RANK_6,
    RANK_7,
    RANK_8,
    ROOK,
    WHITE,
    WHITE_OO,
    WHITE_OOO,
    make_square,
    opponent,
    square_file,
    square_rank,
)

if TYPE_CHECKING:
    from engine.board import Board


# Precomputed Leaper Attack Tables

def _init_knight_attacks() -> list[int]:
    """Compute 64 knight attack bitboards."""
    attacks = [0] * 64
    deltas = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
    for sq in range(64):
        rank, file = square_rank(sq), square_file(sq)
        bb = 0
        for dr, df in deltas:
            nr, nf = rank + dr, file + df
            if 0 <= nr <= 7 and 0 <= nf <= 7:
                bb |= SQUARE_BB[make_square(nf, nr)]
        attacks[sq] = bb
    return attacks


def _init_king_attacks() -> list[int]:
    """Compute 64 king attack bitboards."""
    attacks = [0] * 64
    deltas = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    for sq in range(64):
        rank, file = square_rank(sq), square_file(sq)
        bb = 0
        for dr, df in deltas:
            nr, nf = rank + dr, file + df
            if 0 <= nr <= 7 and 0 <= nf <= 7:
                bb |= SQUARE_BB[make_square(nf, nr)]
        attacks[sq] = bb
    return attacks


def _init_pawn_attacks() -> list[list[int]]:
    """Compute 64 pawn attack bitboards for [WHITE, BLACK]."""
    attacks = [[0] * 64, [0] * 64]
    for sq in range(64):
        rank, file = square_rank(sq), square_file(sq)

        # White attacks (rank + 1, file +/- 1)
        w_bb = 0
        if rank < 7:
            if file > 0:
                w_bb |= SQUARE_BB[make_square(file - 1, rank + 1)]
            if file < 7:
                w_bb |= SQUARE_BB[make_square(file + 1, rank + 1)]
        attacks[WHITE][sq] = w_bb

        # Black attacks (rank - 1, file +/- 1)
        b_bb = 0
        if rank > 0:
            if file > 0:
                b_bb |= SQUARE_BB[make_square(file - 1, rank - 1)]
            if file < 7:
                b_bb |= SQUARE_BB[make_square(file + 1, rank - 1)]
        attacks[BLACK][sq] = b_bb

    return attacks


KNIGHT_ATTACKS: Final[list[int]] = _init_knight_attacks()
KING_ATTACKS: Final[list[int]] = _init_king_attacks()
PAWN_ATTACKS: Final[list[list[int]]] = _init_pawn_attacks()

# Precomputed Directional Ray Tables for Slider Ray-Casting
# Directions: 0: North, 1: South, 2: East, 3: West, 4: North-East, 5: North-West, 6: South-East, 7: South-West
RAY_DELTAS: Final[tuple[tuple[int, int], ...]] = (
    (1, 0),   # North (+8)
    (-1, 0),  # South (-8)
    (0, 1),   # East (+1)
    (0, -1),  # West (-1)
    (1, 1),   # North-East (+9)
    (1, -1),  # North-West (+7)
    (-1, 1),  # South-East (-7)
    (-1, -1), # South-West (-9)
)


def _init_directional_rays() -> list[list[list[int]]]:
    """Compute ordered list of square indices along each of 8 directions from sq."""
    rays: list[list[list[int]]] = [[[] for _ in range(64)] for _ in range(8)]
    for dir_idx, (dr, df) in enumerate(RAY_DELTAS):
        for sq in range(64):
            rank, file = square_rank(sq), square_file(sq)
            r, f = rank + dr, file + df
            while 0 <= r <= 7 and 0 <= f <= 7:
                rays[dir_idx][sq].append(make_square(f, r))
                r += dr
                f += df
    return rays


DIRECTIONAL_RAYS: Final[list[list[list[int]]]] = _init_directional_rays()


def get_rook_attacks(sq: int, occupied: int) -> int:
    """Compute rook attacks for square `sq` given board `occupied` bitboard."""
    attacks = 0
    # North, South, East, West (indices 0, 1, 2, 3)
    for dir_idx in (0, 1, 2, 3):
        for ray_sq in DIRECTIONAL_RAYS[dir_idx][sq]:
            attacks |= SQUARE_BB[ray_sq]
            if occupied & SQUARE_BB[ray_sq]:
                break
    return attacks


def get_bishop_attacks(sq: int, occupied: int) -> int:
    """Compute bishop attacks for square `sq` given board `occupied` bitboard."""
    attacks = 0
    # North-East, North-West, South-East, South-West (indices 4, 5, 6, 7)
    for dir_idx in (4, 5, 6, 7):
        for ray_sq in DIRECTIONAL_RAYS[dir_idx][sq]:
            attacks |= SQUARE_BB[ray_sq]
            if occupied & SQUARE_BB[ray_sq]:
                break
    return attacks


def get_queen_attacks(sq: int, occupied: int) -> int:
    """Compute queen attacks for square `sq` given board `occupied` bitboard."""
    return get_rook_attacks(sq, occupied) | get_bishop_attacks(sq, occupied)


# Attack Detection & Check Detection

def is_square_attacked(board: "Board", sq: int, attacking_color: int) -> bool:
    """
    Return True if square `sq` is attacked by any piece of `attacking_color`.
    Uses reciprocal attack sets for maximal efficiency.
    """
    occupied = board.occupied
    attacker_pieces = board.colors[attacking_color]

    # 1. Attacked by pawns
    defending_color = opponent(attacking_color)
    if PAWN_ATTACKS[defending_color][sq] & (board.pieces[PAWN] & attacker_pieces):
        return True

    # 2. Attacked by knights
    if KNIGHT_ATTACKS[sq] & (board.pieces[KNIGHT] & attacker_pieces):
        return True

    # 3. Attacked by king
    if KING_ATTACKS[sq] & (board.pieces[KING] & attacker_pieces):
        return True

    # 4. Attacked by bishops or queens (diagonal)
    diagonal_attackers = (board.pieces[BISHOP] | board.pieces[QUEEN]) & attacker_pieces
    if diagonal_attackers and (get_bishop_attacks(sq, occupied) & diagonal_attackers):
        return True

    # 5. Attacked by rooks or queens (orthogonal)
    orthogonal_attackers = (board.pieces[ROOK] | board.pieces[QUEEN]) & attacker_pieces
    if orthogonal_attackers and (get_rook_attacks(sq, occupied) & orthogonal_attackers):
        return True

    return False


def is_in_check(board: "Board", color: int) -> bool:
    """Return True if king of `color` is in check."""
    king_sq = board.king_square(color)
    if king_sq == -1:
        return False
    return is_square_attacked(board, king_sq, opponent(color))


# Move Generator Functions

def generate_pseudo_legal_moves(board: "Board", captures_only: bool = False) -> list[int]:
    """
    Generate all pseudo-legal moves for the active side.
    Does not verify if active king is left in check.
    """
    moves: list[int] = []
    us = board.side_to_move
    them = opponent(us)

    our_pieces = board.colors[us]
    their_pieces = board.colors[them]
    occupied = our_pieces | their_pieces
    empty_squares = (~occupied) & ALL_SQUARES_BB

    # 1. Pawn Moves
    pawn_bb = board.pieces[PAWN] & our_pieces
    if us == WHITE:
        for sq in bitboard_to_squares(pawn_bb):
            rank = square_rank(sq)

            # Quiet pushes (only if captures_only is False)
            if not captures_only:
                to_sq = sq + 8
                if get_bit(empty_squares, to_sq):
                    if rank == 6:  # Promotion
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_QUEEN))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_ROOK))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_BISHOP))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_KNIGHT))
                    else:
                        moves.append(encode_move(sq, to_sq, FLAG_QUIET))
                        # Double push from rank 2
                        if rank == 1:
                            double_to = sq + 16
                            if get_bit(empty_squares, double_to):
                                moves.append(encode_move(sq, double_to, FLAG_DOUBLE_PAWN_PUSH))

            # Captures
            attack_bb = PAWN_ATTACKS[WHITE][sq] & their_pieces
            for to_sq in bitboard_to_squares(attack_bb):
                if rank == 6:  # Promotion capture
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_QUEEN))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_ROOK))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_BISHOP))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_KNIGHT))
                else:
                    moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))

            # En Passant
            if board.en_passant is not None:
                ep_sq = board.en_passant
                if get_bit(PAWN_ATTACKS[WHITE][sq], ep_sq):
                    moves.append(encode_move(sq, ep_sq, FLAG_EP_CAPTURE))

    else:  # BLACK
        for sq in bitboard_to_squares(pawn_bb):
            rank = square_rank(sq)

            # Quiet pushes (only if captures_only is False)
            if not captures_only:
                to_sq = sq - 8
                if get_bit(empty_squares, to_sq):
                    if rank == 1:  # Promotion
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_QUEEN))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_ROOK))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_BISHOP))
                        moves.append(encode_move(sq, to_sq, FLAG_PROMO_KNIGHT))
                    else:
                        moves.append(encode_move(sq, to_sq, FLAG_QUIET))
                        # Double push from rank 7
                        if rank == 6:
                            double_to = sq - 16
                            if get_bit(empty_squares, double_to):
                                moves.append(encode_move(sq, double_to, FLAG_DOUBLE_PAWN_PUSH))

            # Captures
            attack_bb = PAWN_ATTACKS[BLACK][sq] & their_pieces
            for to_sq in bitboard_to_squares(attack_bb):
                if rank == 1:  # Promotion capture
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_QUEEN))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_ROOK))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_BISHOP))
                    moves.append(encode_move(sq, to_sq, FLAG_PROMO_CAP_KNIGHT))
                else:
                    moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))

            # En Passant
            if board.en_passant is not None:
                ep_sq = board.en_passant
                if get_bit(PAWN_ATTACKS[BLACK][sq], ep_sq):
                    moves.append(encode_move(sq, ep_sq, FLAG_EP_CAPTURE))

    # 2. Knight Moves
    knight_bb = board.pieces[KNIGHT] & our_pieces
    for sq in bitboard_to_squares(knight_bb):
        attacks = KNIGHT_ATTACKS[sq] & ~our_pieces
        for to_sq in bitboard_to_squares(attacks):
            if get_bit(their_pieces, to_sq):
                moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))
            elif not captures_only:
                moves.append(encode_move(sq, to_sq, FLAG_QUIET))

    # 3. Bishop Moves
    bishop_bb = board.pieces[BISHOP] & our_pieces
    for sq in bitboard_to_squares(bishop_bb):
        attacks = get_bishop_attacks(sq, occupied) & ~our_pieces
        for to_sq in bitboard_to_squares(attacks):
            if get_bit(their_pieces, to_sq):
                moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))
            elif not captures_only:
                moves.append(encode_move(sq, to_sq, FLAG_QUIET))

    # 4. Rook Moves
    rook_bb = board.pieces[ROOK] & our_pieces
    for sq in bitboard_to_squares(rook_bb):
        attacks = get_rook_attacks(sq, occupied) & ~our_pieces
        for to_sq in bitboard_to_squares(attacks):
            if get_bit(their_pieces, to_sq):
                moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))
            elif not captures_only:
                moves.append(encode_move(sq, to_sq, FLAG_QUIET))

    # 5. Queen Moves
    queen_bb = board.pieces[QUEEN] & our_pieces
    for sq in bitboard_to_squares(queen_bb):
        attacks = get_queen_attacks(sq, occupied) & ~our_pieces
        for to_sq in bitboard_to_squares(attacks):
            if get_bit(their_pieces, to_sq):
                moves.append(encode_move(sq, to_sq, FLAG_CAPTURE))
            elif not captures_only:
                moves.append(encode_move(sq, to_sq, FLAG_QUIET))

    # 6. King Moves
    king_sq = board.king_square(us)
    if king_sq != -1:
        attacks = KING_ATTACKS[king_sq] & ~our_pieces
        for to_sq in bitboard_to_squares(attacks):
            if get_bit(their_pieces, to_sq):
                moves.append(encode_move(king_sq, to_sq, FLAG_CAPTURE))
            elif not captures_only:
                moves.append(encode_move(king_sq, to_sq, FLAG_QUIET))

        # 7. Castling Moves (only if not captures_only and king not currently in check)
        if not captures_only and not is_square_attacked(board, king_sq, them):
            if us == WHITE:
                # White Kingside: e1 -> g1 (squares f1, g1 empty and not attacked)
                if board.castling_rights & WHITE_OO:
                    if (occupied & (SQUARE_BB[F1] | SQUARE_BB[G1])) == 0:
                        if not is_square_attacked(board, F1, BLACK) and not is_square_attacked(board, G1, BLACK):
                            moves.append(encode_move(E1, G1, FLAG_KING_CASTLE))

                # White Queenside: e1 -> c1 (squares b1, c1, d1 empty; c1, d1 not attacked)
                if board.castling_rights & WHITE_OOO:
                    if (occupied & (SQUARE_BB[B1] | SQUARE_BB[C1] | SQUARE_BB[D1])) == 0:
                        if not is_square_attacked(board, D1, BLACK) and not is_square_attacked(board, C1, BLACK):
                            moves.append(encode_move(E1, C1, FLAG_QUEEN_CASTLE))

            else:  # BLACK
                # Black Kingside: e8 -> g8 (squares f8, g8 empty and not attacked)
                if board.castling_rights & BLACK_OO:
                    if (occupied & (SQUARE_BB[F8] | SQUARE_BB[G8])) == 0:
                        if not is_square_attacked(board, F8, WHITE) and not is_square_attacked(board, G8, WHITE):
                            moves.append(encode_move(E8, G8, FLAG_KING_CASTLE))

                # Black Queenside: e8 -> c8 (squares b8, c8, d8 empty; c8, d8 not attacked)
                if board.castling_rights & BLACK_OOO:
                    if (occupied & (SQUARE_BB[B8] | SQUARE_BB[C8] | SQUARE_BB[D8])) == 0:
                        if not is_square_attacked(board, D8, WHITE) and not is_square_attacked(board, C8, WHITE):
                            moves.append(encode_move(E8, C8, FLAG_QUEEN_CASTLE))

    return moves


def generate_legal_moves(board: "Board", captures_only: bool = False) -> list[int]:
    """
    Generate all strictly legal moves in current position.
    Generates pseudo-legal moves, plays them, checks king safety, and reverts.
    """
    legal_moves: list[int] = []
    pseudo_moves = generate_pseudo_legal_moves(board, captures_only)
    us = board.side_to_move

    for move in pseudo_moves:
        board.make_move(move)
        # Verify king of mover is not in check
        if not is_in_check(board, us):
            legal_moves.append(move)
        board.unmake_move(move)

    return legal_moves
