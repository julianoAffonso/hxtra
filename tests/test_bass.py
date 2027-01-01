"""tools/patch_bass.py and tools/block3.py: the Bassist block (HX_BASS_VOICE): the room it takes beside NAM slots and the other DSP
features, what a build says when it does not fit, and its model entry, knobs and primitive. (Its sound is tools/suboct's.)"""
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

import block3
import kit_patch_amp as kit
import patch_amp as pa
import patch_bass as pb
from test_click import blob_words, browser, check_counts, pmap
from test_gate import DEFAULT_E3, ldr_blocks, stock_l6ia, table1

ROOT = Path(__file__).resolve().parent.parent
QUIET = {'log': lambda *a: None}
ALONE = {'HX_BASS_VOICE': '1'}
OWNERS = ALONE | {f: '1' for f in ('HX_FX_GATE', 'HX_GATE_SC', 'HX_IO_METER', 'HX_OVERLOAD_GUARD', 'HX_LOAD_METER')}


# ---- the room (no firmware file needed)

def test_it_fits_beside_one_nam_slot_or_none():
    assert block3.slots(ALONE) == block3.slots(OWNERS) == 1
    for s in (1, 0):
        assert block3.slots(OWNERS | {block3.VAR: str(s)}) == s
        flags, opts = block3.on(OWNERS), block3.options(OWNERS)
        assert block3.bass_short(s, flags, opts) == (0, 0)


@pytest.mark.parametrize('raw', ['2', '3', '7'])
def test_more_nam_slots_are_refused_in_words(raw):
    with pytest.raises(SystemExit, match=f'fits beside one NAM slot or none: HX_NAM_SLOTS=1 or 0, not {raw}'):
        block3.slots(ALONE | {block3.VAR: raw})


def test_with_no_slot_count_it_goes_to_none_when_the_features_need_the_room():
    env = ALONE | {'HX_HOLD_SUSTAIN': '1'}
    assert block3.slots(env) == 0
    with pytest.raises(SystemExit, match=r'lacks .* beside 1 NAM slot and HX_HOLD_SUSTAIN: .* or HX_NAM_SLOTS=0$'):
        block3.slots(env | {block3.VAR: '1'})
    with pytest.raises(SystemExit, match=r'lacks .* beside 0 NAM slots and .*: build with fewer DSP features$'):
        block3.slots(ALONE | {f: '1' for f, _ in block3.FEATURES})


@pytest.mark.parametrize('slots', [1, 0])
def test_the_room_counted_is_the_room_the_packer_needs(slots):
    """To the word: at the count the packer has none to spare, and three words less (one instruction pair) is too little."""
    lo, hi = block3.room(slots)
    need, _ = block3.bass_size(slots)
    roof = lo + need + (hi - lo - need) % 3              # whole pairs under the room's top, as the features leave it
    assert pb.pack.plan(lo, roof)[2]['spare'] == roof - lo - need < 3
    with pytest.raises((AssertionError, SystemExit)):
        pb.pack.plan(lo, roof - 3)


def test_the_features_are_placed_as_without_it():
    """It is packed under them: their addresses do not move for it."""
    env = {**OWNERS, block3.VAR: '1'}
    without = {k: v for k, v in env.items() if k != 'HX_BASS_VOICE'}
    assert block3.on(env) == block3.on(without)
    assert [block3.place(f, env) for f in block3.on(env)] == [block3.place(f, without) for f in block3.on(without)]


# ---- the model, on the stock firmware

@pytest.fixture(scope='module')
def built():
    data = stock_l6ia()
    with pytest.MonkeyPatch.context() as m:
        for k in [k for k in os.environ if k.startswith('HX_') and k != 'HX_STOMP_HXF']:
            m.delenv(k)
        m.setenv('HX_BASS_VOICE', '1')
        m.setenv(block3.VAR, '1')
        m.setenv('HX_REAL_COSTS', '1')
        out = pb.add_bass(data, **QUIET)
    e3 = kit.parse_entry3_full(kit.get_entry_swapped(out, 3))
    return data, out, kit.find_model(e3, pb.NAME)


@pytest.mark.firmware
def test_the_model_and_its_knobs(built):
    _, out, m = built
    assert (m['displayName'], m['meta']['category']) == ('Bassist', 'pitch')
    assert [(q['name'], q['slot'], q['type']) for q in m['params']] == [
        ('Voice', 1, 2), ('Tone', 2, 3), ('Body', 3, 3), ('Range', 4, 3), ('Level', 5, 3), ('On', 6, 1)]
    p = {q['name']: q for q in m['params']}
    assert [p['Voice']['meta'][str(i)] for i in range(len(pb.VOICES))] == list(pb.VOICES)
    assert [kit.f2u(p['Voice'][k]) for k in ('min', 'max', 'default')] == [0, len(pb.VOICES) - 1, 0]
    assert p['On']['meta']['followEnable'] == 'true' and not [q for q in p if q != 'On' and 'followEnable' in p[q]['meta']]


