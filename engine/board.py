"""
Board state representation, FEN parser/serializer, state undo stack,
Zobrist key tracking, and draw detection.
"""

from dataclasses import dataclass
from typing import Final, Optional

from engine.bitboard import (
    ALL_SQUARES_BB,
    clear_bit,
    count_bits,
    get_bit,
    get_lsb,
    set_bit,
)
from engine.move import (
    FLAG_DOUBLE_PAWN_PUSH,
    FLAG_EP_CAPTURE,
    FLAG_KING_CASTLE,
    FLAG_QUEEN_CASTLE,
    from_square,
    is_castling,
    is_en_passant,
    is_promotion,
    move_flags,
    promotion_piece_type,
    to_square,
)
from engine.types import (
    A1,
    A8,
    B1,
    B8,
    BLACK,
    BLACK_OO,
    BLACK_OOO,
    C1,
    C8,
    CASTLE_ALL,
    CASTLE_BLACK,
    CASTLE_WHITE,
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
    BISHOP,
    NUM_PIECE_TYPES,
    PAWN,
    PIECE_CHARS,
    PIECE_CHAR_TO_TYPE,
    QUEEN,
    ROOK,
    SQUARE_MAP,
    SQUARES,
    TYPE_TO_PIECE_CHAR,
    WHITE,
    WHITE_OO,
    WHITE_OOO,
    make_square,
    opponent,
    square_file,
    square_name,
    square_rank,
)
from engine.zobrist import (
    CASTLING_KEYS,
    EP_KEYS,
    PIECE_KEYS,
    SIDE_KEY,
    compute_zobrist,
)

# Standard chess starting FEN string
STARTING_FEN: Final[str] = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# Dark squares bitmask: a1=0 (dark in standard coordinate system where a1 is black)
# LERF: a1=0 (dark), b1=1 (light), c1=2 (dark)...
DARK_SQUARES_BB: Final[int] = 0xAA55AA55AA55AA55


def _init_castling_rights_update() -> list[int]:
    mask = [CASTLE_ALL] * 64
    mask[A1] = CASTLE_ALL & ~WHITE_OOO  # 15 & ~2 = 13
    mask[E1] = CASTLE_ALL & ~CASTLE_WHITE  # 15 & ~3 = 12
    mask[H1] = CASTLE_ALL & ~WHITE_OO   # 15 & ~1 = 14
    mask[A8] = CASTLE_ALL & ~BLACK_OOO  # 15 & ~8 = 7
    mask[E8] = CASTLE_ALL & ~CASTLE_BLACK  # 15 & ~12 = 3
    mask[H8] = CASTLE_ALL & ~BLACK_OO   # 15 & ~4 = 11
    return mask


CASTLING_RIGHTS_UPDATE: Final[list[int]] = _init_castling_rights_update()


@dataclass(slots=True)
class UndoState:
    """Snapshot of reversible/irreversible game state for unmake_move()."""

    captured_piece: Optional[int]
    castling_rights: int
    en_passant: Optional[int]
    halfmove_clock: int
    zobrist_key: int


