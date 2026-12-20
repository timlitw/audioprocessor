"""Gain helper used by the selection louder/quieter nudges."""

import numpy as np

from audio.processing import apply_gain


def test_zero_db_is_noop():
    data = np.linspace(-0.5, 0.5, 100).astype(np.float32)
    np.testing.assert_allclose(apply_gain(data, 0.0), data, atol=1e-6)


def test_six_db_roughly_doubles():
    data = np.full(10, 0.1, dtype=np.float32)
    np.testing.assert_allclose(apply_gain(data, 6.0), 0.19952624, rtol=1e-4)


def test_negative_db_attenuates():
    data = np.full(10, 0.4, dtype=np.float32)
    assert apply_gain(data, -6.0).max() < 0.4


def test_clips_to_unit_range():
    data = np.array([0.9, -0.9], dtype=np.float32)
    out = apply_gain(data, 20.0)
    assert out.max() <= 1.0
    assert out.min() >= -1.0


def test_does_not_mutate_input():
    data = np.full(10, 0.25, dtype=np.float32)
    before = data.copy()
    apply_gain(data, 3.0)
    np.testing.assert_array_equal(data, before)
