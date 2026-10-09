"""Synchronize synthetic producers with actual Linux receive-only TTY setup."""
from contextlib import contextmanager
import os
import threading
import time


@contextmanager
def receive_only_producer(master, slave, produce, *, timeout=8.0):
    """Own both PTY descriptors; wait for native settings and propagate failures.

    Actual termios readiness prevents early CR bytes being translated by the
    default line discipline. Keep the master open until capture ends so pending
    input cannot be discarded by an early close. No OS or provider is replaced.
    """
    import termios

    stop, completed = threading.Event(), threading.Event()
    errors = []

    def worker():
        try:
            deadline = time.monotonic() + timeout
            while not stop.is_set():
                attrs = termios.tcgetattr(slave)
                ready = (attrs[0] == attrs[1] == attrs[3] == 0
                         and attrs[2] & termios.CSIZE == termios.CS8
                         and not attrs[2] & (termios.PARENB | termios.CSTOPB)
                         and attrs[4] == attrs[5] == termios.B9600
                         and attrs[6][termios.VMIN] == attrs[6][termios.VTIME] == 0)
                if ready:
                    produce()
                    completed.set()
                    return
                if time.monotonic() >= deadline:
                    raise TimeoutError("native receive-only TTY did not become ready")
                stop.wait(.002)
        except BaseException as exc:
            errors.append(exc)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    active_error = False
    try:
        yield
    except BaseException:
        active_error = True
        raise
    finally:
        stop.set()
        thread.join(timeout)
        try:
            if thread.is_alive():
                raise AssertionError("native PTY producer did not stop within its bound")
            if not active_error:
                if errors:
                    raise AssertionError("native PTY producer failed") from errors[0]
                assert completed.is_set(), "capture ended before the PTY producer completed"
        finally:
            try:
                os.close(master)
            finally:
                os.close(slave)
