"""fork/make_site.py: the page is made only from the code its expected files (fork/site/pins.json) were made from, under the name of
the version released with them. No firmware file is needed: the page is made on GitHub without one."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARTS = ('build.py', 'tools', 'src', 'fork', 'LICENSE', 'NOTICE', 'README.md', 'README.pt-BR.md')


def git(repo, *args):
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'tag.gpgsign=false', *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout


def version():
    text = (ROOT / 'fork/site/index.html').read_text()
    return text.split('const VERSION = "')[1].split('"')[0]


def commit(repo, tag=None):
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '--allow-empty', '-m', 'x')
    if tag:
        git(repo, 'tag', tag)


@pytest.fixture
def repo(tmp_path):
    """this repository's files as they are now, in a repository of their own, its version released"""
    to = tmp_path / 'repo'
    files = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', *PARTS], cwd=ROOT, check=True, capture_output=True, text=True).stdout.split('\n')
    for f in filter(None, files):
        if (ROOT / f).is_file():
            (to / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, to / f)
    git(to, 'init', '-q')
    commit(to, 'hxpad-' + version())
    return to


def make(repo):
    """(whether the page was made, what was said)"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_')}
    p = subprocess.run([sys.executable, '-B', 'fork/make_site.py', 'site', str(repo.parent / 'page')], cwd=repo, env=env, capture_output=True, text=True)
    made = (repo.parent / 'page' / 'kit.zip').exists()
    assert made == (p.returncode == 0), p.stderr
    return made, p.stdout + p.stderr


def add(path, text='\n'):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a') as f:
        f.write(text)


def test_the_page_is_made_from_this_repository(repo):
    made, said = make(repo)
    assert made, said


# a step of build.py, a feature, an assembly source that clang alone reads (an .include), a table, the DSP kernels of two choices, the runner
@pytest.mark.parametrize('name', ['build.py', 'tools/patch_bass.py', 'tools/features/real_costs.py', 'src/m4/usb_command.inc', 'tools/model_costs.csv',
                                  'tools/suboct/block/bass_block.asm', 'fork/hxtra/nam_multi_kernel.asm', 'fork/run_build.py', 'tools/sharc/sasm.py'])
def test_a_source_of_the_image_changed_after_the_pins_stops_the_page(repo, name):
    assert (repo / name).is_file()
    add(repo / name)
    made, said = make(repo)
    assert not made and name in said and 'pins' in said


def test_a_source_gone_or_new_stops_the_page(repo):
    git(repo, 'rm', '-q', 'tools/hxf.py')
    made, said = make(repo)
    assert not made and 'tools/hxf.py' in said
    git(repo, 'reset', '-q', '--hard')
    add(repo / 'src/m4/another.s')
    git(repo, 'add', '-A')
    made, said = make(repo)
    assert not made and 'src/m4/another.s' in said


@pytest.mark.parametrize('name', ['tools/hx_ctl.py', 'tools/qa/load_sweep.py', 'README.md'])
def test_what_no_build_reads_may_change(repo, name):
    assert (repo / name).is_file()
    add(repo / name)
    made, said = make(repo)
    assert made, said


@pytest.mark.parametrize('name', ['pins.json', 'm4.json.gz'])
def test_the_expected_files_themselves_are_the_ones_made(repo, name):
    """one of the two from another run, as a merge can leave them"""
    add(repo / 'fork/site' / name)
    made, said = make(repo)
    assert not made and name in said


def test_a_released_version_is_not_another_firmware(repo):
    """the tag's pins are others: the code changed and the page still has the released version's name"""
    pins = repo / 'fork/site/pins.json'
    now = pins.read_text()
    old = json.loads(now)
    old['nam-ours+three']['image'] = '0' * 32
    pins.write_text(json.dumps(old))
    git(repo, 'tag', '-d', 'hxpad-' + version())
    commit(repo, 'hxpad-' + version())
    pins.write_text(now)
    made, said = make(repo)
    assert not made and version() in said and 'released' in said


def test_a_version_not_released_yet_is_newer_than_every_released_one(repo):
    """the page is made by the push that the tag is then put on"""
    git(repo, 'tag', '-d', 'hxpad-' + version())
    git(repo, 'tag', 'hxpad-1.2')
    made, said = make(repo)
    assert made and 'not released yet' in said
    shutil.rmtree(repo.parent / 'page')
    git(repo, 'tag', 'hxpad-1000.1')
    made, said = make(repo)
    assert not made and '1000.1' in said


def test_without_the_tags_the_page_is_not_made(repo):
    git(repo, 'tag', '-d', 'hxpad-' + version())
    made, said = make(repo)
    assert not made and 'tags' in said


@pytest.mark.parametrize('name', ['README.md', 'README.pt-BR.md'])
def test_the_readmes_name_the_pages_version(repo, name):
    p = repo / name
    link = 'releases/tag/hxpad-' + version()
    assert link in p.read_text()
    p.write_text(p.read_text().replace(link, 'releases/tag/hxpad-0.9'))
    made, said = make(repo)
    assert not made and name in said