class Board:
    """
    Bitboard-based Chess Board representation.
    Tracks 6 piece types, 2 colors, side to move, castling rights,
    en passant target square, move clocks, and Zobrist key history.
    """

    def __init__(self, fen: Optional[str] = None):
        self.pieces: list[int] = [0] * NUM_PIECE_TYPES
        self.colors: list[int] = [0] * 2
        self.side_to_move: int = WHITE
        self.castling_rights: int = 0
        self.en_passant: Optional[int] = None
        self.halfmove_clock: int = 0
        self.fullmove_number: int = 1
        self.zobrist_key: int = 0

        # Undo stack for unmaking moves
        self.state_history: list[UndoState] = []
        # Repetition history of Zobrist keys for 3-fold repetition detection
        self.repetition_history: list[int] = []

        if fen is None:
            self.load_fen(STARTING_FEN)
        else:
            self.load_fen(fen)

    @property
    def occupied(self) -> int:
        """Bitboard of all occupied squares."""
        return self.colors[WHITE] | self.colors[BLACK]

    @property
    def empty(self) -> int:
        """Bitboard of all empty squares."""
        return (~self.occupied) & ALL_SQUARES_BB

    def king_square(self, color: int) -> int:
        """Return square index of king for the specified color."""
        king_bb = self.pieces[KING] & self.colors[color]
        return get_lsb(king_bb)

    def clear(self) -> None:
        """Clear all pieces and reset state variables to defaults."""
        self.pieces = [0] * NUM_PIECE_TYPES
        self.colors = [0] * 2
        self.side_to_move = WHITE
        self.castling_rights = 0
        self.en_passant = None
        self.halfmove_clock = 0
        self.fullmove_number = 1
        self.zobrist_key = 0
        self.state_history.clear()
        self.repetition_history.clear()

    def piece_at(self, sq: int) -> tuple[Optional[int], Optional[int]]:
        """Return (piece_type, color) for a square, or (None, None) if empty."""
        color: Optional[int] = None
        if get_bit(self.colors[WHITE], sq):
            color = WHITE
        elif get_bit(self.colors[BLACK], sq):
            color = BLACK
        else:
            return None, None

        for pt in range(NUM_PIECE_TYPES):
            if get_bit(self.pieces[pt], sq):
                return pt, color

        return None, None

    def piece_type_at(self, sq: int) -> Optional[int]:
        """Return piece type at square sq, or None if empty."""
        if not get_bit(self.occupied, sq):
            return None
        for pt in range(NUM_PIECE_TYPES):
            if get_bit(self.pieces[pt], sq):
                return pt
        return None

    def color_at(self, sq: int) -> Optional[int]:
        """Return color at square sq, or None if empty."""
        if get_bit(self.colors[WHITE], sq):
            return WHITE
        if get_bit(self.colors[BLACK], sq):
            return BLACK
        return None

    def has_piece_at(self, sq: int) -> bool:
        """Return True if square sq contains a piece."""
        return get_bit(self.occupied, sq)

    def load_fen(self, fen: str) -> None:
        """
        Parse and load a standard FEN string into the board state.
        Raises ValueError on malformed FEN.
        """
        self.clear()
        tokens = fen.strip().split()
        if len(tokens) < 4:
            raise ValueError(f"Invalid FEN string (requires at least 4 tokens): '{fen}'")

        piece_placement, active_color, castling, ep_square = tokens[0:4]

        # 1. Parse Piece Placement
        rank, file = 7, 0
        for char in piece_placement:
            if char == "/":
                if file != 8:
                    raise ValueError(f"Incomplete rank in FEN: '{piece_placement}'")
                rank -= 1
                file = 0
            elif char.isdigit():
                file += int(char)
            else:
                if char.lower() not in PIECE_CHAR_TO_TYPE:
                    raise ValueError(f"Unknown piece character '{char}' in FEN")
                if file > 7 or rank < 0:
                    raise ValueError(f"Board coordinate overflow in FEN: '{piece_placement}'")

                sq = (rank << 3) | file
                color = WHITE if char.isupper() else BLACK
                pt = PIECE_CHAR_TO_TYPE[char.lower()]

                self.pieces[pt] = set_bit(self.pieces[pt], sq)
                self.colors[color] = set_bit(self.colors[color], sq)
                file += 1

        if rank != 0 or file != 8:
            raise ValueError(f"Invalid board dimensions in FEN: '{piece_placement}'")

        # 2. Parse Active Color
        if active_color.lower() == "w":
            self.side_to_move = WHITE
        elif active_color.lower() == "b":
            self.side_to_move = BLACK
        else:
            raise ValueError(f"Invalid active color '{active_color}' in FEN")

        # 3. Parse Castling Rights
        self.castling_rights = 0
        if "K" in castling:
            self.castling_rights |= WHITE_OO
        if "Q" in castling:
            self.castling_rights |= WHITE_OOO
        if "k" in castling:
            self.castling_rights |= BLACK_OO
        if "q" in castling:
            self.castling_rights |= BLACK_OOO

        # 4. Parse En Passant Target Square
        if ep_square != "-" and ep_square.lower() in SQUARE_MAP:
            self.en_passant = SQUARE_MAP[ep_square.lower()]
        else:
            self.en_passant = None

        # 5. Parse Halfmove Clock & Fullmove Number
        if len(tokens) > 4:
            self.halfmove_clock = int(tokens[4])
        else:
            self.halfmove_clock = 0

        if len(tokens) > 5:
            self.fullmove_number = int(tokens[5])
        else:
            self.fullmove_number = 1

        # Initialize Zobrist key and repetition history
        self.zobrist_key = compute_zobrist(self)
        self.repetition_history = [self.zobrist_key]

    def to_fen(self) -> str:
        """
        Serialize current board state into a standard 6-token FEN string.
        """
        fen_parts: list[str] = []

        # 1. Piece Placement
        ranks: list[str] = []
        for rank in range(7, -1, -1):
            rank_str = ""
            empty_count = 0
            for file in range(8):
                sq = (rank << 3) | file
                pt, color = self.piece_at(sq)
                if pt is None or color is None:
                    empty_count += 1
                else:
                    if empty_count > 0:
                        rank_str += str(empty_count)
                        empty_count = 0
                    char = PIECE_CHARS[pt]
                    rank_str += char if color == WHITE else char.lower()
            if empty_count > 0:
                rank_str += str(empty_count)
            ranks.append(rank_str)
        fen_parts.append("/".join(ranks))

        # 2. Active Color
        fen_parts.append("w" if self.side_to_move == WHITE else "b")

        # 3. Castling Rights
        castling_str = ""
        if self.castling_rights & WHITE_OO:
            castling_str += "K"
        if self.castling_rights & WHITE_OOO:
            castling_str += "Q"
        if self.castling_rights & BLACK_OO:
            castling_str += "k"
        if self.castling_rights & BLACK_OOO:
            castling_str += "q"
        fen_parts.append(castling_str if castling_str else "-")

        # 4. En Passant Square
        fen_parts.append(square_name(self.en_passant))

        # 5. Halfmove Clock & Fullmove Number
        fen_parts.append(str(self.halfmove_clock))
        fen_parts.append(str(self.fullmove_number))

        return " ".join(fen_parts)

    def fen(self) -> str:
        """Convenience alias for to_fen()."""
        return self.to_fen()

    def push_state(self, captured_piece: Optional[int] = None) -> UndoState:
        """
        Save current state before a move execution onto the undo stack.
        Returns the saved UndoState.
        """
        undo = UndoState(
            captured_piece=captured_piece,
            castling_rights=self.castling_rights,
            en_passant=self.en_passant,
            halfmove_clock=self.halfmove_clock,
            zobrist_key=self.zobrist_key,
        )
        self.state_history.append(undo)
        return undo

    def pop_state(self) -> UndoState:
        """
        Pop and restore prior state from the undo stack.
        Returns the popped UndoState.
        """
        if not self.state_history:
            raise IndexError("Cannot pop from empty board state history")
        undo = self.state_history.pop()
        self.castling_rights = undo.castling_rights
        self.en_passant = undo.en_passant
        self.halfmove_clock = undo.halfmove_clock
        self.zobrist_key = undo.zobrist_key
        return undo

    def make_move(self, move: int) -> bool:
        """
        Execute move on board state, update bitboards, castling rights,
        en passant square, clocks, and incremental Zobrist hash.
        """
        from_sq = from_square(move)
        to_sq = to_square(move)
        flags = move_flags(move)

        us = self.side_to_move
        them = opponent(us)

        pt = self.piece_type_at(from_sq)
        if pt is None:
            raise ValueError(f"No piece at from_sq {square_name(from_sq)}")

        # Identify captured piece
        if is_en_passant(move):
            cap_pt: Optional[int] = PAWN
        else:
            cap_pt = self.piece_type_at(to_sq)

        # Save undo state
        self.push_state(captured_piece=cap_pt)

        # Update clocks
        if pt == PAWN or cap_pt is not None:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1

        if us == BLACK:
            self.fullmove_number += 1

        # 1. Remove moving piece from from_sq
        self.pieces[pt] = clear_bit(self.pieces[pt], from_sq)
        self.colors[us] = clear_bit(self.colors[us], from_sq)
        self.zobrist_key ^= PIECE_KEYS[pt][us][from_sq]

        # 2. Remove captured piece
        if cap_pt is not None:
            if is_en_passant(move):
                ep_cap_sq = make_square(square_file(to_sq), square_rank(from_sq))
                self.pieces[PAWN] = clear_bit(self.pieces[PAWN], ep_cap_sq)
                self.colors[them] = clear_bit(self.colors[them], ep_cap_sq)
                self.zobrist_key ^= PIECE_KEYS[PAWN][them][ep_cap_sq]
            else:
                self.pieces[cap_pt] = clear_bit(self.pieces[cap_pt], to_sq)
                self.colors[them] = clear_bit(self.colors[them], to_sq)
                self.zobrist_key ^= PIECE_KEYS[cap_pt][them][to_sq]

        # 3. Place moved / promoted piece on to_sq
        dest_pt = promotion_piece_type(move) if is_promotion(move) else pt
        self.pieces[dest_pt] = set_bit(self.pieces[dest_pt], to_sq)
        self.colors[us] = set_bit(self.colors[us], to_sq)
        self.zobrist_key ^= PIECE_KEYS[dest_pt][us][to_sq]

        # 4. Handle Castling rook move
        if flags == FLAG_KING_CASTLE:
            if us == WHITE:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], H1)
                self.colors[WHITE] = clear_bit(self.colors[WHITE], H1)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], F1)
                self.colors[WHITE] = set_bit(self.colors[WHITE], F1)
                self.zobrist_key ^= PIECE_KEYS[ROOK][WHITE][H1] ^ PIECE_KEYS[ROOK][WHITE][F1]
            else:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], H8)
                self.colors[BLACK] = clear_bit(self.colors[BLACK], H8)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], F8)
                self.colors[BLACK] = set_bit(self.colors[BLACK], F8)
                self.zobrist_key ^= PIECE_KEYS[ROOK][BLACK][H8] ^ PIECE_KEYS[ROOK][BLACK][F8]
        elif flags == FLAG_QUEEN_CASTLE:
            if us == WHITE:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], A1)
                self.colors[WHITE] = clear_bit(self.colors[WHITE], A1)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], D1)
                self.colors[WHITE] = set_bit(self.colors[WHITE], D1)
                self.zobrist_key ^= PIECE_KEYS[ROOK][WHITE][A1] ^ PIECE_KEYS[ROOK][WHITE][D1]
            else:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], A8)
                self.colors[BLACK] = clear_bit(self.colors[BLACK], A8)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], D8)
                self.colors[BLACK] = set_bit(self.colors[BLACK], D8)
                self.zobrist_key ^= PIECE_KEYS[ROOK][BLACK][A8] ^ PIECE_KEYS[ROOK][BLACK][D8]

        # 5. Update Castling Rights & Zobrist
        old_castling = self.castling_rights
        new_castling = old_castling & CASTLING_RIGHTS_UPDATE[from_sq] & CASTLING_RIGHTS_UPDATE[to_sq]
        if new_castling != old_castling:
            self.castling_rights = new_castling
            self.zobrist_key ^= CASTLING_KEYS[old_castling] ^ CASTLING_KEYS[new_castling]

        # 6. Update En Passant & Zobrist
        if self.en_passant is not None:
            self.zobrist_key ^= EP_KEYS[square_file(self.en_passant)]
            self.en_passant = None

        if flags == FLAG_DOUBLE_PAWN_PUSH:
            ep_sq = (from_sq + to_sq) >> 1
            self.en_passant = ep_sq
            self.zobrist_key ^= EP_KEYS[square_file(ep_sq)]

        # 7. Switch side to move & Zobrist
        self.side_to_move = them
        self.zobrist_key ^= SIDE_KEY

        # 8. Record repetition history
        self.repetition_history.append(self.zobrist_key)
        return True

    def unmake_move(self, move: int) -> None:
        """
        Revert move from undo stack, restoring pieces, castling rights,
        en passant, clocks, and Zobrist key.
        """
        them = self.side_to_move
        us = opponent(them)
        self.side_to_move = us

        undo = self.pop_state()
        if self.repetition_history:
            self.repetition_history.pop()

        if us == BLACK:
            self.fullmove_number -= 1

        from_sq = from_square(move)
        to_sq = to_square(move)
        flags = move_flags(move)

        # 1. Remove piece from to_sq
        curr_pt = self.piece_type_at(to_sq)
        if curr_pt is not None:
            self.pieces[curr_pt] = clear_bit(self.pieces[curr_pt], to_sq)
            self.colors[us] = clear_bit(self.colors[us], to_sq)

        # 2. Put original piece back on from_sq
        orig_pt = PAWN if (is_promotion(move) or flags == FLAG_DOUBLE_PAWN_PUSH) else curr_pt
        if orig_pt is not None:
            self.pieces[orig_pt] = set_bit(self.pieces[orig_pt], from_sq)
            self.colors[us] = set_bit(self.colors[us], from_sq)

        # 3. Restore captured piece
        if undo.captured_piece is not None:
            if is_en_passant(move):
                ep_cap_sq = make_square(square_file(to_sq), square_rank(from_sq))
                self.pieces[PAWN] = set_bit(self.pieces[PAWN], ep_cap_sq)
                self.colors[them] = set_bit(self.colors[them], ep_cap_sq)
            else:
                self.pieces[undo.captured_piece] = set_bit(self.pieces[undo.captured_piece], to_sq)
                self.colors[them] = set_bit(self.colors[them], to_sq)

        # 4. Restore castling rook
        if flags == FLAG_KING_CASTLE:
            if us == WHITE:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], F1)
                self.colors[WHITE] = clear_bit(self.colors[WHITE], F1)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], H1)
                self.colors[WHITE] = set_bit(self.colors[WHITE], H1)
            else:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], F8)
                self.colors[BLACK] = clear_bit(self.colors[BLACK], F8)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], H8)
                self.colors[BLACK] = set_bit(self.colors[BLACK], H8)
        elif flags == FLAG_QUEEN_CASTLE:
            if us == WHITE:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], D1)
                self.colors[WHITE] = clear_bit(self.colors[WHITE], D1)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], A1)
                self.colors[WHITE] = set_bit(self.colors[WHITE], A1)
            else:
                self.pieces[ROOK] = clear_bit(self.pieces[ROOK], D8)
                self.colors[BLACK] = clear_bit(self.colors[BLACK], D8)
                self.pieces[ROOK] = set_bit(self.pieces[ROOK], A8)
                self.colors[BLACK] = set_bit(self.colors[BLACK], A8)

    def copy(self) -> "Board":
        """Return an independent copy of this Board instance."""
        new_board = Board.__new__(Board)
        new_board.pieces = list(self.pieces)
        new_board.colors = list(self.colors)
        new_board.side_to_move = self.side_to_move
        new_board.castling_rights = self.castling_rights
        new_board.en_passant = self.en_passant
        new_board.halfmove_clock = self.halfmove_clock
        new_board.fullmove_number = self.fullmove_number
        new_board.zobrist_key = self.zobrist_key
        new_board.state_history = list(self.state_history)
        new_board.repetition_history = list(self.repetition_history)
        return new_board

    # Draw Detection Methods

    def is_fifty_moves(self) -> bool:
        """
        Return True if 50-move rule applies (100 half-moves without capture or pawn move).
        """
        return self.halfmove_clock >= 100

    def is_repetition(self, count: int = 3) -> bool:
        """
        Return True if the current position has occurred `count` or more times
        since the last irreversible move.
        """
        if len(self.repetition_history) < count:
            return False

        # Look back up to halfmove_clock moves in repetition history
        history_window = min(len(self.repetition_history), self.halfmove_clock + 1)
        curr_key = self.zobrist_key
        occurrences = sum(
            1 for key in self.repetition_history[-history_window:] if key == curr_key
        )
        return occurrences >= count

    def is_threefold_repetition(self) -> bool:
        """Return True if threefold repetition draw has occurred."""
        return self.is_repetition(3)

    def is_insufficient_material(self) -> bool:
        """
        Check if the position has insufficient material to force checkmate:
        - K vs K
        - K+N vs K
        - K+B vs K
        - K+B vs K+B (when both bishops are on same-colored squares)
        """
        # Any pawns, rooks, or queens mean material is sufficient
        if (
            self.pieces[PAWN] != 0
            or self.pieces[ROOK] != 0
            or self.pieces[QUEEN] != 0
        ):
            return False

        w_knights = count_bits(self.pieces[KNIGHT] & self.colors[WHITE])
        b_knights = count_bits(self.pieces[KNIGHT] & self.colors[BLACK])
        w_bishops = count_bits(self.pieces[BISHOP] & self.colors[WHITE])
        b_bishops = count_bits(self.pieces[BISHOP] & self.colors[BLACK])

        total_minors = w_knights + b_knights + w_bishops + b_bishops

        # K vs K
        if total_minors == 0:
            return True

        # K+N vs K or K+B vs K
        if total_minors == 1:
            return True

        # K+B vs K+B with both bishops on the same square color
        if (
            w_bishops == 1
            and b_bishops == 1
            and w_knights == 0
            and b_knights == 0
        ):
            w_bishop_sq = get_lsb(self.pieces[BISHOP] & self.colors[WHITE])
            b_bishop_sq = get_lsb(self.pieces[BISHOP] & self.colors[BLACK])
            w_is_dark = bool(DARK_SQUARES_BB & (1 << w_bishop_sq))
            b_is_dark = bool(DARK_SQUARES_BB & (1 << b_bishop_sq))
            if w_is_dark == b_is_dark:
                return True

        return False

    def is_draw(self) -> bool:
        """
        Evaluate if current position is drawn by fifty-move rule,
        threefold repetition, or insufficient material.
        (Stalemate is evaluated via move generation in Phase 2).
        """
        return (
            self.is_fifty_moves()
            or self.is_threefold_repetition()
            or self.is_insufficient_material()
        )

    def __str__(self) -> str:
        lines = ["\n  +---+---+---+---+---+---+---+---+"]
        for rank in range(7, -1, -1):
            row = [f"{rank + 1} |"]
            for file in range(8):
                sq = (rank << 3) | file
                pt, color = self.piece_at(sq)
                if pt is not None and color is not None:
                    char = PIECE_CHARS[pt]
                    symbol = char if color == WHITE else char.lower()
                else:
                    symbol = " "
                row.append(f" {symbol} |")
            lines.append("".join(row))
            lines.append("  +---+---+---+---+---+---+---+---+")
        lines.append("    a   b   c   d   e   f   g   h\n")

        castling_str = ""
        if self.castling_rights & WHITE_OO:
            castling_str += "K"
        if self.castling_rights & WHITE_OOO:
            castling_str += "Q"
        if self.castling_rights & BLACK_OO:
            castling_str += "k"
        if self.castling_rights & BLACK_OOO:
            castling_str += "q"

        lines.append(f"Side to move: {'White' if self.side_to_move == WHITE else 'Black'}")
        lines.append(f"Castling:     {castling_str or '-'}")
        lines.append(f"En Passant:   {square_name(self.en_passant)}")
        lines.append(f"Halfmove:     {self.halfmove_clock}")
        lines.append(f"Fullmove:     {self.fullmove_number}")
        lines.append(f"Zobrist Key:  0x{self.zobrist_key:016X}\n")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"Board('{self.to_fen()}')"
