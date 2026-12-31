"""the upstream branch with the stage as an option of its own: sizes off and on, and what each leaves of the selections (nothing in the tree changes)"""
import sys, itertools
sys.path[:0] = ['tools', 'tools/sharc', 'PATH_TO/port']
import block3, patch_bassist as pb, sharc_pack as sp, patch_amp as pa, splice5
base = pb.source(); text = splice5.splice(base)
def measure(src, slots, table):
    sp.SLOTS = table
    lo = block3.room(slots)[0]; hi = block3.nw(block3.pm_at(lo + 9000))
    secs, e, f = sp.plan(src, lo, hi)
    ldr = sum(((pa.pack_init_l48 if k == 'pm' else pa.pack_init_l32)(a, w) for k, a, w in secs), []) + pa.pack_init_l32(0x200058, list(range(1, 9)))
    return hi - lo - f['spare'], 4 * len(ldr), len(f['code']), len(f['words'])
others = [k for k, _ in block3.FEATURES if k != 'HX_BASSIST']
def sels(slots, e2, e2_nonam):
    block3.ENTRY2['HX_BASSIST'] = e2; block3.ENTRY2_NO_NAM['HX_BASSIST'] = e2_nonam
    return {c for r in range(len(others) + 1) for c in itertools.combinations(others, r) if block3.fits(slots, ['HX_BASSIST', *c])}
off = {s: measure(base, s, 2700) for s in (1, 0)}; on = {s: measure(text, s, 2250) for s in (1, 0)}
for s in (1, 0):
    print('NAM', s, '| off: needs %d words, Entry 2 %d B, %d instr, %d words opened' % off[s], '| on: needs %d, %d B, %d instr, %d opened' % on[s], '| room', pb.ROOM)
for s in (1, 0):
    a = sels(s, off[1][1], off[0][1] - off[1][1]); b = sels(s, on[1][1], on[0][1] - on[1][1])
    print('NAM', s, ': selections with the Bassist: stage off', len(a), ', on', len(b), ', lost with it on', len(a - b), ', gained', len(b - a))
    a2 = {c for c in a if {'HX_IO_METER', 'HX_OVERLOAD_GUARD'} <= set(c)}; b2 = {c for c in b if {'HX_IO_METER', 'HX_OVERLOAD_GUARD'} <= set(c)}
    print('      with the meters and the guard, as the setup page builds: off', len(a2), ', on', len(b2))
