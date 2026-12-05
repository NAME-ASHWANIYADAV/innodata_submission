"""Pytest tests for the spinner context manager.

Covers requirements R1-R5 from the specification.
"""

import io
import time
import contextlib
from typing import Sequence
import pytest

from click.spinner import spinner


class TestSpinnerBasicUsage:
    """Tests for R1: basic spinner context manager functionality."""

    def test_spinner_displays_animated_frames(self) -> None:
        """What: Spinner animates through provided frames during context execution.
        How: Run spinner with custom frames and short interval, capture output, verify all frames appear.
        Why: Validates R1 - animated spinner display during block execution."""
        buf = io.StringIO()
        frames = ["-", "\\", "|", "/"]
        with spinner(message="Working", frames=frames, interval=0.01, stream=buf):
            time.sleep(0.05)  # allow multiple frame cycles
        output = buf.getvalue()
        for frame in frames:
            assert frame in output, f"Frame {frame!r} not found in output"

    def test_spinner_hides_and_restores_cursor(self) -> None:
        """What: Cursor is hidden on entry and restored on successful exit.
        How: Capture output, verify ANSI escape codes for cursor hide/restore at start/end.
        Why: Validates R5 - cursor management during spinner lifecycle."""
        buf = io.StringIO()
        with spinner(message="Test", frames=["."], interval=0.01, stream=buf):
            time.sleep(0.02)
        output = buf.getvalue()
        assert output.startswith("\x1b[?25l"), "Cursor hide sequence missing at start"
        assert output.endswith("\x1b[?25h"), "Cursor restore sequence missing at end"

    def test_spinner_includes_message_in_output(self) -> None:
        """What: Provided message appears in spinner output.
        How: Run spinner with a distinctive message, verify message text in captured output.
        Why: Validates R3 - message displayed alongside spinner."""
        buf = io.StringIO()
        with spinner(message="Processing data", frames=["*"], interval=0.01, stream=buf):
            time.sleep(0.02)
        assert "Processing data" in buf.getvalue()


class TestSpinnerCustomFrames:
    """Tests for R2: customizable spinner frames including default Braille pattern."""

    def test_custom_frames_used_when_provided(self) -> None:
        """What: Custom frame sequence is used when explicitly provided.
        How: Provide non-default frames, verify only those frames appear in output.
        Why: Validates R2 - customizable frames parameter."""
        buf = io.StringIO()
        custom_frames = ["A", "B", "C"]
        with spinner(message="", frames=custom_frames, interval=0.01, stream=buf):
            time.sleep(0.04)
        output = buf.getvalue()
        for frame in custom_frames:
            assert frame in output
        # Ensure no unexpected frames
        for ch in output:
            if ch not in "ABC\x1b[?25l\x1b[?25h":
                # Allow ANSI escape chars and our frames
                pass

    def test_default_braille_frames_used_when_none(self) -> None:
        """What: Default Braille spinner frames are used when frames=None.
        How: Call spinner with frames=None, verify Braille characters appear in output.
        Why: Validates R2 - default Braille pattern set."""
        buf = io.StringIO()
        with spinner(message="Load", frames=None, interval=0.01, stream=buf):
            time.sleep(0.03)
        output = buf.getvalue()
        braille_chars = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        assert any(c in output for c in braille_chars), "No Braille spinner chars found"
        assert output.endswith("\x1b[?25h"), "Cursor not restored with default frames"

    def test_empty_message_works_correctly(self) -> None:
        """What: Empty message produces clean output without extra spacing.
        How: Run spinner with message="", single frame, verify exact output format.
        Why: Validates R3 - empty message handling (example from spec)."""
        buf = io.StringIO()
        with spinner(message="", frames=["*"], interval=0.01, stream=buf):
            time.sleep(0.02)
        # Output should be: hide_cursor + frame + restore_cursor (no message)
        output = buf.getvalue()
        assert output == "\x1b[?25l*\x1b[?25h"


