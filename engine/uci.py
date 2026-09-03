"""
Universal Chess Interface (UCI) protocol implementation and engine driver.
Handles GUI communication, time control budgeting, board state synchronization,
and asynchronous search streaming.
"""

import sys
import threading
from typing import Callable, Final, Optional

from engine.board import Board, STARTING_FEN
from engine.evaluate import evaluate
from engine.move import move_from_uci, move_to_uci
from engine.perft import print_perft_divide
from engine.search import SearchResult, Searcher
from engine.tt import TranspositionTable
from engine.types import WHITE

ENGINE_NAME: Final[str] = "Chess Engine"
ENGINE_AUTHOR: Final[str] = "DeepMind Pair"
ENGINE_VERSION: Final[str] = "1.0.0"


class UCIEngine:
    """
    UCI Protocol Engine manager.
    Parses and responds to standard UCI commands from GUIs or interactive CLI.
    """

    def __init__(
        self,
        output_fn: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.output_fn: Callable[[str], None] = output_fn if output_fn is not None else print
        self.board: Board = Board()
        self.tt: TranspositionTable = TranspositionTable(max_entries=1_000_000)
        self.searcher: Searcher = Searcher(tt=self.tt)
        self.search_thread: Optional[threading.Thread] = None
        self.is_running: bool = True

    def send(self, message: str) -> None:
        """Send a line of output to GUI/stdout."""
        self.output_fn(message)

    def handle_info_callback(self, result: SearchResult) -> None:
        """Format and stream UCI search progress updates."""
        if result.is_mate:
            score_str = f"mate {result.mate_in_moves}"
        else:
            score_str = f"cp {result.score}"

        pv_str = " ".join(move_to_uci(m) for m in result.pv)
        time_ms_int = int(result.time_ms)

        info_line = (
            f"info depth {result.depth} "
            f"score {score_str} "
            f"nodes {result.nodes} "
            f"nps {result.nps} "
            f"time {time_ms_int} "
            f"pv {pv_str}"
        )
        self.send(info_line)

    def _execute_search(
        self,
        max_depth: int,
        time_limit_ms: Optional[float],
    ) -> None:
        """Worker thread function executing iterative deepening search."""
        result = self.searcher.search(
            board=self.board,
            max_depth=max_depth,
            time_limit_ms=time_limit_ms,
            info_callback=self.handle_info_callback,
        )

        if result.best_move is not None:
            best_uci = move_to_uci(result.best_move)
            if len(result.pv) >= 2:
                ponder_uci = move_to_uci(result.pv[1])
                self.send(f"bestmove {best_uci} ponder {ponder_uci}")
            else:
                self.send(f"bestmove {best_uci}")
        else:
            self.send("bestmove (none)")

    def handle_command(self, raw_line: str) -> None:
        """Parse and execute a single UCI command string."""
        line = raw_line.strip()
        if not line:
            return

        tokens = line.split()
        cmd = tokens[0].lower()

        # 1. UCI Handshake
        if cmd == "uci":
            self.send(f"id name {ENGINE_NAME} v{ENGINE_VERSION}")
            self.send(f"id author {ENGINE_AUTHOR}")
            self.send("option name Hash type spin default 64 min 1 max 1024")
            self.send("uciok")

        # 2. Is Ready Ping
        elif cmd == "isready":
            if self.search_thread and self.search_thread.is_alive():
                self.search_thread.join(timeout=0.1)
            self.send("readyok")

        # 3. Set Option
        elif cmd == "setoption":
            # setoption name Hash value 128
            try:
                name_idx = tokens.index("name") + 1
                val_idx = tokens.index("value") + 1 if "value" in tokens else None
                opt_name = tokens[name_idx].lower()
                if opt_name == "hash" and val_idx is not None:
                    mb = int(tokens[val_idx])
                    # Approx 32 bytes per entry
                    max_entries = max(10_000, (mb * 1024 * 1024) // 32)
                    self.tt = TranspositionTable(max_entries=max_entries)
                    self.searcher.tt = self.tt
            except (ValueError, IndexError):
                pass

        # 4. UCI New Game
        elif cmd == "ucinewgame":
            if self.search_thread and self.search_thread.is_alive():
                self.searcher.stopped = True
                self.search_thread.join()
            self.board.load_fen(STARTING_FEN)
            self.tt.clear()
            self.searcher.reset_heuristics()

        # 5. Position Setup
        elif cmd == "position":
            # position [startpos | fen <fen>] [moves <m1> ... <mn>]
            if len(tokens) < 2:
                return

            moves_idx = tokens.index("moves") if "moves" in tokens else -1

            if tokens[1].lower() == "startpos":
                self.board.load_fen(STARTING_FEN)
            elif tokens[1].lower() == "fen":
                fen_end = moves_idx if moves_idx != -1 else len(tokens)
                fen_str = " ".join(tokens[2:fen_end])
                try:
                    self.board.load_fen(fen_str)
                except ValueError as e:
                    self.send(f"info string Error parsing FEN: {e}")
                    return

            # Apply moves sequence
            if moves_idx != -1:
                for move_str in tokens[moves_idx + 1 :]:
                    move = move_from_uci(self.board, move_str)
                    if move is not None:
                        self.board.make_move(move)
                    else:
                        self.send(f"info string Invalid move: {move_str}")
                        break

        # 6. Go (Search Trigger)
        elif cmd == "go":
            if self.search_thread and self.search_thread.is_alive():
                self.searcher.stopped = True
                self.search_thread.join()

            max_depth = 64
            time_limit_ms: Optional[float] = None
            movetime: Optional[float] = None
            wtime: Optional[float] = None
            btime: Optional[float] = None
            winc: float = 0.0
            binc: float = 0.0
            movestogo: Optional[int] = None
            infinite = False

            idx = 1
            while idx < len(tokens):
                t = tokens[idx].lower()
                if t == "depth" and idx + 1 < len(tokens):
                    max_depth = int(tokens[idx + 1])
                    idx += 2
                elif t == "movetime" and idx + 1 < len(tokens):
                    movetime = float(tokens[idx + 1])
                    idx += 2
                elif t == "wtime" and idx + 1 < len(tokens):
                    wtime = float(tokens[idx + 1])
                    idx += 2
                elif t == "btime" and idx + 1 < len(tokens):
                    btime = float(tokens[idx + 1])
                    idx += 2
                elif t == "winc" and idx + 1 < len(tokens):
                    winc = float(tokens[idx + 1])
                    idx += 2
                elif t == "binc" and idx + 1 < len(tokens):
                    binc = float(tokens[idx + 1])
                    idx += 2
                elif t == "movestogo" and idx + 1 < len(tokens):
                    movestogo = int(tokens[idx + 1])
                    idx += 2
                elif t == "infinite":
                    infinite = True
                    idx += 1
                else:
                    idx += 1

            # Time Budget Management
            if infinite:
                time_limit_ms = None
                max_depth = 64
            elif movetime is not None:
                time_limit_ms = movetime
            elif (self.board.side_to_move == WHITE and wtime is not None) or (
                self.board.side_to_move != WHITE and btime is not None
            ):
                active_time = wtime if self.board.side_to_move == WHITE else btime
                active_inc = winc if self.board.side_to_move == WHITE else binc
                moves_left = movestogo if (movestogo is not None and movestogo > 0) else 30

                assert active_time is not None
                time_limit_ms = (active_time / moves_left) + (active_inc * 0.75)
                # Cap allocation to prevent flagging
                max_allowed = active_time * 0.85
                time_limit_ms = min(time_limit_ms, max_allowed)
                time_limit_ms = max(time_limit_ms, 10.0)

            # Launch asynchronous search thread
            self.search_thread = threading.Thread(
                target=self._execute_search,
                args=(max_depth, time_limit_ms),
                daemon=True,
            )
            self.search_thread.start()

        # 7. Stop Search
        elif cmd == "stop":
            self.searcher.stopped = True
            if self.search_thread and self.search_thread.is_alive():
                self.search_thread.join()

        # 8. Quit Engine
        elif cmd == "quit":
            self.searcher.stopped = True
            if self.search_thread and self.search_thread.is_alive():
                self.search_thread.join()
            self.is_running = False

        # Developer Debug Extensions
        elif cmd in ("d", "display"):
            self.send(str(self.board))
            self.send(f"FEN: {self.board.to_fen()}")

        elif cmd == "eval":
            score = evaluate(self.board)
            self.send(f"Static evaluation: {score} cp ({'White' if self.board.side_to_move == WHITE else 'Black'} to move)")

        elif cmd == "perft" and len(tokens) > 1:
            try:
                depth = int(tokens[1])
                print_perft_divide(self.board, depth)
            except ValueError:
                self.send("Usage: perft <depth>")


def uci_loop() -> None:
    """Main standard I/O driver loop for UCI engine."""
    engine = UCIEngine(output_fn=print)
    while engine.is_running:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            engine.handle_command(line)
        except (KeyboardInterrupt, EOFError):
            break
