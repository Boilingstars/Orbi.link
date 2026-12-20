"""Pilot pass rule treats Stretch 0 as a real value."""

from orbilink.pilot import _passes


def test_zero_stretch_violation_still_passes():
    assert _passes({"pdr": 1.0, "stretch_violation_eps0.1": 0.0})
    assert not _passes({"pdr": 1.0, "stretch_violation_eps0.1": None})
    assert not _passes({"pdr": 0.98, "stretch_violation_eps0.1": 0.0})
