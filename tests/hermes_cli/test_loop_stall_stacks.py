"""Loop-stall stack monitor: one all-thread dump per stall past the threshold, bounded, never raising."""

from __future__ import annotations

import logging
import threading
import time
import types

from hermes_cli.loop_stall_stacks import LoopStallStackMonitor, arm_loop_heartbeat


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_no_dump_while_the_loop_keeps_beating(tmp_path):
    clock = _Clock()
    monitor = LoopStallStackMonitor(tmp_path / "dumped.log", threshold_s=5.0, clock=clock)
    clock.now = 1.0
    monitor.beat()
    clock.now = 4.0
    assert monitor.poll() is False
    monitor.beat()
    clock.now = 8.9
    assert monitor.poll() is False
    assert not (tmp_path / "dumped.log").exists()


def test_stall_dump_names_the_loop_thread_and_every_thread(tmp_path):
    secret_token = "DO-NOT-PRINT-THIS-LOCAL-VALUE"
    clock = _Clock()
    log_path = tmp_path / "stacks.log"
    monitor = LoopStallStackMonitor(log_path, threshold_s=5.0, clock=clock,
                                    loop_thread_id=threading.get_ident())
    clock.now = 8.5
    assert monitor.poll() is True
    text = log_path.read_text(encoding="utf-8")
    assert "=== loop stall stack dump #1" in text
    assert "stalled 8.5s > 5s" in text
    assert "--- event loop thread " in text
    assert "test_stall_dump_names_the_loop_thread_and_every_thread" in text
    assert "--- all threads (" in text
    assert 'File "' in text
    assert "--- end dump ---" in text
    assert secret_token not in text  # frames, not locals or source text


def test_one_dump_per_stall_episode_and_a_new_dump_after_the_loop_resumes(tmp_path):
    clock = _Clock()
    log_path = tmp_path / "stacks.log"
    monitor = LoopStallStackMonitor(log_path, threshold_s=5.0, clock=clock)
    clock.now = 9.0
    assert monitor.poll() is True
    clock.now = 20.0
    assert monitor.poll() is False  # same episode: the loop never came back
    monitor.beat()
    clock.now = 27.0
    assert monitor.poll() is True
    text = log_path.read_text(encoding="utf-8")
    assert "dump #1" in text and "dump #2" in text


def test_dump_cap_stops_writing_and_warns_once(tmp_path, caplog):
    clock = _Clock()
    log_path = tmp_path / "stacks.log"
    monitor = LoopStallStackMonitor(log_path, threshold_s=5.0, max_dumps=1, clock=clock)
    clock.now = 9.0
    assert monitor.poll() is True
    monitor.beat()
    clock.now = 20.0
    with caplog.at_level(logging.WARNING, logger="hermes_cli.loop_stall_stacks"):
        assert monitor.poll() is False
        monitor.beat()
        clock.now = 31.0
        assert monitor.poll() is False
    text = log_path.read_text(encoding="utf-8")
    assert text.count("loop stall stack dump #") == 1
    assert caplog.text.count("stack dump cap reached") == 1


def test_unwritable_dump_path_never_raises(tmp_path, caplog):
    clock = _Clock()
    blocker = tmp_path / "a-directory"
    blocker.mkdir()
    monitor = LoopStallStackMonitor(blocker, threshold_s=5.0, clock=clock)
    clock.now = 9.0
    with caplog.at_level(logging.DEBUG, logger="hermes_cli.loop_stall_stacks"):
        assert monitor.poll() is False  # a directory is not a file: open fails, nothing raises
    assert "loop stall stack dump failed" in caplog.text
    clock.now = 20.0
    assert monitor.poll() is False  # one attempt per episode: a failing dump is not retried every poll
    assert caplog.text.count("loop stall stack dump failed") == 1


def test_watcher_thread_dumps_a_real_stall(tmp_path):
    log_path = tmp_path / "stacks.log"
    monitor = LoopStallStackMonitor(log_path, threshold_s=0.05, poll_interval_s=0.01)
    monitor.start()
    try:
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and not log_path.exists():
            time.sleep(0.02)
    finally:
        monitor.stop()
    assert log_path.exists()
    text = log_path.read_text(encoding="utf-8")
    assert "loop stall stack dump #1" in text
    assert "loop-stall-stacks" in text or "Thread " in text


class _FakeLoop:
    def __init__(self) -> None:
        self.now = 0.0
        self.calls: list[tuple[float, object, float]] = []

    def time(self) -> float:
        return self.now

    def call_later(self, delay: float, callback, when: float):
        self.calls.append((delay, callback, when))
        return len(self.calls)


def test_heartbeat_feeds_the_monitor_and_warns_once_per_stall(caplog):
    loop = _FakeLoop()
    beats: list[float] = []
    monitor = types.SimpleNamespace(beat=lambda: beats.append(loop.now))
    arm_loop_heartbeat(loop, interval_s=2.0, stall_threshold_s=5.0, monitor=monitor)
    assert len(loop.calls) == 1
    _, tick, due = loop.calls.pop()
    assert due == 2.0

    loop.now = 2.0
    tick(due)  # on time: beats, no warning
    assert beats == [2.0]
    assert not caplog.text
    _, tick, due = loop.calls.pop()
    assert due == 4.0

    loop.now = 12.0  # loop came back 8s after the 4s tick was due
    with caplog.at_level(logging.WARNING, logger="hermes_cli.loop_stall_stacks"):
        tick(due)
    assert "event loop stalled 8.0s (GIL pressure suspected)" in caplog.text
    assert beats == [2.0, 12.0]
    # The next tick is scheduled from when this one actually ran, so the stall is not counted twice.
    assert loop.calls[-1][2] == 14.0


def test_heartbeat_without_a_monitor_still_warns(caplog):
    loop = _FakeLoop()
    arm_loop_heartbeat(loop, interval_s=2.0, stall_threshold_s=5.0, monitor=None)
    _, tick, due = loop.calls.pop()
    loop.now = due + 6.0
    with caplog.at_level(logging.WARNING, logger="hermes_cli.loop_stall_stacks"):
        tick(due)
    assert "event loop stalled 6.0s (GIL pressure suspected)" in caplog.text

