"""build.py notes(): the switches that do not go well together are said before the build."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build  # noqa: E402


def test_distortion_mix_without_real_costs_is_said():
    said, = build.notes({'HX_DIST_XOVER': '1'})
    assert '13B, 18A and 29C' in said and 'HX_REAL_COSTS' in said


def test_nothing_is_said_otherwise():
    for env in ({}, {'HX_REAL_COSTS': '1'}, {'HX_DIST_XOVER': '1', 'HX_REAL_COSTS': '1'}):
        assert build.notes(env) == []
