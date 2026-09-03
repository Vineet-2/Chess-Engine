# Python Bitboard Chess Engine

A high-performance, modular, and fully UCI-compliant chess engine implemented in Python. Built from first principles using 64-bit bitboard representations, precomputed attack tables, alpha-beta negamax search with quiescence and move-ordering heuristics, and the standard Universal Chess Interface (UCI) protocol.

---

## 🌟 Features

- **64-Bit Bitboard Representation:** Board state and piece placements are modeled with 64-bit unsigned integers. Bitwise operations enable $O(1)$ attack lookups, ray casting, and occupancy masking.
- **Strict Rule Compliance & Move Generation:**
  - Full support for standard chess rules: Castling (kingside & queenside), En Passant, Pawn promotions (to Q, R, B, N), 50-move rule, threefold repetition, and insufficient material draws.
  - Efficient pseudo-legal move generation filtered by incremental king safety verification.
- **Rigorous Perft Verification:** Validated against canonical Chess Programming Wiki (CPW) test positions (Initial, Kiwipete, Positions 3–6) totaling over 900,000 leaf node expansions with 100% accuracy.
- **Positional & Tapered Evaluation:**
  - PeSTO / CPW piece-square tables (PSTs) with rank-mirroring.
  - Game phase tapering ($0 \dots 24$) smoothly transitioning between MiddleGame and EndGame weights.
  - Positional terms for bishop pairs, doubled pawns, and isolated pawns.
- **Search Pipeline:**
  - **Negamax with Alpha-Beta Pruning:** High-depth pruning with check extensions.
  - **Quiescence Search:** Recursive evaluation of tactical captures and promotions to eliminate the horizon effect.
  - **Move Ordering Heuristics:** TT hash move, MVV-LVA (Most Valuable Victim – Least Valuable Attacker), Queen promotions, 2-slot Killer moves per ply, and History heuristic table.
  - **Transposition Table (TT):** 64-bit Zobrist hash table caching exact scores, upper/lower bounds, and best moves with ply-relative mate score normalization.
  - **Iterative Deepening & Time Management:** Dynamic search allocation based on remaining clock time, increments, and moves to go.
- **Universal Chess Interface (UCI):** Seamlessly integrates with tournament GUIs (Cutechess, Arena, BanksiaGUI, Nibbler) and online bots (Lichess Bot API).
- **Comprehensive Test Suite:** 70 unit and tactical tests covering bitboards, FEN parsing, move generation, Perft benchmarks, evaluation symmetry, and Mate-in-1 / Mate-in-2 puzzles.

---

## 📁 Project Structure

```text
chess_engine/
│
├── engine/
│   ├── __init__.py         # Package exports
│   ├── types.py            # Squares, pieces, colors, and castling bitmasks
│   ├── bitboard.py         # Bitboard intrinsics (set, clear, popcnt, LSB/MSB)
│   ├── board.py            # Bitboard board representation, FEN parser, undo stack
│   ├── move.py             # 16-bit packed move encoding, flags, and UCI strings
│   ├── movegen.py          # Precomputed attack tables, ray casting, and move generators
│   ├── perft.py            # Perft traversal, perft divide, and statistical breakdown
│   ├── evaluate.py         # Material, PSTs, phase tapering, and pawn structure
│   ├── tt.py               # Transposition Table, Zobrist hashing, replacement policy
│   ├── search.py           # Negamax, Alpha-Beta, Quiescence, Move Ordering, Iterative Deepening
│   ├── zobrist.py          # Zobrist hash constants and computation
│   └── uci.py              # Universal Chess Interface (UCI) protocol driver
│
├── tests/
│   ├── test_bitboard.py    # Unit tests for bitwise operations and utilities
│   ├── test_board.py       # Board state mutation, make/unmake, and draw detection
│   ├── test_fen.py         # FEN serialization and deserialization tests
│   ├── test_move.py        # Move bit-packing, flags, and UCI conversion tests
│   ├── test_movegen.py     # Move generation rules and check detection tests
│   ├── test_perft.py       # Perft test suites for standard test positions
│   ├── test_search.py      # Tactical puzzle validation (Mate-in-1, Mate-in-2, forks)
│   └── test_uci.py         # UCI protocol and command parsing tests
│
├── benchmarks/
│   └── bench_perft.py      # Performance benchmark measuring Nodes Per Second (NPS)
│
├── main.py                 # Engine entry point (UCI mode, benchmarks, CLI tools)
└── README.md               # Project documentation
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+ (Standard library only; no external dependencies required).

### 1. Launching UCI Mode (Default)
Run `main.py` directly to start the engine in UCI mode:
```bash
python main.py
```
Type UCI commands directly in the terminal:
```text
uci
isready
position startpos moves e2e4 e7e5 g1f3 b8c6
go depth 5
quit
```

### 2. Running Move Generation Benchmark
Measure execution speed and verify move generator correctness:
```bash
python benchmarks/bench_perft.py
# or via main.py:
python main.py --bench
```

### 3. Inspecting Positions & Running Perft
```bash
# Static evaluation of the starting position
python main.py --eval

