"""All-thread stack capture while the serving event loop is stalled.

The web server's 2 s loop heartbeat (``hermes_cli.web_server``) logs ``event loop stalled X.Xs
(GIL pressure suspected)`` when its ``call_later`` tick drifts, which gives the length of a stall
but not who held the loop: either the loop thread itself blocked in a synchronous call, or
another thread holding the GIL. Neither leaves a trace in the log, so the warning cannot be
attributed after the fact.

:class:`LoopStallStackMonitor` watches that same heartbeat from a daemon thread. When the loop has
not ticked for ``threshold_s``, it writes every thread's stack -- the event loop thread's first --
to a log file, once per stall episode and capped per process. A stall this short (5-30 s) never
reaches the gateway's loop-liveness watchdog, which only dumps stacks at its final kill.

Frame lines are ``File "<path>", line N, in <function>`` only: no source text and no locals, so a
dump never reads disk through ``linecache`` or prints a value a frame happens to hold.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger(__name__)

# Bounds on one dump: a process that runs many threads and deep async stacks must not write
# megabytes from a watcher thread while the loop it reports on is stalled.
_MAX_THREADS = 60
_MAX_FRAMES = 24


def _format_frames(frame) -> str:
    """One thread's stack, innermost frame last, bounded to ``_MAX_FRAMES``."""
    lines: list[str] = []
    while frame is not None and len(lines) < _MAX_FRAMES:
        code = frame.f_code
        lines.append(f'  File "{code.co_filename}", line {frame.f_lineno}, in {code.co_name}\n')
        frame = frame.f_back
    if frame is not None:
        lines.append("  ... (older frames omitted)\n")
    return "".join(reversed(lines)) or "  (no frame)\n"


class LoopStallStackMonitor:
    """Write a thread-stack dump whenever a heartbeat stops ticking for ``threshold_s``.

    ``beat()`` is called by the loop's heartbeat (loop thread). ``poll()`` is called by the
    watcher thread every ``poll_interval_s``; it is public so tests can drive it with a fake
    ``clock``. One dump per stall episode: a dump re-arms on the next ``beat()``. After
    ``max_dumps`` dumps the monitor stops writing and logs that once.
    """

    def __init__(
        self,
        dump_path: Path | str,
        *,
        threshold_s: float = 5.0,
        poll_interval_s: float = 1.0,
        max_dumps: int = 25,
        loop_thread_id: Optional[int] = None,
        clock: Callable[[], float] = time.monotonic,
        log: Optional[logging.Logger] = None,
    ) -> None:
        self._dump_path = Path(dump_path)
        self._threshold_s = float(threshold_s)
        self._poll_interval_s = float(poll_interval_s)
        self._max_dumps = int(max_dumps)
        self._loop_thread_id = loop_thread_id
        self._clock = clock
        self._log = log or logger
        self._lock = threading.Lock()
        self._last_beat = clock()
        self._episode_dumped = False
        self._dump_count = 0
        self._warned_cap = False
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # -- loop side ---------------------------------------------------------------------------
    def beat(self) -> None:
        """Record a heartbeat tick: the loop is alive and a new stall episode may be dumped."""
        now = self._clock()
        with self._lock:
            self._last_beat = now
            self._episode_dumped = False

    # -- watcher side ------------------------------------------------------------------------
    def poll(self) -> bool:
        """Dump once when the loop has been silent past the threshold. True when a dump was written."""
        now = self._clock()
        with self._lock:
            stalled_s = now - self._last_beat
            if stalled_s < self._threshold_s or self._episode_dumped:
                return False
            self._episode_dumped = True
            if self._dump_count >= self._max_dumps:
                if not self._warned_cap:
                    self._warned_cap = True
                    self._log.warning(
                        "loop stall %.1fs: stack dump cap reached (%d), no further dumps this process",
                        stalled_s, self._max_dumps)
                return False
            self._dump_count += 1
            dump_no = self._dump_count
        if not self._write_dump(stalled_s, dump_no):
            return False
        self._log.warning(
            "loop stall %.1fs: thread stacks written to %s (dump #%d)",
            stalled_s, self._dump_path, dump_no)
        return True

    def _write_dump(self, stalled_s: float, dump_no: int) -> bool:
        """Append one all-thread dump to ``dump_path``. Never raises; False when nothing was written."""
        try:
            frames = sys._current_frames()
            names = {t.ident: t.name for t in threading.enumerate()}
            parts = [
                f"=== loop stall stack dump #{dump_no} at {datetime.now(UTC).isoformat()} "
                f"(pid={os.getpid()}, stalled {stalled_s:.1f}s > {self._threshold_s:g}s) ===\n"
            ]
            loop_tid = self._loop_thread_id
            if loop_tid is not None and loop_tid in frames:
                parts.append(f"--- event loop thread {loop_tid:#x} ({names.get(loop_tid, '?')}) ---\n")
                parts.append(_format_frames(frames[loop_tid]))
            parts.append(f"--- all threads ({len(frames)}) ---\n")
            for ident, frame in list(frames.items())[:_MAX_THREADS]:
                parts.append(f"Thread {ident:#x} ({names.get(ident, '?')}):\n" + _format_frames(frame))
            if len(frames) > _MAX_THREADS:
                parts.append(f"({len(frames) - _MAX_THREADS} more threads not shown)\n")
            parts.append("--- end dump ---\n")
            self._dump_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._dump_path, "a", encoding="utf-8") as fh:
                fh.write("".join(parts))
        except Exception:  # health: allow BLE001 -- a diagnostic watcher thread must never raise
            self._log.debug("loop stall stack dump failed", exc_info=True)
            return False
        return True

    def _run(self) -> None:
        while not self._stop.wait(self._poll_interval_s):
            try:
                self.poll()
            except Exception:  # health: allow BLE001 -- a diagnostic watcher thread must never die
                self._log.debug("loop stall monitor poll failed", exc_info=True)

    def start(self, loop_thread_id: Optional[int] = None) -> None:
        """Start the watcher thread (idempotent). ``loop_thread_id`` defaults to the constructing thread."""
        if loop_thread_id is not None:
            self._loop_thread_id = loop_thread_id
        elif self._loop_thread_id is None:
            self._loop_thread_id = threading.get_ident()
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="loop-stall-stacks", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the watcher thread (it exits within one poll interval)."""
        self._stop.set()


def arm_loop_heartbeat(
    loop,
    *,
    interval_s: float = 2.0,
    stall_threshold_s: float = 5.0,
    monitor: Optional[LoopStallStackMonitor] = None,
    log: Optional[logging.Logger] = None,
) -> None:
    """Arm the serving loop's heartbeat: a ``call_later`` tick from which stalls are read.

    Each tick (on the loop thread) feeds ``monitor.beat()`` and logs the drift when the loop was gone
    past ``stall_threshold_s``; the next tick is scheduled from the tick's actual time, so a stall
    surfaces as one warning whose drift equals the stall length. ``call_later`` (not a task) dies with
    the loop, so there is nothing to cancel.
    """
    _log = log or logger

    def _tick(expected: float) -> None:
        now = loop.time()
        drift = now - expected
        if monitor is not None:
            monitor.beat()
        if drift > stall_threshold_s:
            _log.warning("event loop stalled %.1fs (GIL pressure suspected)", drift)
        loop.call_later(interval_s, _tick, now + interval_s)

    loop.call_later(interval_s, _tick, loop.time() + interval_s)

