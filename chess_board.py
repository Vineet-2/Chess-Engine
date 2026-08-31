"""
Backward-compatible root module exposing the Board representation and bitboard utilities.
Delegates implementation to the modular `engine` package.
"""

from engine import (  # noqa: F401
    ALL_SQUARES_BB,
    BLACK,
    BLACK_OO,
    BLACK_OOO,
    CASTLE_ALL,
    CASTLE_BLACK,
    CASTLE_WHITE,
    COLORS,
    EMPTY_BB,
    KING,
    KNIGHT,
    BISHOP,
    NUM_PIECE_TYPES,
    PAWN,
    PIECE_CHARS,
    PIECE_CHAR_TO_TYPE,
    PIECE_NAMES,
    PIECE_TYPES,
    QUEEN,
    ROOK,
    SQUARE_BB,
    SQUARE_MAP,
    SQUARES,
    STARTING_FEN,
    TYPE_TO_PIECE_CHAR,
    UNICODE_PIECES,
    WHITE,
    WHITE_OO,
    WHITE_OOO,
    Board,
    UndoState,
    bitboard_to_squares,
    clear_bit,
    compute_zobrist,
    count_bits,
    get_bit,
    get_lsb,
    get_msb,
    make_square,
    opponent,
    pop_lsb,
    print_bitboard,
    set_bit,
    square_file,
    square_index,
    square_name,
    square_rank,
    toggle_bit,
)

if __name__ == "__main__":
    board = Board()
    print("=== Chess Engine Board (Phase 1) ===")
    print(board)
    print("FEN:", board.to_fen())
    print("Is Fifty Moves Draw?:", board.is_fifty_moves())
    print("Is Repetition Draw?:", board.is_threefold_repetition())
    print("Is Insufficient Material?:", board.is_insufficient_material())