# Python Chess Engine Architecture & Development Roadmap

A modular, high-performance bitboard-based chess engine implemented in Python. This document outlines the architectural blueprint, design decisions, algorithmic pipelines, and step-by-step roadmap for building, validating, and optimizing the engine from scratch.

---

## 1. Project Overview & Design Philosophy

The primary objective is to build a fully compliant, bug-free, and tournament-ready chess engine supporting the **Universal Chess Interface (UCI)** protocol. 

### Key Design Tenets
1. **Bitboard Representation:** Represent board state and piece placements using 64-bit integers (`uint64_t` equivalent in Python). Bitwise logic replaces iterative loops for ray casting, piece masking, and attack detection.
2. **Deterministic Move Generation:** Split move generation into pseudo-legal generation and in-check verification to minimize validation overhead.
3. **Rigorous Perft Verification:** Zero tolerance for move generation bugs. Every phase is verified against standardized Perft (Performance Test) test suites.
4. **Negamax with Alpha-Beta Pruning:** Standardized search framework leveraging alpha-beta cutoffs, quiescence search, and heuristic move ordering.
5. **Clean Modular Architecture:** Strict decoupling between board representation, move generation, search, evaluation, and communication protocol.

---

## 2. Directory Structure & Module Breakdown

```text
chess_engine/
│
├── engine/
│   ├── __init__.py
│   ├── types.py            # Enums, constants (Colors, Pieces, Squares, Castling flags)
│   ├── bitboard.py         # Bit manipulation intrinsics, square masks, attack tables
│   ├── board.py            # Board state struct, FEN parser/serializer, state stack
│   ├── move.py             # Move bit-packing, move flags (Promotions, Castling, En Passant)
│   ├── movegen.py          # Pseudo-legal and legal move generators
│   ├── perft.py            # Perft testing framework and debugging tools
│   ├── evaluate.py         # Static evaluation: Material, PSTs, Pawn structure, Mobility
│   ├── search.py           # Negamax, Alpha-Beta, Quiescence, Iterative Deepening
│   ├── tt.py               # Transposition table, Zobrist hashing, replacement schemes
│   └── uci.py              # Universal Chess Interface protocol driver (stdin/stdout)
│
├── tests/
│   ├── test_bitboard.py    # Unit tests for bitwise operations and lookup tables
│   ├── test_fen.py         # FEN string serialization and deserialization tests
│   ├── test_perft.py       # Standard Perft test suites (Positions 1 through 6)
│   └── test_search.py      # Tactical puzzle validation (Mate-in-N, tactical gains)
│
├── benchmarks/
│   └── bench_perft.py      # Speed benchmarks (Nodes Per Second - NPS)
│
├── main.py                 # Engine entry point (CLI & UCI bridge)
└── README.md               # Project documentation and roadmap
```

---

## 3. Development Roadmap

```
Phase 1: Board Representation ──► Phase 2: Move Generation ──► Phase 3: Perft Validation
                                                                         │
Phase 5: UCI Protocol & GUI   ◄── Phase 4: Evaluation & Search ◄─────────┘
```

---

### Phase 1: Board Representation & State Management
- [x] **Square Mapping:** Little-Endian Rank-File (LERF) mapping where `A1 = 0` and `H8 = 63`.
- [x] **Bitboard Utilities:** Implementation of `set_bit`, `clear_bit`, `get_bit`, `count_bits` (POPCNT), `get_lsb`, and `pop_lsb`.
- [x] **Board State Model:**
  - 6 Piece bitboards: Pawns, Knights, Bishops, Rooks, Queens, Kings.
  - 2 Color bitboards: White, Black.
  - Game state attributes: Side to move, castling rights (4-bit mask), en passant target square, halfmove clock, fullmove counter.
- [x] **FEN Parser:** Standardized FEN string ingestion and state reproduction.
- [x] **State History & Unmake:** Efficient state pushing/popping using an undo stack to support `make_move()` and `unmake_move()` without cloning deep objects.

---

### Phase 2: Move Generation Pipeline
- [x] **Move Representation:** Compact 16-bit integer encoding with flags (Quiet, Double Push, Castles, Captures, EP, Promotions).
- [x] **Leaper Pieces (Precomputed Tables):**
  - **Knights:** 8-direction jump masks precomputed for all 64 squares.
  - **Kings:** 8 adjacent square masks precomputed for all 64 squares.
- [x] **Sliding Pieces:**
  - **Rooks / Bishops / Queens:** Directional ray-casting algorithms (North, South, East, West, Diagonals) masked with occupancy bitboards.
- [x] **Pawns:**
  - Single pushes (`sq + 8` for White, `sq - 8` for Black) masked with empty squares.
  - Double pushes from 2nd/7th rank passing through unoccupied squares.
  - Diagonal captures masked with opponent occupancy.
  - En Passant captures targeting active en passant square.
  - Pawn promotions (to Queen, Rook, Bishop, Knight).
- [x] **Castling:**
  - Kingside and Queenside castling conditioned on castling rights flags, intermediate squares empty, and transit/destination squares not attacked.
- [x] **Legality Filter & Board State Mutation:**
  - Generate pseudo-legal moves.
  - Execute moves via `make_move()` with incremental Zobrist and bitboard updates.
  - Discard moves leaving king in check (`is_in_check()`).
  - Revert moves via `unmake_move()`.

---

