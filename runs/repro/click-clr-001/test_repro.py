"""
Tests for click.spinner module.

Covers:
- R1: spinner() context manager with animated spinner and optional message
- R2: Custom animation frames and frame interval
- R3: Terminal cleanup on normal exit and exception (cursor visibility, line clearing)
- R4: Updating displayed message while spinner is running
- Direct Spinner class usage (start/stop/update)
"""

import sys
import time
from io import StringIO
from unittest.mock import patch, MagicMock

import pytest

from click.spinner import spinner, Spinner


# =============================================================================
# R1: Basic spinner context manager usage
# =============================================================================

def test_spinner_context_manager_basic_usage():
    """
    What: Test basic spinner context manager displays message and animation frames.
    How: Create spinner with message, enter/exit context, capture output.
    Why: Verifies R1 - spinner() returns context manager showing message and frames.
    """
    out = StringIO()
    with spinner("Processing", stream=out) as s:
        pass  # Brief context to allow at least one frame render
    output = out.getvalue()

    assert "Processing" in output, "Message should appear in output"
    # Default frames include Braille spinner characters
    default_frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    assert any(c in output for c in default_frames), "At least one spinner frame should appear"


def test_spinner_context_manager_without_message():
    """
    What: Test spinner works with empty/default message.
    How: Create spinner with no message argument.
    Why: Verifies message parameter is optional per signature.
    """
    out = StringIO()
    with spinner(stream=out) as s:
        pass
    output = out.getvalue()
    # Should not crash, may have just frames
    assert isinstance(output, str)


def test_spinner_returns_spinner_instance():
    """
    What: Test spinner() returns a Spinner instance usable as context manager.
    How: Call spinner() and verify type and context manager protocol.
    Why: Ensures return type matches Spinner class for direct usage too.
    """
    out = StringIO()
    s = spinner("Test", stream=out)
    assert isinstance(s, Spinner)
    assert hasattr(s, "__enter__")
    assert hasattr(s, "__exit__")
    assert hasattr(s, "start")
    assert hasattr(s, "stop")
    assert hasattr(s, "update")


# =============================================================================
# R2: Custom animation frames and frame interval
# =============================================================================

def test_spinner_custom_frames():
    """
    What: Test spinner accepts custom frames list and displays them.
    How: Provide custom frames=["A", "B", "C"], run spinner, verify all appear.
    Why: Verifies R2 - custom frames parameter works.
    """
    out = StringIO()
    custom_frames = ["A", "B", "C"]
    with spinner("Custom", frames=custom_frames, interval=0.01, stream=out) as s:
        time.sleep(0.05)  # Allow multiple frame cycles
    output = out.getvalue()

    assert "Custom" in output
    for frame in custom_frames:
        assert frame in output, f"Custom frame '{frame}' should appear in output"


def test_spinner_custom_interval():
    """
    What: Test spinner respects custom frame interval timing.
    How: Use very short interval, measure frames produced in fixed time.
    Why: Verifies R2 - interval parameter controls animation speed.
    """
    out = StringIO()
    frames = ["1", "2", "3", "4"]
    interval = 0.01  # 10ms per frame = ~100 frames/sec

    start = time.perf_counter()
    with spinner("Timing", frames=frames, interval=interval, stream=out) as s:
        time.sleep(0.1)  # Run for ~100ms
    elapsed = time.perf_counter() - start

    output = out.getvalue()
    # With 10ms interval and 4 frames, each cycle = 40ms. In 100ms expect ~2-3 cycles = 8-12 frames
    frame_count = sum(output.count(f) for f in frames)
    assert frame_count >= 6, f"Expected multiple frames, got {frame_count} in {elapsed:.3f}s"


def test_spinner_default_frames_used_when_none():
    """
    What: Test default frames are used when frames=None.
    How: Don't pass frames, verify default Braille frames appear.
    Why: Ensures default behavior matches spec examples.
    """
    out = StringIO()
    with spinner("Default", interval=0.01, stream=out) as s:
        time.sleep(0.05)
    output = out.getvalue()

    default_frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    assert any(c in output for c in default_frames)


def test_spinner_custom_stream_parameter():
    """
    What: Test spinner writes to custom stream parameter.
    How: Pass StringIO as stream, verify output goes there not stdout.
    Why: Verifies stream parameter is respected.
    """
    custom_stream = StringIO()
    with spinner("StreamTest", stream=custom_stream, interval=0.01) as s:
        time.sleep(0.02)
    assert "StreamTest" in custom_stream.getvalue()