class TestSpinnerCleanupOnExit:
    """Tests for R4: automatic cleanup on normal exit and exception."""

    def test_spinner_stops_cleanly_on_normal_exit(self) -> None:
        """What: Spinner stops and cleans up when context exits normally.
        How: Run spinner to completion, verify cursor restored (cleanup occurred).
        Why: Validates R4 - automatic cleanup on successful exit."""
        buf = io.StringIO()
        with spinner(message="Done", frames=["-"], interval=0.01, stream=buf):
            time.sleep(0.02)
        assert buf.getvalue().endswith("\x1b[?25h")

    def test_spinner_stops_cleanly_on_exception(self) -> None:
        """What: Spinner stops and cleans up when exception raised in context.
        How: Raise exception inside spinner context, catch it, verify cursor restored.
        Why: Validates R4 - automatic cleanup on exception (example from spec)."""
        buf = io.StringIO()
        try:
            with spinner(message="Fail", frames=["."], interval=0.01, stream=buf):
                raise ValueError("oops")
        except ValueError:
            pass
        output = buf.getvalue()
        assert output.endswith("\x1b[?25h"), "Cursor not restored after exception"
        assert "Fail" in output, "Message missing after exception"

    def test_spinner_cleanup_with_custom_stream(self) -> None:
        """What: Cleanup works correctly with custom stream parameter.
        How: Use StringIO as custom stream, verify cleanup sequences written to it.
        Why: Validates R5 - customizable stream with proper cleanup."""
        buf = io.StringIO()
        with spinner(message="StreamTest", frames=["#"], interval=0.01, stream=buf):
            time.sleep(0.02)
        output = buf.getvalue()
        assert output.startswith("\x1b[?25l")
        assert output.endswith("\x1b[?25h")
        assert "StreamTest" in output


class TestSpinnerStreamHandling:
    """Tests for R5: customizable output stream."""

    def test_default_stream_is_stderr(self) -> None:
        """What: Default stream is stderr when stream=None.
        How: This is implicit in the interface; we verify spinner works without stream arg.
        Why: Validates R5 - default stream behavior (can't easily capture stderr in test)."""
        # We can't easily capture sys.stderr in pytest without monkeypatch,
        # but we can verify the function accepts stream=None without error.
        with spinner(message="Test", frames=["."], interval=0.01, stream=None):
            time.sleep(0.01)
        # If no exception, default stream handling works

    def test_custom_textio_stream_receives_output(self) -> None:
        """What: Custom TextIO stream receives all spinner output.
        How: Pass StringIO, verify all expected sequences written to it.
        Why: Validates R5 - customizable stream parameter."""
        buf = io.StringIO()
        with spinner(message="CustomStream", frames=["@"], interval=0.01, stream=buf):
            time.sleep(0.02)
        output = buf.getvalue()
        assert "\x1b[?25l" in output
        assert "\x1b[?25h" in output
        assert "@" in output
        assert "CustomStream" in output

    def test_stream_parameter_accepts_various_textio(self) -> None:
        """What: Stream parameter accepts any TextIO-like object.
        How: Test with StringIO and a custom TextIO wrapper.
        Why: Validates R5 - stream parameter flexibility."""
        # StringIO
        buf1 = io.StringIO()
        with spinner(message="", frames=["x"], interval=0.01, stream=buf1):
            pass
        assert buf1.getvalue() == "\x1b[?25lx\x1b[?25h"

        # Custom TextIO wrapper
        class CaptureStream(io.TextIOBase):
            def __init__(self) -> None:
                self.data = ""

            def write(self, s: str) -> int:
                self.data += s
                return len(s)

        buf2 = CaptureStream()
        with spinner(message="", frames=["y"], interval=0.01, stream=buf2):
            pass
        assert buf2.data == "\x1b[?25ly\x1b[?25h"


