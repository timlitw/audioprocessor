"""The pure view-remapping rule behind waveform view preservation."""

from app.waveform_widget import remap_sample


def test_position_before_edit_is_unchanged():
    assert remap_sample(100, edit_pos=500, delta=-200) == 100


def test_position_after_delete_shifts_left():
    assert remap_sample(1000, edit_pos=500, delta=-200) == 800


def test_position_inside_deleted_region_collapses_to_edit_point():
    # 600 was inside the removed range [500, 700)
    assert remap_sample(600, edit_pos=500, delta=-200) == 500


def test_position_after_insert_shifts_right():
    assert remap_sample(1000, edit_pos=500, delta=200) == 1200


def test_zero_delta_is_identity():
    assert remap_sample(1234, edit_pos=500, delta=0) == 1234


def test_unknown_edit_pos_is_identity():
    assert remap_sample(1234, edit_pos=None, delta=-500) == 1234


def test_negative_sample_passes_through():
    # -1 is the "no playhead / no selection" sentinel
    assert remap_sample(-1, edit_pos=500, delta=-200) == -1