# =============================================================================
# R3: Terminal cleanup on normal exit and exception
# =============================================================================

def test_spinner_cleanup_on_normal_exit():
    """
    What: Test terminal cleanup (cursor restore, line clear) on normal context exit.
    How: Run spinner context, check output contains cursor show escape sequence.
    Why: Verifies R3 - proper cleanup on normal exit.
    """
    out = StringIO()
    with spinner("NormalExit", stream=out, interval=0.01) as s:
        time.sleep(0.02)
    output = out.getvalue()

    # Cursor should be restored: \x1b[?25h (show cursor)
    assert "\x1b[?25h" in output, "Cursor show sequence should be present on exit"
    # Line should be cleared: \r\x1b[K or similar
    assert "\x1b[K" in output or "\r" in output, "Line clear or carriage return should be present"


def test_spinner_cleanup_on_exception():
    """
    What: Test terminal cleanup occurs even when exception raised in context.
    How: Raise exception inside spinner context, verify cleanup sequences present.
    Why: Verifies R3 - cleanup on exception (cursor restored, no hidden cursor left).
    """
    out = StringIO()
    try:
        with spinner("Failing", stream=out, interval=0.01) as s:
            time.sleep(0.01)
            raise ValueError("oops")
    except ValueError:
        pass
    output = out.getvalue()

    assert "Failing" in output, "Message should appear before exception"
    # Cursor should be restored (not left hidden)
    # Spec: "\x1b[?25l" not in output or "\x1b[?25h" in output
    cursor_hidden = "\x1b[?25l" in output
    cursor_shown = "\x1b[?25h" in output
    assert not cursor_hidden or cursor_shown, "Cursor should not remain hidden after exception"


def test_spinner_hides_cursor_during_run():
    """
    What: Test cursor is hidden while spinner is running.
    How: Check for cursor hide escape sequence in output during spin.
    Why: Part of proper terminal behavior - hide cursor during animation.
    """
    out = StringIO()
    with spinner("HideCursor", stream=out, interval=0.01) as s:
        time.sleep(0.02)
        # Capture output while still in context
        mid_output = out.getvalue()
    # During run, cursor should be hidden
    assert "\x1b[?25l" in mid_output, "Cursor should be hidden during spinner run"


def test_spinner_clears_line_on_stop():
    """
    What: Test line is cleared when spinner stops.
    How: Verify line clear escape sequence appears on exit.
    Why: Prevents spinner artifacts remaining on terminal.
    """
    out = StringIO()
    with spinner("ClearLine", stream=out, interval=0.01) as s:
        time.sleep(0.02)
    output = out.getvalue()

    # Line clear sequence \x1b[K or carriage return + clear
    assert "\x1b[K" in output or "\r" in output, "Line should be cleared on stop"


# =============================================================================
# R4: Update message while spinner is running
# =============================================================================

def test_spinner_update_message():
    """
    What: Test updating message while spinner is running.
    How: Call update() with new messages, verify all appear in output.
    Why: Verifies R4 - update() changes displayed message dynamically.
    """
    out = StringIO()
    with spinner("Step 1", stream=out, interval=0.01) as s:
        time.sleep(0.02)
        s.update("Step 2")
        time.sleep(0.02)
        s.update("Step 3")
        time.sleep(0.02)
    output = out.getvalue()

    assert "Step 1" in output, "Initial message should appear"
    assert "Step 2" in output, "First update should appear"
    assert "Step 3" in output, "Second update should appear"


def test_spinner_update_with_none_message():
    """
    What: Test update(None) clears or keeps current message.
    How: Call update(None), verify no crash and behavior is reasonable.
    Why: Signature allows message: str | None = None.
    """
    out = StringIO()
    with spinner("Initial", stream=out, interval=0.01) as s:
        time.sleep(0.01)
        s.update(None)
        time.sleep(0.01)
    output = out.getvalue()
    assert "Initial" in output  # Original should still be there at some point


