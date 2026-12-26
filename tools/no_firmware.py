#!/usr/bin/env python3
"""no_firmware.py - no Line 6 firmware, capture or recording in the repository, in any commit it is given (default: all of HEAD's).

By name, by what a file starts with (a .hxf is an IFF FORM of L6 kind, its payload an L6IA image) and by size, so a renamed one is found too.
usage: no_firmware.py [REVISION RANGE]
"""
import subprocess
import sys

NAMES = ('.hxf', '.l6ia', '.nam', '.wav', '.hxb', '.hxp', '.hlx')
LARGEST = 3_000_000


def git(*args, **more):
    return subprocess.run(['git', *args], check=True, capture_output=True, **more).stdout


def wrong(path, size, head):
    if path.lower().endswith(NAMES):
        return 'its name'
    if head[:4] in (b'L6IA', b'AI6L') or (head[:4] == b'FORM' and b'L6' in head[:16]):
        return 'it is firmware'
    return 'its size' if size > LARGEST else None


def main():
    found = []
    seen = {}
    for line in git('rev-list', '--objects', *(sys.argv[1:] or ['HEAD']), text=True).splitlines():
        sha, _, path = line.partition(' ')
        if path:
            seen.setdefault(sha, path)
    sizes = git('cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)', input='\n'.join(seen), text=True)
    blobs = [(s, int(n)) for s, kind, n in (x.split() for x in sizes.splitlines()) if kind == 'blob']
    with subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        for sha, size in blobs:
            p.stdin.write(sha.encode() + b'\n')
            p.stdin.flush()
            p.stdout.readline()
            head = p.stdout.read(size + 1)[:16]
            why = wrong(seen[sha], size, head)
            if why:
                found.append(f'{seen[sha]} ({size} bytes, {sha[:9]}): {why}')
        p.stdin.close()
    print('\n'.join(found) if found else f'{len(blobs)} files, none of them firmware, a capture or a recording')
    return bool(found)


if __name__ == '__main__':
    sys.exit(main())
