import contextlib
import sys
import threading
import time
from collections.abc import Sequence
from typing import TextIO

import typing as t

if t.TYPE_CHECKING:
    from collections.abc import Callable

_DEFAULT_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
_CURSOR_HIDE = "\x1b[?25l"
_CURSOR_SHOW = "\x1b[?25h"


@contextlib.contextmanager
def spinner(
    message: str = "",
    frames: Sequence[str] | None = None,
    interval: float = 0.1,
    stream: TextIO | None = None,
) -> t.Iterator[None]:
    """Display an animated spinner while the context block executes.

    Args:
        message: Text to display alongside the spinner.
        frames: Sequence of frame strings. Defaults to a Braille spinner.
        interval: Time in seconds between frames.
        stream: Output stream. Defaults to sys.stderr.
    """
    if frames is None:
        frames = _DEFAULT_FRAMES
    if stream is None:
        stream = sys.stderr

    frames = tuple(frames)
    if not frames:
        raise ValueError("frames must not be empty")

    stop_event = threading.Event()
    output_lock = threading.Lock()

    def _spin() -> None:
        idx = 0
        prefix = f"{message} " if message else ""
        while not stop_event.is_set():
            frame = frames[idx % len(frames)]
            with output_lock:
                stream.write(f"\r{prefix}{frame}")
                stream.flush()
            idx += 1
            time.sleep(interval)

    stream.write(_CURSOR_HIDE)
    stream.flush()

    spin_thread = threading.Thread(target=_spin, daemon=True)
    spin_thread.start()

    try:
        yield
    finally:
        stop_event.set()
        spin_thread.join(timeout=interval * 2)

        with output_lock:
            stream.write(_CURSOR_SHOW)
            stream.flush()
