"""Undo/redo correctness for delete (length-changing) and in-place ops."""

import numpy as np
import pytest

from core.undo_manager import UndoManager

SR = 44100


def make_audio(n=1000, channels=2):
    rng = np.random.default_rng(0)
    return rng.standard_normal((n, channels)).astype(np.float32)


def test_delete_undo_restores_original():
    original = make_audio()
    mgr = UndoManager()

    start, end = 200, 400
    mgr.push_delete("Delete", start, original[start:end].copy(), SR)
    edited = np.concatenate([original[:start], original[end:]], axis=0)

    data, edit_pos, delta = mgr.undo(edited)
    assert edit_pos == start
    assert delta == end - start
    np.testing.assert_array_equal(data, original)


def test_inplace_undo_preserves_length():
    """Regression: push_region entries were indistinguishable from deletes, so
    undoing a fade re-inserted the saved region and made the audio longer."""
    original = make_audio()
    mgr = UndoManager()

    start, end = 0, 300
    mgr.push_region("Fade In", start, original[start:end].copy(), SR)

    edited = original.copy()
    edited[start:end] *= 0.5

    data, edit_pos, delta = mgr.undo(edited)
    assert len(data) == len(original), "in-place undo must not change length"
    assert delta == 0
    assert edit_pos == start
    np.testing.assert_array_equal(data, original)


def test_inplace_redo_reapplies_effect():
    original = make_audio()
    mgr = UndoManager()

    start, end = 100, 250
    mgr.push_region("Gain", start, original[start:end].copy(), SR)
    edited = original.copy()
    edited[start:end] *= 0.5

    undone, _, _ = mgr.undo(edited)
    np.testing.assert_array_equal(undone, original)

    redone, _, delta = mgr.redo(undone)
    assert delta == 0
    np.testing.assert_allclose(redone, edited)


def test_delete_undo_redo_roundtrip():
    original = make_audio()
    mgr = UndoManager()

    start, end = 300, 500
    mgr.push_delete("Delete", start, original[start:end].copy(), SR)
    edited = np.concatenate([original[:start], original[end:]], axis=0)

    undone, _, _ = mgr.undo(edited)
    np.testing.assert_array_equal(undone, original)

    redone, _, delta = mgr.redo(undone)
    assert delta == -(end - start)
    np.testing.assert_array_equal(redone, edited)

    undone_again, _, _ = mgr.undo(redone)
    np.testing.assert_array_equal(undone_again, original)


def test_full_snapshot_reports_length_delta():
    original = make_audio(1000)
    mgr = UndoManager()

    mgr.push_full("Keep Selection", original, SR)
    edited = original[100:400].copy()

    data, edit_pos, delta = mgr.undo(edited)
    assert edit_pos is None, "full snapshots record no offset"
    assert delta == len(original) - len(edited)
    np.testing.assert_array_equal(data, original)


def test_undo_on_empty_stack_returns_none():
    assert UndoManager().undo(make_audio()) is None
    assert UndoManager().redo(make_audio()) is None
