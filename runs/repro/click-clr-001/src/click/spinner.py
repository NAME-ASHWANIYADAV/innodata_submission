import sys
import threading
import time
import types
import typing as t
from contextlib import contextmanager


class Spinner:
    """A context manager for displaying an animated spinner in the terminal."""

    DEFAULT_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(
        self,
        message: str = "",
        frames: list[str] | None = None,
        interval: float = 0.1,
        stream: t.TextIO | None = None,
    ) -> None:
        self.message = message
        self.frames = frames or self.DEFAULT_FRAMES
        self.interval = interval
        self.stream = stream or sys.stderr
        self._running = False
        self._thread: threading.Thread | None = None
        self._current_frame = 0
        self._lock = threading.Lock()
        self._cursor_hidden = False

    def _hide_cursor(self) -> None:
        """Hide the terminal cursor."""
        if not self._cursor_hidden:
            self.stream.write("\x1b[?25l")
            self.stream.flush()
            self._cursor_hidden = True

    def _show_cursor(self) -> None:
        """Show the terminal cursor."""
        if self._cursor_hidden:
            self.stream.write("\x1b[?25h")
            self.stream.flush()
            self._cursor_hidden = False

    def _clear_line(self) -> None:
        """Clear the current line."""
        self.stream.write("\r\x1b[2K")
        self.stream.flush()

    def _write_frame(self, frame: str, message: str) -> None:
        """Write a spinner frame with message."""
        self._clear_line()
        self.stream.write(f"\r{frame} {message}")
        self.stream.flush()

    def _animation_loop(self) -> None:
        """Background thread loop for animation."""
        while self._running:
            with self._lock:
                if not self._running:
                    break
                frame = self.frames[self._current_frame]
                self._current_frame = (self._current_frame + 1) % len(self.frames)
                current_message = self.message
            self._write_frame(frame, current_message)
            time.sleep(self.interval)

    def start(self) -> None:
        """Start the spinner animation."""
        if self._running:
            return
        self._running = True
        self._hide_cursor()
        self._thread = threading.Thread(target=self._animation_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the spinner animation and clean up."""
        if not self._running:
            return
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None
        self._clear_line()
        self._show_cursor()

    def update(self, message: str | None = None) -> None:
        """Update the spinner message."""
        with self._lock:
            if message is not None:
                self.message = message

    def __enter__(self) -> Spinner:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: types.TracebackType | None,
    ) -> None:
        self.stop()


def spinner(
    message: str = "",
    frames: list[str] | None = None,
    interval: float = 0.1,
    stream: t.TextIO | None = None,
) -> Spinner:
    """Create a spinner context manager.

    Args:
        message: Initial message to display alongside the spinner.
        frames: Custom animation frames. Defaults to a braille spinner.
        interval: Time between frames in seconds.
        stream: Output stream. Defaults to stderr.

    Returns:
        A Spinner instance that can be used as a context manager.
    """
    return Spinner(message=message, frames=frames, interval=interval, stream=stream)