def test_spinner_update_after_stop_no_crash():
    """
    What: Test update() after stop() doesn't crash (idempotent-ish).
    How: Stop spinner then call update, verify no exception.
    Why: Defensive programming - methods should be safe to call.
    """
    out = StringIO()
    s = Spinner("Test", stream=out, interval=0.01)
    s.start()
    time.sleep(0.01)
    s.stop()
    # Should not raise
    s.update("After stop")
    # Output may or may not contain it, but no crash


# =============================================================================
# Direct Spinner class usage
# =============================================================================

def test_spinner_class_direct_usage():
    """
    What: Test Spinner class can be used directly with start/stop/update.
    How: Instantiate Spinner, call start(), update(), stop(), verify output.
    Why: Verifies class interface works per spec examples.
    """
    out = StringIO()
    s = Spinner("Direct", stream=out, interval=0.01)
    s.start()
    time.sleep(0.02)
    s.update("Updated")
    time.sleep(0.02)
    s.stop()
    output = out.getvalue()

    assert "Direct" in output, "Initial message should appear"
    assert "Updated" in output, "Updated message should appear"


def test_spinner_class_start_stop_idempotent():
    """
    What: Test multiple start/stop calls don't crash.
    How: Call start twice, stop twice, verify no exceptions.
    Why: Defensive - context manager may call start/stop multiple times.
    """
    out = StringIO()
    s = Spinner("Idempotent", stream=out, interval=0.01)
    s.start()
    s.start()  # Second start
    time.sleep(0.01)
    s.stop()
    s.stop()  # Second stop
    # No crash = pass


def test_spinner_class_context_manager_protocol():
    """
    What: Test Spinner instance works as context manager directly.
    How: Use Spinner() in with statement, verify __enter__/__exit__ work.
    Why: Spinner class implements context manager protocol.
    """
    out = StringIO()
    with Spinner("ContextManager", stream=out, interval=0.01) as s:
        assert s is not None
        time.sleep(0.01)
    output = out.getvalue()
    assert "ContextManager" in output


# =============================================================================
# Edge cases and integration
# =============================================================================

def test_spinner_with_non_tty_stream():
    """
    What: Test spinner works with non-TTY stream (StringIO).
    How: Use StringIO (not a TTY), verify no ANSI codes crash it.
    Why: Stream parameter accepts any TextIO, not just terminals.
    """
    out = StringIO()
    with spinner("NonTTY", stream=out, interval=0.01) as s:
        time.sleep(0.01)
    output = out.getvalue()
    assert "NonTTY" in output


def test_spinner_empty_frames_list():
    """
    What: Test behavior with empty frames list.
    How: Pass frames=[], verify no crash (may use defaults or nothing).
    Why: Edge case - empty list should be handled gracefully.
    """
    out = StringIO()
    # Empty frames might fall back to defaults or produce no animation
    with spinner("EmptyFrames", frames=[], interval=0.01, stream=out) as s:
        time.sleep(0.01)
    output = out.getvalue()
    assert "EmptyFrames" in output  # Message should still show


def test_spinner_single_frame():
    """
    What: Test spinner with single frame.
    How: Pass frames=["X"], verify that frame appears.
    Why: Minimal valid frames list.
    """
    out = StringIO()
    with spinner("SingleFrame", frames=["X"], interval=0.01, stream=out) as s:
        time.sleep(0.02)
    output = out.getvalue()
    assert "X" in output


def test_spinner_interval_zero():
    """
    What: Test spinner with interval=0 (as fast as possible).
    How: Use interval=0, run briefly, verify frames produced.
    Why: Boundary value for interval parameter.
    """
    out = StringIO()
    with spinner("ZeroInterval", frames=["A", "B"], interval=0, stream=out) as s:
        time.sleep(0.01)
    output = out.getvalue()
    assert "A" in output or "B" in output


def test_spinner_message_with_special_characters():
    """
    What: Test spinner handles messages with special characters.
    How: Use message with unicode, newlines, ANSI codes.
    Why: Real-world messages may contain various characters.
    """
    out = StringIO()
    msg = "Processing 🎉 \n newline \r carriage"
    with spinner(msg, stream=out, interval=0.01) as s:
        time.sleep(0.01)
    output = out.getvalue()
    assert "Processing" in output
    assert "🎉" in output


def test_spinner_concurrent_updates():
    """
    What: Test rapid successive updates.
    How: Call update() many times quickly, verify no crash.
    Why: Stress test for update mechanism.
    """
    out = StringIO()
    with spinner("Start", stream=out, interval=0.001) as s:
        for i in range(20):
            s.update(f"Step {i}")
    output = out.getvalue()
    assert "Start" in output
    assert "Step 19" in output


