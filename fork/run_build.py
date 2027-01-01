"""run_build.py - build.py in one process: each of its steps, a script it would start, runs here instead.

The page (fork/site/worker.js) needs it, since a browser starts no processes, and fork/make_site.py uses the same way, so what is
checked on the desktop is what the page runs. Nothing of the original project's files is changed for it.
"""
import contextlib
import io
import os
import runpy
import subprocess
import sys
from types import SimpleNamespace

FLAGS = ('HX_REAL_COSTS HX_BUILD_INFO HX_DSP_METER HX_FX_GATE HX_GATE_SC HX_LONG_PRESS HX_MORE_BLOCKS HX_OVERLOAD_GUARD HX_LOAD_METER '
         'HX_REAL_NAMES HX_VOLUME_OFF HX_IO_METER HX_EDITOR_EXTRAS HX_BASS_VOICE HX_BASSIST_LEVEL HX_LED_RESEND HX_NAM_SLOTS').split()
# what a person may leave out, which gives back HXtra's own way: a choice's name and its switch
CHOICES = {'bassist': 'HX_BASS_VOICE', 'leds': 'HX_LED_RESEND', 'costs': 'HX_REAL_COSTS', 'load': 'HX_LOAD_METER', 'editor': 'HX_EDITOR_EXTRAS', 'guard': 'HX_OVERLOAD_GUARD'}
NEEDS = {'load': 'guard'}                       # the load is measured in the guard's wait
NAM = ('ours', 'hxtra', 'none')                 # this version's kernel, HXtra's (fork/hxtra), or no NAM block
SIX = 'HX_MORE_SNAPSHOTS'


def fits(without, nam='ours'):
    return all(need not in without or c in without for c, need in NEEDS.items())


def name(without=(), nam='ours', six=False):
    """A selection's name, as fork/site/pins.json and the page have it."""
    return '+'.join([*sorted(without), 'nam-' + nam, 'six' if six else 'three'])


def environment(without=(), nam='ours', six=False):
    if set(without) - set(CHOICES) or nam not in NAM or not fits(without, nam):
        raise ValueError('no such selection: ' + name(without, nam, six))
    for k in [k for k in os.environ if k.startswith('HX_') and k not in ('HX_M4_CACHE', 'HX_CLANG')]:
        del os.environ[k]
    os.environ.update({f: '1' for f in FLAGS if f not in [CHOICES[c] for c in without]})
    if 'bassist' in without:                        # the level stage is the Bassist's: there is one Bassist, whole
        del os.environ['HX_BASSIST_LEVEL']
    if nam == 'none':
        os.environ['HX_NAM_SLOTS'] = '0'
    if six:
        os.environ[SIX] = '1'


def step(args, cwd=None, say=lambda text: None, **_):
    argv = list(args)[1:]                       # the first is the interpreter
    say(os.path.basename(argv[0]))
    here = os.path.dirname(os.path.abspath(argv[0]))
    if here not in sys.path:
        sys.path.insert(0, here)
    out, was = io.StringIO(), sys.argv
    sys.argv = argv
    code = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            runpy.run_path(argv[0], run_name='__main__')
    except SystemExit as e:
        if e.code not in (None, 0):
            code = 1
            out.write(str(e.code))
    finally:
        sys.argv = was
    return SimpleNamespace(stdout=out.getvalue(), stderr=out.getvalue() if code else '', returncode=code)


def build(root, stock, out, work, without=(), nam='ours', six=False, say=lambda text: None):
    """The .hxf at `out` from the stock file; the log. `root` is the repository."""
    environment(without, nam, six)
    os.chdir(root)
    sys.path.insert(0, os.path.join(root, 'tools', 'sharc'))         # what HXtra's kernel imports
    real, was, swapped = subprocess.run, sys.argv, []
    def instead(args, **more):                  # a step of build.py is a script of ours; the assembler, on a desktop, is not
        if nam == 'hxtra' and args[1:2] == ['tools/sharc/nam_multi.py']:
            args = [args[0], 'fork/hxtra/nam_multi.py', *args[2:]]
            swapped.append(args[1])
        return step(args, say=say, **more) if len(args) > 1 and args[0] == sys.executable and args[1].endswith('.py') else real(args, **more)
    subprocess.run = instead
    sys.argv = ['build.py', stock, '-o', out, '--work', work, '--no-check']
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            runpy.run_path('build.py', run_name='__main__')
    except SystemExit as e:
        if e.code not in (None, 0):
            raise RuntimeError(log.getvalue()[-3000:] + '\n' + str(e.code)) from None
    finally:
        subprocess.run, sys.argv = real, was
    if nam == 'hxtra' and not swapped:          # build.py no longer starts the kernel by that name: the file has ours
        raise RuntimeError("HXtra's NAM was asked for and its kernel was not built: see instead() in fork/run_build.py")
    return log.getvalue()


if __name__ == '__main__':
    import argparse
    import tempfile
    ap = argparse.ArgumentParser(description='Builds this version from the official HX Stomp 3.80.0 file.')
    ap.add_argument('stock')
    ap.add_argument('out')
    ap.add_argument('--without', nargs='+', default=[], choices=CHOICES, help='what to leave as HXtra has it (load goes with guard)')
    ap.add_argument('--nam', default='ours', choices=NAM, help="the NAM block: this version's, HXtra's, or none")
    ap.add_argument('--six', action='store_true', help='six snapshots')
    a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    stock, out = os.path.abspath(a.stock), os.path.abspath(a.out)
    with tempfile.TemporaryDirectory() as d:
        try:
            build(root, stock, out, d, a.without, a.nam, a.six, lambda text: print(text, flush=True))
        except (RuntimeError, ValueError) as e:
            sys.exit(str(e))
    print('Done:', out)