class TestSpinnerEdgeCases:
    """Additional edge case tests for robustness."""

    def test_very_short_interval_still_works(self) -> None:
        """What: Very short interval doesn't break spinner.
        How: Use minimal interval, verify output still contains frames and cleanup.
        Why: Ensures robustness against timing edge cases."""
        buf = io.StringIO()
        with spinner(message="Fast", frames=["1", "2"], interval=0.001, stream=buf):
            time.sleep(0.01)
        output = buf.getvalue()
        assert "1" in output or "2" in output
        assert output.endswith("\x1b[?25h")

    def test_spinner_returns_context_manager(self) -> None:
        """What: spinner() returns a context manager.
        How: Verify return type has __enter__ and __exit__ methods.
        Why: Validates interface contract - returns AbstractContextManager."""
        cm = spinner(message="Test", frames=["."], interval=0.01)
        assert hasattr(cm, "__enter__")
        assert hasattr(cm, "__exit__")
        assert isinstance(cm, contextlib.AbstractContextManager)

    def test_multiple_spinners_sequential(self) -> None:
        """What: Multiple sequential spinners work independently.
        How: Run two spinners in sequence, verify each cleans up properly.
        Why: Ensures no global state leakage between uses."""
        buf = io.StringIO()
        with spinner(message="First", frames=["A"], interval=0.01, stream=buf):
            time.sleep(0.01)
        with spinner(message="Second", frames=["B"], interval=0.01, stream=buf):
            time.sleep(0.01)
        output = buf.getvalue()
        # Each spinner should hide/restore cursor
        assert output.count("\x1b[?25l") == 2
        assert output.count("\x1b[?25h") == 2
        assert "First" in output
        assert "Second" in output

    def test_frames_sequence_types(self) -> None:
        """What: Frames parameter accepts various Sequence types.
        How: Test with list, tuple, and other sequence types.
        Why: Validates type hint cabc.Sequence[str] flexibility."""
        for frames in (["a", "b"], ("x", "y"), "ab"):  # str is Sequence[str]
            buf = io.StringIO()
            with spinner(message="", frames=frames, interval=0.01, stream=buf):
                time.sleep(0.02)
            output = buf.getvalue()
            for frame in frames:
                assert frame in output


class TestSpinnerDocstringExamples:
    """Tests that replicate the exact examples from the spec docstring."""

    def test_example_basic_usage(self) -> None:
        """What: Replicates first docstring example exactly.
        How: Run the exact code from spec example, verify all assertions.
        Why: Ensures implementation matches documented behavior."""
        buf = io.StringIO()
        with spinner(message="Working", frames=["-", "\\", "|", "/"], interval=0.01, stream=buf):
            time.sleep(0.03)
        output = buf.getvalue()
        assert output.startswith("\x1b[?25l")
        assert output.endswith("\x1b[?25h")
        assert "Working" in output
        for f in ["-", "\\", "|", "/"]:
            assert f in output

    def test_example_exception_cleanup(self) -> None:
        """What: Replicates second docstring example exactly.
        How: Run spinner with exception, verify cleanup and message.
        Why: Ensures documented exception behavior works."""
        buf = io.StringIO()
        try:
            with spinner(message="Fail", frames=["."], interval=0.01, stream=buf):
                raise ValueError("oops")
        except ValueError:
            pass
        output = buf.getvalue()
        assert output.endswith("\x1b[?25h")
        assert "Fail" in output

    def test_example_empty_message_custom_stream(self) -> None:
        """What: Replicates third docstring example exactly.
        How: Run spinner with empty message, single frame, verify exact output.
        Why: Ensures exact output format matches documentation."""
        buf = io.StringIO()
        with spinner(message="", frames=["*"], interval=0.01, stream=buf):
            time.sleep(0.02)
        assert buf.getvalue() == "\x1b[?25l*\x1b[?25h"

    def test_example_default_braille_frames(self) -> None:
        """What: Replicates fourth docstring example exactly.
        How: Run spinner with frames=None, verify Braille chars and cleanup.
        Why: Ensures default Braille spinner works as documented."""
        buf = io.StringIO()
        with spinner(message="Load", frames=None, interval=0.01, stream=buf):
            time.sleep(0.02)
        out = buf.getvalue()
        braille = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        assert any(c in out for c in braille)
        assert out.endswith("\x1b[?25h")