### Phase 3: Perft Testing & Movegen Verification
Perft recursively traverses the move tree up to depth $N$ and counts all leaf nodes. Any discrepancy indicates a bug in move generation or rules compliance.

- [x] **Recursive Perft Engine:** Traversal algorithm counting leaf nodes and verifying legal move trees.
- [x] **Perft Divide Tool:** Per-move branching breakdown for pinpointing move generation discrepancies.
- [x] **Detailed Leaf Categorization:** Granular counters for captures, en passant, castling, promotions, checks, and checkmates.
- [x] **Standard Benchmark Suite:** Benchmarks verifying 6 standard CPW positions and measuring engine Nodes Per Second (NPS).

#### Standard Test Positions:
1. **Initial Position:** `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1`
   - Depth 1: 20
   - Depth 2: 400
   - Depth 3: 8,902
   - Depth 4: 197,281
   - Depth 5: 4,865,609
2. **Kiwipete (Complex tactical edge-case test):** `r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1`
   - Depth 1: 48
   - Depth 2: 2,039
   - Depth 3: 97,862
   - Depth 4: 4,085,603
3. **Position 3 (Endgame & Promotions):** `8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1`
   - Depth 1: 14
   - Depth 2: 191
   - Depth 3: 2,812
   - Depth 4: 43,238
4. **Position 4 (Discovered checks & Castling):** `r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1`
   - Depth 1: 6
   - Depth 2: 264
   - Depth 3: 9,467
   - Depth 4: 422,333
5. **Position 5 (Talkchess / CPW):** `rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8`
   - Depth 1: 44
   - Depth 2: 1,486
   - Depth 3: 62,379
6. **Position 6:** `r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10`
   - Depth 1: 46
   - Depth 2: 2,079
   - Depth 3: 89,890

---

### Phase 4: Static Evaluation & Search Algorithm

#### 1. Static Evaluation Function
- [x] **Material & Piece-Square Tables (PSTs):** PeSTO / CPW classical PSTs for all piece types with rank-mirroring for black.
- [x] **Tapered Game Phase Evaluation:** Smooth interpolation between opening/middlegame and endgame values based on non-pawn material.
- [x] **Positional Heuristics:** Bishop pair bonus, doubled pawn penalties, isolated pawn penalties.

#### 2. Search Pipeline
- [x] **Negamax with Alpha-Beta Pruning:** Symmetric search evaluating positions with alpha-beta cutoffs.
- [x] **Quiescence Search:** Recursive capture sequence evaluation to eliminate the horizon effect.
- [x] **Move Ordering Heuristics:**
  - Hash move from Transposition Table.
  - MVV-LVA (Most Valuable Victim - Least Valuable Attacker) for captures.
  - Queen promotion prioritization.
  - Killer moves heuristic (2 slots per ply).
  - History heuristic table (`history[color][from][to]`).
- [x] **Transposition Table:** Zobrist hash table caching exact scores, bounds, and best moves with mate distance normalization.
- [x] **Iterative Deepening & Time Management:** Incremental depth searching (1, 2, 3...) with time limit checks and PV extraction.

---

### Phase 5: Protocol & GUI Integration (UCI)

The engine implements full Universal Chess Interface (UCI) protocol compliance:
- [x] **`uci`**: Handshake outputting engine identity (`id name`, `id author`), options (`Hash`), and concluding with `uciok`.
- [x] **`isready`**: Synchronization response `readyok`.
- [x] **`setoption name Hash value <N>`**: Dynamic Transposition Table memory resizing.
- [x] **`ucinewgame`**: Reset internal board state, transposition tables, and move ordering heuristics.
- [x] **`position [startpos | fen <FEN>] [moves <m1> ... <mn>]`**: Synchronizes board state with full move history playback.
- [x] **`go [wtime <ms>] [btime <ms>] [winc <ms>] [binc <ms>] [movestogo <N>] [depth <N>] [movetime <ms>] [infinite]`**: Dynamic time control budgeting and iterative deepening search streaming (`info depth ... score cp/mate ... nodes ... nps ... time ... pv ...`).
- [x] **`stop`**: Aborts active search immediately and returns `bestmove <move>`.
- [x] **`quit`**: Graceful termination.
- [x] **Developer CLI Utilities (`main.py`)**: Support for `--bench`, `--perft <depth>`, `--fen <fen>`, and `--eval`.

Compatible GUIs for testing and play: **Cutechess**, **Arena**, **BanksiaGUI**, **Lichess Bot API**.

---

## 4. Advanced Optimizations (Planned)

| Feature | Description | Impact |
| :--- | :--- | :--- |
| **Zobrist Hashing** | 64-bit pseudo-random keys representing unique board configurations | $O(1)$ state hashing and 3-fold repetition detection |
| **Transposition Table (TT)** | Hash table storing evaluation scores, search depth, and best move | Avoids redundant subtree searches (1.5x - 3x speedup) |
| **Iterative Deepening** | Searching depth 1, 2, 3... incrementally | Enables robust time management and improves move ordering |
| **Null Move Pruning (NMP)** | Passing a turn to establish high-confidence cutoffs | Drastic tree reduction in non-tactical positions |
| **Late Move Reductions (LMR)** | Searching moves with low heuristic scores at reduced depth | Increases search depth in tactical variations |

---

## 5. Development Workflow

```bash
# Clone and enter project directory
cd chess_engine

# Run the test suite
python -m unittest discover tests

# Run perft validation benchmark
python benchmarks/bench_perft.py

# Launch engine in UCI mode
python main.py
```