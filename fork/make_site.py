#!/usr/bin/env python3
"""make_site.py - the page that builds this version in the browser.

usage: make_site.py pins STOCK.hxf      builds every selection of the page with clang (some twenty minutes on four cores); writes fork/site/m4.json.gz (this repository's own
                                        Cortex-M4 code, assembled: a browser has no assembler), fork/site/pins.json (the MD5s to expect) and fork/made_from.json (the SHA-256
                                        of those two and of every file of the repository that the builds read)
       make_site.py site DIR            the page's folder, ready to publish; no firmware file is needed or read

After a change in a file that a build reads, run `pins` again: until then `site` refuses, and names the file. What no build reads (the tools for the unit, the tests) may
change. `site` also refuses a version name (VERSION in fork/site/index.html) that was released, by its tag hxpad-VERSION, with other images.
"""
import concurrent.futures
import gzip
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

FORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(FORK)
SITE = os.path.join(FORK, 'site')
MADE = os.path.join(FORK, 'made_from.json')
KIT = ('build.py', 'tools', 'src', 'fork/run_build.py', 'fork/hxtra', 'LICENSE', 'NOTICE')      # what the page's build runs from
WHOLE = ('src/', 'tools/features/')                     # all of it counts, read or not: clang reads src/ by itself, and a new file there is a new source
TAG = 'hxpad-'
sys.path.insert(0, FORK)
import run_build                                                                                                    # noqa: E402

# every selection a person can make on the page
KINDS = {run_build.name(out, nam, six): (out, nam, six) for n in range(len(run_build.CHOICES) + 1)
         for out in itertools.combinations(sorted(run_build.CHOICES), n) for nam in run_build.NAM if run_build.fits(out, nam) for six in (False, True)}
ONE = r'''
import hashlib, json, os, sys, tempfile
root, stock, out, nam, six, found = sys.argv[1:]
read = set()
sys.addaudithook(lambda event, a: read.add(os.path.realpath(a[0])) if event == 'open' and isinstance(a[0], str) else None)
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
read = {os.path.relpath(f, os.path.realpath(root)) for f in read if f.startswith(os.path.realpath(root) + os.sep) and os.path.isfile(f)}
json.dump({'modules': modules, 'read': sorted(read)}, open(found, 'w'))
'''


EXPECTED = ('fork/site/pins.json', 'fork/site/m4.json.gz')


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def tracked():
    return [f for f in git('ls-files', *KIT).split('\n') if f]


def sha(f):
    with open(os.path.join(ROOT, f), 'rb') as data:
        return hashlib.sha256(data.read()).hexdigest()


def check_sources():
    """Refuses pins.json and m4.json.gz made from other files than these: every person's build would end in the page's MD5 error."""
    with open(MADE) as f:
        made = json.load(f)
    kit = tracked()
    wrong = [f for f in made if f not in kit + list(EXPECTED) or not os.path.isfile(os.path.join(ROOT, f)) or sha(f) != made[f]]
    wrong += [f for f in kit if f.startswith(WHOLE) and f not in made]
    if wrong:
        sys.exit(f"make_site: fork/site/pins.json is not of this code. Changed, gone or new since it was made: {', '.join(sorted(wrong))}\n"
                 'Run: python3 fork/make_site.py pins STOCK.hxf')


def check_version():
    """Refuses a page whose version name is of another firmware than the release's, or not the readmes'."""
    with open(os.path.join(SITE, 'index.html')) as f:
        version = re.search(r'^const VERSION = "(\d+(?:\.\d+)+)";', f.read(), re.M).group(1)
    for name in ('README.md', 'README.pt-BR.md'):
        with open(os.path.join(ROOT, name)) as f:
            named = set(re.findall(rf'releases/tag/{TAG}([\d.]+\d)', f.read()))
        if version not in named:
            sys.exit(f"make_site: the page is version {version}; {name} links to {', '.join(sorted(named)) or 'none'}")
    number = lambda v: tuple(map(int, v.split('.')))
    released = sorted((t[len(TAG):] for t in git('tag', '-l', TAG + '*').split() if re.fullmatch(rf'{TAG}\d+(\.\d+)*', t)), key=number)
    if not released:
        sys.exit(f'make_site: no {TAG}* tags here, so nothing tells what is released: git fetch --tags')
    if version not in released:                 # the push that the tag is then put on
        if number(version) < number(released[-1]):
            sys.exit(f'make_site: the page is version {version}, which has no tag, and {released[-1]} is released')
        print(f'version {version}: not released yet (no tag {TAG}{version}); the newest released is {released[-1]}')
        return
    images = lambda text: {k: v['image'] for k, v in json.loads(text).items()}
    with open(os.path.join(SITE, 'pins.json')) as f:
        if images(f.read()) != images(git('show', f'{TAG}{version}:fork/site/pins.json')):
            sys.exit(f'make_site: version {version} was released with other images ({TAG}{version}): give this one a new version in fork/site/index.html and the readmes')


def pins(stock):
    stock = os.path.abspath(stock)
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_')}
    with tempfile.TemporaryDirectory() as d:
        env['PYTHONPYCACHEPREFIX'] = f'{d}/none'        # no compiled copy is found: every module's source is read, and so is in made_from.json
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
        for k, m in found['modules'].items():
            modules[k] = codes.setdefault(json.dumps(m, sort_keys=True), len(codes))
    with open(os.path.join(SITE, 'm4.json.gz'), 'wb') as f, gzip.GzipFile('', 'wb', 9, f, 0) as z:
        z.write(json.dumps({'modules': dict(sorted(modules.items())), 'codes': [json.loads(c) for c in codes]}).encode())
    with open(os.path.join(SITE, 'pins.json'), 'w') as f:
        json.dump({k: md5 for k, (md5, _) in done.items()}, f, indent=0)
        f.write('\n')
    read = {f for _, found in done.values() for f in found['read']}
    kit = tracked()
    if read - set(kit):
        sys.exit(f"make_site: the builds read what is not in the page's kit (git add?): {', '.join(sorted(read - set(kit)))}")
    with open(MADE, 'w') as f:
        json.dump({f: sha(f) for f in sorted(read | {f for f in kit if f.startswith(WHOLE)} | set(EXPECTED))}, f, indent=0)
        f.write('\n')
    both = [done[run_build.name(six=six)][0]['file'] for six in (False, True)]
    print(len(done), 'builds,', len({md5['image'] for md5, _ in done.values()}), 'different;', len(modules), 'modules,', len(codes), 'codes;', *both)


def site(to):
    if os.path.exists(to) and os.listdir(to):
        sys.exit(f'make_site: {to} is not empty')
    check_sources()
    check_version()
    os.makedirs(to, exist_ok=True)
    for name in sorted(os.listdir(SITE)):
        shutil.copy(os.path.join(SITE, name), to)
    with zipfile.ZipFile(os.path.join(to, 'kit.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in tracked():
            z.write(os.path.join(ROOT, f), f)
    with open(os.path.join(to, 'kit.zip'), 'rb') as f:
        print(to, 'kit.zip', os.path.getsize(f.name), 'bytes', hashlib.md5(f.read()).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('pins', 'site'):
        sys.exit(__doc__)
    {'pins': pins, 'site': site}[sys.argv[1]](sys.argv[2])
