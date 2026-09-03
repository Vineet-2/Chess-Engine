# Technical Architecture & Design Decisions: Python Bitboard Chess Engine

This document provides a comprehensive breakdown of all engineering, data structure, and algorithmic design decisions implemented across the `engine/` codebase.

---

## Table of Contents
1. [Core Architectural Philosophy](#1-core-architectural-philosophy)
2. [engine/types.py — Type Definitions & Coordinate Mapping](#2-enginetypespy--type-definitions--coordinate-mapping)
3. [engine/bitboard.py — 64-Bit Intrinsics & Bit Manipulation](#3-enginebitboardpy--64-bit-intrinsics--bit-manipulation)
4. [engine/zobrist.py — 64-Bit Zobrist Hashing Keys](#4-enginezobristpy--64-bit-zobrist-hashing-keys)
5. [engine/board.py — Board State Representation & Mutation Lifecycle](#5-engineboardpy--board-state-representation--mutation-lifecycle)
6. [engine/move.py — Compact 16-Bit Packed Move Encoding](#6-enginemovepy--compact-16-bit-packed-move-encoding)
7. [engine/movegen.py — Precomputed Attack Tables & Move Generator](#7-enginemovegenpy--precomputed-attack-tables--move-generator)
8. [engine/perft.py — Move Tree Verification & Diagnostic Framework](#8-engineperftpy--move-tree-verification--diagnostic-framework)
9. [engine/evaluate.py — Positional Evaluation & Phase Tapering](#9-engineevaluatepy--positional-evaluation--phase-tapering)
10. [engine/tt.py — Transposition Table & Mate Score Normalization](#10-enginettpy--transposition-table--mate-score-normalization)
11. [engine/search.py — Negamax Alpha-Beta, Move Ordering & Quiescence](#11-enginesearchpy--negamax-alpha-beta-move-ordering--quiescence)
12. [engine/uci.py — UCI Protocol Driver & Asynchronous Execution](#12-engineucipy--uci-protocol-driver--asynchronous-execution)

---

## 1. Core Architectural Philosophy

Traditional chess engines written in high-level languages often suffer from:
1. **Garbage Collection Overhead:** Creating temporary objects (e.g. `class Move`, `class Piece`, `class Square`) on millions of node expansions triggers severe GC pauses.
2. **Object Copying Inefficiency:** Deep-copying board states during recursive tree searches wastes CPU cycles and memory bandwidth.
3. **Iterative Traversal Slowness:** Looping through 64 squares or 2D matrices ($8 \times 8$) is fundamentally slower than single-instruction bitwise math.

### The Solution: Bitboard Architecture + Value Types
- **Represent states as 64-bit integers (`int` in Python).**
- **Encode moves as compact 16-bit primitives.**
- **Use an reversible mutation stack (`make_move()` / `unmake_move()`) with zero object allocation.**
- **Precompute lookup tables** so that attack checks require $O(1)$ bitwise operations instead of iterative ray scans.

---

## 2. `engine/types.py` — Type Definitions & Coordinate Mapping

### What It Does
Defines fundamental chess constants: piece types, colors, square indices, rank/file coordinate helpers, castling bitmasks, and string lookups.

### Data Structure Choices & Rationale
1. **Little-Endian Rank-File (LERF) Square Mapping (`0..63`):**
   - $a1 = 0, b1 = 1, \dots, h1 = 7, a2 = 8, \dots, h8 = 63$.
   - **Why:** Bit $i$ of a 64-bit integer directly corresponds to square $i$.
   - Square arithmetic is purely bitwise:
     - Rank: `sq >> 3` (replaces integer division `sq // 8`).
     - File: `sq & 7` (replaces modulo `sq % 8`).
     - Square from coordinates: `(rank << 3) | file`.
2. **Raw Integer Enums (0-Indexed):**
   - `WHITE = 0, BLACK = 1`
   - `PAWN = 0, KNIGHT = 1, BISHOP = 2, ROOK = 3, QUEEN = 4, KING = 5`
   - **Why:** Using consecutive primitive integers (`0..5` and `0..1`) enables direct indexing into lookup arrays (`array[piece_type]` or `array[color]`) without dictionary hashing overhead.
3. **Bitmask Castling Flags (4-Bit Integer):**
   - `WHITE_OO = 1 (0001)`, `WHITE_OOO = 2 (0010)`, `BLACK_OO = 4 (0100)`, `BLACK_OOO = 8 (1000)`.
   - **Why:** Full castling permissions fit in a single 4-bit integer (`0..15`). Updating permissions is a single bitwise AND: `castling_rights &= mask`.

---

## 3. `engine/bitboard.py` — 64-Bit Intrinsics & Bit Manipulation

### What It Does
Implements low-level bitboard intrinsics for querying, setting, toggling, and iterating over active bits in 64-bit integers.

### Key Decisions & Rationale
1. **Precomputed Single-Bit Masks (`SQUARE_BB`):**
   - Pre-allocates a 64-element tuple `(1 << 0, 1 << 1, ..., 1 << 63)`.
   - **Why:** Replaces runtime shift operations `1 << sq` with instant array indexing `SQUARE_BB[sq]`.
2. **`count_bits(bb)` via `int.bit_count()`:**
   - Leverages Python 3.10+'s built-in `int.bit_count()`, which maps directly to the hardware `POPCNT` CPU instruction in CPython.
3. **Bit Scanning (`get_lsb`, `pop_lsb`):**
   - `(bb & -bb).bit_length() - 1`: Isolates the Least Significant Bit (LSB) in $O(1)$ arithmetic using two's complement without looping.
   - `pop_lsb(bb)`: Clears the LSB via `bb & (bb - 1)` (Kernighan’s algorithm) and returns both the modified bitboard and extracted square index.
4. **`bitboard_to_squares(bb)` Generator:**
   - Yields square indices by repeatedly clearing the LSB.
   - **Why:** Extremely fast square extraction—only loops over *occupied* squares rather than testing all 64 squares.

---

## 4. `engine/zobrist.py` — 64-Bit Zobrist Hashing Keys

### What It Does
Precomputes deterministic pseudo-random 64-bit numbers used to incrementally compute a unique hash key for every board position.

### Data Structure Choices
- `PIECE_KEYS[6][2][64]`: Random numbers for every (PieceType, Color, Square) combination.
- `CASTLING_KEYS[16]`: Random numbers for all 16 castling permission combinations (`0..15`).
- `EP_KEYS[8]`: Random numbers for active en passant files (`0..7`).
- `SIDE_KEY`: A single random number toggled when it is Black's turn to move.

### Why This Choice?
- **Incremental $O(1)$ Hash Updates:** When moving a piece from square $A$ to square $B$, updating the Zobrist key requires only three XOR operations:
  $$\text{Key} \gets \text{Key} \oplus \text{Key}(piece, A) \oplus \text{Key}(piece, B)$$
- **Threefold Repetition & TT Keying:** Enables instant comparison of positions across the entire search tree and serves as the primary hash table key for the Transposition Table.

---

## 5. `engine/board.py` — Board State Representation & Mutation Lifecycle

### What It Does
Represents complete board state, provides standard FEN string parsing/serialization, maintains the state history stack for `make_move()` / `unmake_move()`, and implements draw detection rules.

### Data Structure Choices & Rationale
1. **Decomposed Bitboard Arrays:**
   - `pieces: list[int]` (6 integers: Pawns, Knights, Bishops, Rooks, Queens, Kings).
   - `colors: list[int]` (2 integers: White, Black).
   - **Why:**
     - Friendly pieces: `colors[us]`
     - Opponent pieces: `colors[them]`
     - Total occupied squares: `colors[WHITE] | colors[BLACK]`
     - Specific piece of active color: `pieces[pt] & colors[us]`
     - Empty squares: `~(colors[WHITE] | colors[BLACK]) & ALL_SQUARES_BB`
     All fundamental board queries execute in 1–2 bitwise CPU operations.
2. **`UndoState` Dataclass with `slots=True`:**
   - Stores only irreversible state variables:
     - `captured_piece: Optional[int]`
     - `castling_rights: int`
     - `en_passant: Optional[int]`
     - `halfmove_clock: int`
     - `zobrist_key: int`
   - **Why:** `__slots__` eliminates Python's per-instance `__dict__` dictionary overhead, creating lightweight C-like structs that push/pop onto `state_history` in microseconds.
3. **In-Place Mutation Lifecycle (`make_move` / `unmake_move`):**
   - **Why Avoid Deepcopy:** Cloning a board instance takes $\approx 5\text{–}10\,\mu\text{s}$; pushing an `UndoState` takes $\approx 0.1\,\mu\text{s}$ (50x–100x faster).
   - Bitboards, clocks, castling rights, and Zobrist keys are incrementally toggled forward on `make_move()` and restored on `unmake_move()`.
4. **Castling Rights Fast-Clear Table (`CASTLING_RIGHTS_UPDATE[64]`):**
   - Precomputes bitmasks for all 64 squares:
     - Corner squares (A1, H1, A8, H8) and king squares (E1, E8) contain bitmasks that clear corresponding rights if a rook/king moves *or* is captured.
     - All other squares contain `0b1111` (15).
   - **Why:** Instead of multiple conditional `if` checks on every move:
     $$\text{castling\_rights} \gets \text{castling\_rights} \ \& \ \text{MASK}[from\_sq] \ \& \ \text{MASK}[to\_sq]$$
5. **Draw Detection:**
   - `is_fifty_moves()`: Checks if `halfmove_clock >= 100`.
   - `is_threefold_repetition()`: Scans `repetition_history` window back to the last irreversible move.
   - `is_insufficient_material()`: Fast bitboard check detecting K vs K, K+N vs K, K+B vs K, and same-colored bishop K+B vs K+B.

---

## 6. `engine/move.py` — Compact 16-Bit Packed Move Encoding

### What It Does
Encodes all move information (origin square, destination square, special flags) into a single 16-bit integer primitive, and provides UCI string serialization (`e2e4`, `e7e8q`).

### Bit Layout Design
```text
Bits  0..5  (6 bits): from_square (0..63)
Bits  6..11 (6 bits): to_square   (0..63)
Bits 12..15 (4 bits): move flags  (0..15)
```

| Flag | Value | Binary | Meaning |
| :--- | :--- | :--- | :--- |
| `FLAG_QUIET` | 0 | `0000` | Regular quiet move |
| `FLAG_DOUBLE_PAWN_PUSH` | 1 | `0001` | Double pawn push (creates en passant square) |
| `FLAG_KING_CASTLE` | 2 | `0010` | Kingside castling ($O-O$) |
| `FLAG_QUEEN_CASTLE` | 3 | `0011` | Queenside castling ($O-O-O$) |
| `FLAG_CAPTURE` | 4 | `0100` | Standard piece capture |
| `FLAG_EP_CAPTURE` | 5 | `0101` | En passant pawn capture |
| `FLAG_PROMO_KNIGHT` | 8 | `1000` | Quiet promotion to Knight |
| `FLAG_PROMO_BISHOP` | 9 | `1001` | Quiet promotion to Bishop |
| `FLAG_PROMO_ROOK` | 10 | `1010` | Quiet promotion to Rook |
| `FLAG_PROMO_QUEEN` | 11 | `1011` | Quiet promotion to Queen |
| `FLAG_PROMO_CAP_KNIGHT` | 12 | `1100` | Capture promotion to Knight |
| `FLAG_PROMO_CAP_BISHOP` | 13 | `1101` | Capture promotion to Bishop |
| `FLAG_PROMO_CAP_ROOK` | 14 | `1110` | Capture promotion to Rook |
| `FLAG_PROMO_CAP_QUEEN` | 15 | `1111` | Capture promotion to Queen |

### Why This Choice?
- **Zero Allocation:** Storing and sorting moves in search is purely integer manipulation (no Python object instantiation).
- **Fast Trait Extraction:**
  - `is_capture(move)`: `(flags & 4) != 0 or flags == 5`
  - `is_promotion(move)`: `flags >= 8`
  - `is_castling(move)`: `flags == 2 or flags == 3`

---

## 7. `engine/movegen.py` — Precomputed Attack Tables & Move Generator

### What It Does
Computes attack sets, checks king safety, and generates pseudo-legal and strictly legal moves.

### Design Choices & Algorithmic Pipelines
1. **Precomputed Leaper Tables (`KNIGHT_ATTACKS[64]`, `KING_ATTACKS[64]`, `PAWN_ATTACKS[2][64]`):**
   - Computed once at module import.
   - Attack sets for Knights, Kings, and Pawns are retrieved in a single memory lookup without runtime computation.
2. **Directional Ray Casting for Sliders (`DIRECTIONAL_RAYS[8][64]`):**
   - 8 cardinal/diagonal directions (North, South, East, West, NE, NW, SE, SW) precompute ordered lists of target squares.
   - Ray traversal stops at the first occupied square, yielding the exact attack set.
3. **Reciprocal Attack Detection (`is_square_attacked`):**
   - To check if square `sq` is attacked by `attacking_color`:
     - Test if a Knight on `sq` attacks an enemy Knight.
     - Test if a King on `sq` attacks an enemy King.
     - Test if a Pawn on `sq` attacks an enemy Pawn.
     - Cast rays outward from `sq` to see if they hit enemy Bishops, Rooks, or Queens.
   - **Why:** Casting rays from the target square outward is drastically faster than iterating through all opponent pieces on the board.
4. **Pseudo-Legal + In-Check Validation Filter:**
   - `generate_pseudo_legal_moves()` produces moves matching board geometry and occupancy rules.
   - `generate_legal_moves()` plays each pseudo-legal move via `board.make_move()`, checks `not is_in_check(board, us)`, and reverts via `board.unmake_move()`.
   - **Why:** Avoids writing complex pin-detection and check-evasion branches while guaranteeing 100% legal moves.

---

## 8. `engine/perft.py` — Move Tree Verification & Diagnostic Framework

### What It Does
Traverses the move tree to depth $N$, counting leaf nodes and statistical categories (captures, en passant, castling, promotions, checks, checkmates).

### Key Tools
- **`perft(board, depth)`:** Standard recursive counter for verifying node counts.
- **`perft_divide(board, depth)`:** Breaks down leaf counts per root move, enabling move-by-move comparison against reference engines (e.g. Stockfish) to isolate any rule discrepancies.
- **`PerftResults`:** Additive dataclass accumulating categorized leaf metrics.

---

## 9. `engine/evaluate.py` — Positional Evaluation & Phase Tapering

### What It Does
Computes static positional evaluation (in centipawns) relative to the side to move using material weights, Piece-Square Tables (PSTs), game phase tapering, and structural bonuses.

### Data Structures & Algorithmic Choices
1. **Piece-Square Tables (PeSTO / CPW):**
   - 6 tables for MiddleGame (`PST_MG`) and 6 tables for EndGame (`PST_EG`).
   - Defined from White's perspective; Black squares are evaluated via rank-mirroring: `pst_sq = sq ^ 56`.
2. **Tapered Phase Evaluation:**
   - Non-pawn pieces contribute to a game phase value ($0 \le phase \le 24$):
     - Knight: 1, Bishop: 1, Rook: 2, Queen: 4.
   - Final score is smoothly interpolated:
     $$\text{Score} = \frac{\text{Score}_{\text{MG}} \times phase + \text{Score}_{\text{EG}} \times (24 - phase)}{24}$$
   - **Why:** Eliminates sharp evaluation discontinuities between opening, middlegame, and endgame.
3. **Pawn Structure & Positional Terms:**
   - Bishop pair bonus (+30 cp MG, +45 cp EG).
   - Doubled pawn penalties (-15 cp per doubled pawn).
   - Isolated pawn penalties (-15 cp for pawns with no friendly pawns on adjacent files).
4. **Negamax Relative Scoring:**
   - Always returns score relative to `board.side_to_move` (positive = active player advantage).

---

## 10. `engine/tt.py` — Transposition Table & Mate Score Normalization

### What It Does
Maintains an in-memory hash table of previously searched positions keyed by 64-bit Zobrist hashes.

### Data Structure Choices
1. **`TTEntry` Dataclass with `slots=True`:**
   - `key: int`, `depth: int`, `score: int`, `flag: int`, `best_move: Optional[int]`, `age: int`.
2. **Bound Flags:**
   - `TT_EXACT (0)`: Exact evaluation (PV-node).
   - `TT_LOWERBOUND (1)`: Fail-high beta cutoff (score $\ge \beta$).
   - `TT_UPPERBOUND (2)`: Fail-low all-node (score $\le \alpha$).
3. **Replacement Strategy:**
   - Priority: `new generation > deeper depth >= existing depth`.
   - Prevents table stagnation while preserving deeply-searched branches.
4. **Mate Score Normalization:**
   - When storing checkmate scores: `stored_score = score + ply` (relative to root).
   - When retrieving: `retrieved_score = stored_score - ply`.
   - **Why:** Prevents transposition table collisions from confusing a mate-in-2 at ply 1 with a mate-in-2 at ply 5.

---

## 11. `engine/search.py` — Negamax Alpha-Beta, Move Ordering & Quiescence

### What It Does
Implements the core game-tree search engine with iterative deepening, alpha-beta cutoffs, quiescence search, and heuristic move ordering.

### Key Components & Ordering Hierarchy
1. **Move Ordering Pipeline:**
   Ordering moves most-promising first maximizes alpha-beta cutoffs:
   ```text
   Priority 1: TT Hash Move (10,000,000 pts)
   Priority 2: Queen Promotions (9,000,000 pts)
   Priority 3: MVV-LVA Captures (1,000,000 + Victim*10 - Attacker)
   Priority 4: Killer Move 1 (800,000 pts)
   Priority 5: Killer Move 2 (700,000 pts)
   Priority 6: History Heuristic table (0..500,000 pts)
   ```
2. **Quiescence Search (`quiescence`):**
   - Evaluates captures recursively after `depth == 0`.
   - Employs **Stand-Pat Cutoffs**: If static evaluation beats $\beta$, cut off immediately without evaluating captures.
   - **Why:** Eliminates the "horizon effect" where the engine might blunder pieces just beyond search depth.
3. **Check Extension:**
   - If the active king is in check, depth is extended by +1 ply to ensure forced check responses are fully analyzed.
4. **Iterative Deepening & Time Control:**
   - Searches depth 1, then depth 2, then depth 3...
   - Dynamically calculates time allocation per move from `wtime`, `btime`, and `winc`.
   - Periodically checks elapsed time every 2,048 nodes (`nodes & 2047 == 0`) using fast bitwise masking.

---

## 12. `engine/uci.py` — UCI Protocol Driver & Asynchronous Execution

### What It Does
Implements full Universal Chess Interface (UCI) protocol compliance for communication with tournament chess GUIs and interactive terminals.

### Design Decisions
1. **Dedicated Worker Thread for Search:**
   - Searches execute inside `threading.Thread(target=self._execute_search, daemon=True)`.
   - **Why:** The main thread remains responsive to incoming `stop`, `isready`, or `quit` commands from the GUI while the engine is deep in search calculations.
2. **Dynamic Time Budget Calculation:**
   $$\text{Allocated Time} = \frac{\text{Time Left}}{\text{Moves Left (default 30)}} + 0.75 \times \text{Increment}$$
   - Safety caps prevent flagging under bullet/blitz time controls.
3. **Standard UCI Output Streaming:**
   - Streams formatted progress lines during iterative deepening:
     `info depth <N> score cp <X> nodes <Y> nps <Z> time <T> pv <moves>`
   - Concludes search with `bestmove <move> (ponder <move>)`.

---

## 13. Summary Matrix of Design Choices

| Area | Traditional Approach | Our Engine Design | Primary Benefit |
| :--- | :--- | :--- | :--- |
| **Board State** | 2D $8\times 8$ array or object grid | 64-bit Bitboards (`int`) | $O(1)$ bitwise ray casting and masking |
| **Move Object** | Class instances (`Move(from, to, ...)`) | 16-bit packed integer primitive | Zero GC allocation overhead |
| **Move Search** | Copying board state (`copy.deepcopy()`) | In-place `make_move()` / `unmake_move()` | 50x–100x faster node transitions |
| **Evaluation** | Dynamic square iteration | Precomputed PSTs + Phase Tapering | Smooth endgame transition, instant lookups |
| **Search Tree** | Plain Minimax | Negamax + Alpha-Beta + Quiescence | Massive tree reduction ($O(b^{d/2})$) |
| **Transposition** | No caching | 64-bit Zobrist Hashing + Aging TT | Re-uses sub-tree calculations across plies |
| **I/O Protocol** | Custom text interface | Standard UCI Protocol + Threading | Native GUI compatibility (Arena, Cutechess, Lichess) |