@pytest.mark.firmware
def test_each_knob_reaches_its_pid(built):
    _, out, m = built
    blob = blob_words(out, m['blob_index'])
    pm, nodes, edges, slots = pmap(blob)
    check_counts(pm, nodes, edges)
    writer = {nodes[k][3][1]: k for k in nodes if nodes[k][0] == 1}
    src = {e[1]: e[0] for e in edges}
    assert {pid: src[writer[pid]] for pid in writer} == {pid: slots[slot] for slot, _, pid, *_ in pb.PARAMS}


def test_the_declared_cost_covers_the_heaviest_read_on_the_unit():
    """HXtra + HXpad 1.6 on an HX Stomp, 2027-01-01, command 0x36, I/O Number Off: 19 with no block, 27 with the Bassist playing
    while its Tone moved all the time (measured on Precision). A cost is in hundredths of a percent; one under what was read lets
    a preset in that does not fit."""
    empty, most = 19.0, 27.0
    assert pb.declared({'HX_REAL_COSTS': '1'}) >= round((most - empty) * 100)


def test_without_real_costs_the_bassist_declares_what_1_6_did():
    """Stock's check has one limit for a block added and a preset loading: a preset saved on 1.6 near 9000 would open with no
    blocks were the Bassist counted higher there. Real costs has a load limit of its own (src/m4/real_costs.s)."""
    released_1_6 = 690
    assert pb.declared({}) == released_1_6


@pytest.mark.firmware
def test_entry0_has_its_preset_id_and_cost_and_shows_all_but_on(built):
    data, out, m = built
    assert table1(out)[m['words'][2]] == (pb.PRESET_ID, 800)
    assert pb.PRESET_ID not in {pid for pid, _ in table1(data).values()}
    e0 = kit.get_entry_swapped(out, 0)
    segs = kit._parse_e0_segments(e0)
    A = kit.e0_device(segs)
    rd = lambda va, n: e0[kit._e0_vaddr_to_foff(segs, va, n):kit._e0_vaddr_to_foff(segs, va, n) + n]
    t2, (_, n2) = struct.unpack('<I', rd(A.TAB2_BASE_PTR, 4))[0], kit._decode_thumb_movw(rd(A.TAB2_CNT_INSN, 4))
    assert struct.unpack('<2I', rd(t2 + 44 * (n2 - 1) + 24, 8)) == (pb.SHOWN, len(pb.PARAMS))


@pytest.mark.firmware
def test_the_browser_lists_it_last_in_pitch_synth_mono_as_block_kind_24(built):
    data, out, m = built
    before, after = browser(data), browser(out)
    (mono, items), *rest = before[8]
    assert mono == 'Mono' and after[8] == [(mono, items + [(24, m['words'][2], 'Bassist')]), *rest]
    assert {c: f for c, f in after.items() if c != 8} == {c: f for c, f in before.items() if c != 8}


@pytest.mark.firmware
def test_one_primitive_runs_the_kernel_and_entry3_stays_where_amps_load(built):
    data, out, m = built
    blocks = ldr_blocks(out)
    prims = [w for t, a, w in blocks if t == 4 and len(w) == 8 and w[1:5] == pb.REGISTRY]
    assert len(prims) == 1 and prims[0][6:] == (0x91, 0x0d)
    assert next(w for t, a, w in blocks if t == 5 and a == prims[0][5])       # its entry is the opener's code
    assert len(kit.get_entry_swapped(out, 3)) <= DEFAULT_E3


# ---- a whole build

@pytest.mark.firmware
def test_the_owners_build_with_it(tmp_path):
    """HX_NAM_SLOTS unset, as the features leave one slot: Entry 2's size is block3's count to the byte."""
    stock = os.environ.get('HX_STOMP_HXF')
    if not stock:
        pytest.skip('HX_STOMP_HXF is not set')
    out = tmp_path / 'bass.hxf'
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_')} | OWNERS | {'HX_BUILD_INFO': '1'}
    r = subprocess.run([sys.executable, str(ROOT / 'build.py'), stock, '-o', str(out), '--no-check', '--work', str(tmp_path / 'work')],
                       capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'NAM slots: 1' in r.stdout
    data, _ = kit.load_l6ia_from_any(str(out))
    n = pa.l6ia.parse(data)[2]['payload_len']
    assert n == block3.entry2(1, block3.on(OWNERS), block3.options(OWNERS)) + block3.bass_size(1)[1] <= block3.ENTRY2_MAX


@pytest.mark.firmware
def test_a_build_that_cannot_hold_it_stops_before_any_step(tmp_path):
    stock = os.environ.get('HX_STOMP_HXF')
    if not stock:
        pytest.skip('HX_STOMP_HXF is not set')
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_')} | ALONE | {block3.VAR: '2'}
    r = subprocess.run([sys.executable, str(ROOT / 'build.py'), stock, '-o', str(tmp_path / 'no.hxf'), '--work', str(tmp_path / 'work')],
                       capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode and 'fits beside one NAM slot or none' in r.stderr and '$ ' not in r.stdout