# Static evaluation of a custom FEN
python main.py --eval --fen "r1bqkb1r/pppp1ppp/2n5/4p3/2B1n3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4"

# Run perft divide at depth 3
python main.py --perft 3
```

### 4. Running the Complete Test Suite
```bash
python -m unittest discover tests
```

---

## 🖥️ Connecting to Chess GUIs

The engine is fully compatible with popular chess GUIs:

| GUI | Setup Instructions |
| :--- | :--- |
| **Cutechess** | `Engines` $\to$ `Add...` $\to$ Set Command to `python <path>/main.py` $\to$ Protocol: `UCI` |
| **Arena Chess** | `Engines` $\to$ `Manage` $\to$ `New` $\to$ Select `python.exe` and arguments `<path>/main.py` |
| **BanksiaGUI** | `Engines` $\to$ `Add Engine` $\to$ Select `main.py` $\to$ UCI protocol |
| **Lichess Bot** | Compatible with `lichess-bot` bridge using UCI protocol |

---

## ⚡ Performance & Verification

### Perft Benchmark Results (Pure Python)

```text
================================================================================
CHESS ENGINE MOVE GENERATION PERFT BENCHMARK
================================================================================
Position Name                | Depth | Nodes      | Time (s)  | NPS        | Status
--------------------------------------------------------------------------------
Position 1 (Startpos)        | 4     | 197,281    | 1.4047    | 140,441    | PASS  
Position 2 (Kiwipete)        | 3     | 97,862     | 0.7200    | 135,928    | PASS  
Position 3 (Endgame)         | 4     | 43,238     | 0.3608    | 119,837    | PASS  
Position 4 (Discovered Checks) | 4     | 422,333    | 3.7448    | 112,777    | PASS  
Position 5 (Talkchess)       | 3     | 62,379     | 0.5259    | 118,611    | PASS  
Position 6 (Quiet Middlegame) | 3     | 89,890     | 0.6760    | 132,970    | PASS  
================================================================================
TOTAL / OVERALL              | -     | 912,983    | 7.4322    | 122,840    | PASS  
================================================================================
```

---

## 🔬 Further Optimizations Roadmap

To push the engine's search depth, speed, and playing strength (Elo) even higher, the following optimization paths can be pursued:

### 1. Search Pruning & Reductions (Highest Elo Impact)
- **Null Move Pruning (NMP):** If the side to move can afford to skip their turn and still generate a beta cutoff at reduced depth ($R = 2$ or $3$), prune the branch. *Provides +50–100 Elo.*
- **Late Move Reductions (LMR):** For quiet moves late in the move-ordering list, search them at a reduced depth ($depth - 1$ or $depth - 2$). If they beat alpha, re-search at full depth. *Provides +80–120 Elo.*
- **Principal Variation Search (PVS / NegaScout):** Search the first move with a full window $(\alpha, \beta)$ and all subsequent moves with a zero-window $(\alpha, \alpha + 1)$.
- **Futility Pruning & Reverse Futility Pruning:** Prune quiet moves near leaf nodes when static evaluation plus a margin cannot raise alpha.
- **Aspiration Windows:** Narrow the root search window around the previous iteration's score $(\alpha - \delta, \beta + \delta)$ to increase cutoffs.

### 2. Move Generation & Bitboard Speed
- **Magic Bitboards:** Replace ray-casting loops with precomputed Magic Bitboard hash lookups for sliding pieces (Rooks, Bishops, Queens) for $O(1)$ attack bitboard generation.
- **Staged Move Generation:** Generate TT move and captures first; only generate quiet moves if captures fail to cause a cutoff.

### 3. Evaluation Enhancements
- **Passed Pawn & King Safety Tables:** Evaluation of pawn storms, open files around king, and passed pawn bonuses based on rank advancement.
- **NNUE (Efficiently Updatable Neural Network):** Replace classical hand-crafted evaluation with a lightweight neural network evaluated incrementally on bitboards.

### 4. Runtime & JIT Compilation
- **PyPy JIT:** Running under PyPy achieves an immediate **5x–10x speedup** in NPS without code modifications.
- **Cython / C-Extensions:** Compiling core bitboard routines (`bitboard.py`, `movegen.py`) to C for near-native C/C++ execution speeds.

---

## 📜 License

MIT License. Open source and free to use, modify, and distribute.