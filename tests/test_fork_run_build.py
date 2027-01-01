"""fork/run_build.py: a build that asks for HXtra's own NAM kernel has it, or stops."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STEP = 'import subprocess, sys\nsubprocess.run([sys.executable, {!r}, "--mid-sweep"])\n'


@pytest.fixture
def run_build(monkeypatch):
    spec = importlib.util.spec_from_file_location('run_build_under_test', ROOT / 'fork/run_build.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(os, 'environ', os.environ.copy())
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.chdir(ROOT)
    return m


def fake(root, kernel):
    """a build.py whose only step is the kernel's, started by that name; each kernel's script leaves its own name"""
    (root / 'build.py').write_text(STEP.format(kernel))
    for d in ('tools/sharc', 'fork/hxtra'):
        (root / d).mkdir(parents=True)
        (root / d / 'nam_multi.py').write_text(f'open("ran", "a").write({d!r})\n')
    return root


def test_hxtras_kernel_runs_in_place_of_ours(run_build, tmp_path):
    root = fake(tmp_path, 'tools/sharc/nam_multi.py')
    run_build.build(str(root), 'stock', 'out', 'work', nam='hxtra')
    assert (root / 'ran').read_text() == 'fork/hxtra'


def test_a_build_that_would_keep_our_kernel_under_hxtras_name_stops(run_build, tmp_path):
    """build.py naming the same script another way"""
    root = fake(tmp_path, './tools/sharc/nam_multi.py')
    with pytest.raises(RuntimeError, match="HXtra's NAM"):
        run_build.build(str(root), 'stock', 'out', 'work', nam='hxtra')


def test_our_own_kernel_needs_no_swap(run_build, tmp_path):
    root = fake(tmp_path, 'tools/sharc/nam_multi.py')
    run_build.build(str(root), 'stock', 'out', 'work', nam='ours')
    assert (root / 'ran').read_text() == 'tools/sharc'
