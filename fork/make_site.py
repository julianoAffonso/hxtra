#!/usr/bin/env python3
"""make_site.py - the page that builds this version in the browser.

usage: make_site.py pins STOCK.hxf      builds every choice with clang (384; some twenty minutes on four cores); writes fork/site/m4.json.gz (this repository's own Cortex-M4 code,
                                        assembled: a browser has no assembler) and fork/site/pins.json (the MD5s to expect)
       make_site.py site DIR            the page's folder, ready to publish; no firmware file is needed or read

After any change under src/, tools/ or build.py: run `pins` again. The page's build stops when m4.json.gz is another source's.
"""
import concurrent.futures
import gzip
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

FORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(FORK)
SITE = os.path.join(FORK, 'site')
sys.path.insert(0, FORK)
import run_build                                                                                                    # noqa: E402

# every selection a person can make on the page
KINDS = {run_build.name(out, nam, six): (out, nam, six) for n in range(len(run_build.CHOICES) + 1)
         for out in itertools.combinations(sorted(run_build.CHOICES), n) for nam in run_build.NAM if run_build.fits(out, nam) for six in (False, True)}
ONE = r'''
import hashlib, json, os, sys, tempfile
root, stock, out, nam, six, found = sys.argv[1:]
sys.path[:0] = [os.path.join(root, 'fork'), os.path.join(root, 'tools')]
import m4asm, run_build
real, modules = m4asm.assemble_module, {}
def keep(src, include=()):
    code, symbols = real(src, include)
    modules[m4asm.key(src, include)] = {'code': code.hex(), 'symbols': symbols}
    return code, symbols
m4asm.assemble_module = keep
with tempfile.TemporaryDirectory() as d:
    run_build.build(root, stock, d + '/out.hxf', d + '/work', out.split(), nam, six == '1')
    print(hashlib.md5(open(d + '/out.hxf', 'rb').read()).hexdigest(), hashlib.md5(open(d + '/work/nam_lite.l6ia', 'rb').read()).hexdigest())
json.dump(modules, open(found, 'w'))
'''


def pins(stock):
    stock = os.path.abspath(stock)
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_')}
    with tempfile.TemporaryDirectory() as d:
        def one(kind):
            out, nam, six = KINDS[kind]
            p = subprocess.run([sys.executable, '-B', '-c', ONE, ROOT, stock, ' '.join(out), nam, str(int(six)), f'{d}/{kind}'], env=env, capture_output=True, text=True)
            if p.returncode:
                sys.exit(f'make_site: the build {kind} failed\n{p.stderr[-1500:]}')
            return dict(zip(('file', 'image'), p.stdout.split())), json.load(open(f'{d}/{kind}'))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            done = dict(zip(KINDS, pool.map(one, KINDS)))
    modules, codes = {}, {}                    # the same code comes from many selections: kept once
    for _, found in done.values():
        for k, m in found.items():
            modules[k] = codes.setdefault(json.dumps(m, sort_keys=True), len(codes))
    with open(os.path.join(SITE, 'm4.json.gz'), 'wb') as f, gzip.GzipFile('', 'wb', 9, f, 0) as z:
        z.write(json.dumps({'modules': dict(sorted(modules.items())), 'codes': [json.loads(c) for c in codes]}).encode())
    with open(os.path.join(SITE, 'pins.json'), 'w') as f:
        json.dump({k: md5 for k, (md5, _) in done.items()}, f, indent=0)
        f.write('\n')
    both = [done[run_build.name(six=six)][0]['file'] for six in (False, True)]
    print(len(done), 'builds,', len({md5['image'] for md5, _ in done.values()}), 'different;', len(modules), 'modules,', len(codes), 'codes;', *both)


def site(to):
    if os.path.exists(to) and os.listdir(to):
        sys.exit(f'make_site: {to} is not empty')
    os.makedirs(to, exist_ok=True)
    for name in sorted(os.listdir(SITE)):
        shutil.copy(os.path.join(SITE, name), to)
    files = subprocess.run(['git', 'ls-files', 'build.py', 'tools', 'src', 'fork/run_build.py', 'fork/hxtra', 'LICENSE', 'NOTICE'], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.split('\n')
    with zipfile.ZipFile(os.path.join(to, 'kit.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in filter(None, files):
            z.write(os.path.join(ROOT, f), f)
    with open(os.path.join(to, 'kit.zip'), 'rb') as f:
        print(to, 'kit.zip', os.path.getsize(f.name), 'bytes', hashlib.md5(f.read()).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('pins', 'site'):
        sys.exit(__doc__)
    {'pins': pins, 'site': site}[sys.argv[1]](sys.argv[2])