def test_spinner_nested_contexts():
    """
    What: Test nested spinner contexts (outer/inner).
    How: Start spinner, then another inside, verify both work.
    Why: Nested usage should not interfere with cleanup.
    """
    out = StringIO()
    with spinner("Outer", stream=out, interval=0.01) as outer:
        time.sleep(0.01)
        with spinner("Inner", stream=out, interval=0.01) as inner:
            time.sleep(0.01)
            inner.update("Inner updated")
        outer.update("Outer updated")
        time.sleep(0.01)
    output = out.getvalue()
    assert "Outer" in output
    assert "Inner" in output
    assert "Inner updated" in output
    assert "Outer updated" in output


# =============================================================================
# Stream handling edge cases
# =============================================================================

def test_spinner_default_stream_is_stderr():
    """
    What: Test spinner defaults to sys.stderr when stream=None.
    How: Mock sys.stderr, verify spinner writes to it.
    Why: Default stream behavior per common CLI conventions.
    """
    mock_stderr = StringIO()
    with patch.object(sys, 'stderr', mock_stderr):
        with spinner("DefaultStream", interval=0.01) as s:
            time.sleep(0.01)
    output = mock_stderr.getvalue()
    assert "DefaultStream" in output


def test_spinner_flushes_stream():
    """
    What: Test spinner flushes stream after writes.
    How: Use mock stream with flush tracking, verify flush called.
    Why: Ensures output appears immediately in terminals.
    """
    mock_stream = MagicMock(spec=StringIO)
    mock_stream.write = MagicMock()
    mock_stream.flush = MagicMock()
    mock_stream.isatty = MagicMock(return_value=True)

    with spinner("FlushTest", stream=mock_stream, interval=0.01) as s:
        time.sleep(0.02)

    assert mock_stream.flush.called, "Stream should be flushed during spinner run"


def test_spinner_handles_broken_pipe():
    """
    What: Test spinner handles BrokenPipeError on write.
    How: Mock stream.write to raise BrokenPipeError, verify no crash.
    Why: Common when piping output to head/less.
    """
    mock_stream = MagicMock(spec=StringIO)
    mock_stream.write = MagicMock(side_effect=BrokenPipeError())
    mock_stream.flush = MagicMock()
    mock_stream.isatty = MagicMock(return_value=True)

    # Should not raise BrokenPipeError
    with spinner("PipeTest", stream=mock_stream, interval=0.01) as s:
        time.sleep(0.01)

    # If we get here without exception, test passes


# =============================================================================
# Type signature compliance
# =============================================================================

def test_spinner_function_signature():
    """
    What: Test spinner() function signature matches spec.
    How: Inspect signature parameters and defaults.
    Why: Ensures API compatibility.
    """
    import inspect
    sig = inspect.signature(spinner)
    params = sig.parameters

    assert 'message' in params
    assert params['message'].default == ""
    assert 'frames' in params
    assert params['frames'].default is None
    assert 'interval' in params
    assert params['interval'].default == 0.1
    assert 'stream' in params
    assert params['stream'].default is None


def test_spinner_class_methods_exist():
    """
    What: Test Spinner class has all required methods.
    How: Check for __enter__, __exit__, start, stop, update.
    Why: Verifies class interface completeness.
    """
    required_methods = ['__enter__', '__exit__', 'start', 'stop', 'update']
    for method in required_methods:
        assert hasattr(Spinner, method), f"Spinner missing method: {method}"
        assert callable(getattr(Spinner, method)), f"Spinner.{method} not callable"


# =============================================================================
# Performance/sanity
# =============================================================================

def test_spinner_low_overhead():
    """
    What: Test spinner has minimal overhead when not in TTY.
    How: Run many iterations quickly, verify reasonable performance.
    Why: Spinner shouldn't block application significantly.
    """
    out = StringIO()
    start = time.perf_counter()
    for _ in range(100):
        with spinner("Perf", stream=out, interval=0.001) as s:
            pass  # Immediate exit
    elapsed = time.perf_counter() - start
    # Should complete very quickly (well under 1 second for 100 iterations)
    assert elapsed < 1.0, f"Spinner overhead too high: {elapsed:.3f}s for 100 iterations"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
