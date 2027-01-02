"""More snapshots and stock's pending bypass toggles: the order of D, the DSP model's lock, and the controllers' lock (CT).

An EXP on/off assignment driven back leaves its toggle pending (the controllers' lists 10..19), and the listener 0x28d9480c runs
it: CT, then D for the block. Everything else takes D first: the controller setter, and select. A task that holds D and wants CT
while that listener runs deadlocks with it (seen on a unit with a diagnostic screen, 01/01/2027: a save, whose flips select under D).
Here the stock code and the built image run in unicorn as black boxes, with the ROM's mutex as two tasks share it."""
import struct

import pytest

pytest.importorskip('unicorn', reason='no unicorn (pip install unicorn)')
from unicorn import UC_HOOK_CODE, arm_const as A, Uc  # noqa: E402

import m4emu  # noqa: E402
import patch_amp as pa  # noqa: E402
from firmware import built_e0, reader, stock_e0  # noqa: E402

pytestmark = pytest.mark.firmware

LIT = 0x28d96d74                    # the listener's pointer, as the boot registers it
SETTER, EXP_CHECK = 0x28dde408, 0x28ddeb60          # stock's drive of a controller, and select's read of a block's under D
CTRLS, CT, MODEL = 0x28125d30, 0x28125d34, 0x28460000
D = MODEL + 8
LOCK, UNLOCK, DSP_LOCK, DSP_UNLOCK = 0x28e24c00, 0x28e24bb0, 0x28e07844, 0x28e0785c
EVENT, BLOCK = 0x28470000, 3
STACKS = {'key': m4emu.STACK_TOP, 'save': m4emu.STACK_TOP - 0x8000}
SAVE = 0x28ef0000                   # a save as the screen showed it: D from above, then select's read of the block's controller


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


class Unit:
    """The image in unicorn with a task per name: the mutexes are recursive with an owner, and a task that would wait stops."""

    def __init__(self, e0):
        uc = Uc(m4emu.unicorn.UC_ARCH_ARM, m4emu.unicorn.UC_MODE_THUMB | m4emu.unicorn.UC_MODE_MCLASS)
        uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_M4)
        for base, size in (m4emu.RAM, m4emu.ROM):
            uc.mem_map(base, size)
        uc.mem_map(0, 0x10000)
        for _, poff, slen, dst, _ in pa._parse_e0_segments(e0):
            if m4emu.RAM[0] <= dst < sum(m4emu.RAM):
                uc.mem_write(dst, e0[poff:poff + slen])
        uc.reg_write(A.UC_ARM_REG_C1_C0_2, 0xf << 20)
        uc.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
        self.uc, self.owner, self.log, self.task, self.waits, self.parked = uc, {}, [], None, {}, {}
        self.stop_before = None
        # only the ROM's mutex is stood in for: stock's DSP lock and unlock run, and take the mutex their argument names
        for fn, f in ((LOCK, lambda: self._lock(self.reg('r0'))), (UNLOCK, lambda: self._unlock(self.reg('r0')))):
            uc.hook_add(UC_HOOK_CODE, lambda uc, a, s, f: f(), f, begin=fn, end=fn)
        uc.hook_add(UC_HOOK_CODE, lambda uc, a, s, d: self._return(0), begin=0x10000000, end=0x1000ffff)
        self.u32(0x28449e78, MODEL)
        self.u32(0x2843ebb8, 2)
        self.u32(MODEL + 0x10, 2)
        code = struct.pack('<2H', 0xb510, 0x2000) + _bl(SAVE + 4, DSP_LOCK) + _mov32(SAVE + 8, 0, CTRLS) + struct.pack('<H', 0x2103) \
            + _bl(SAVE + 18, EXP_CHECK) + struct.pack('<H', 0x2000) + _bl(SAVE + 24, DSP_UNLOCK) + struct.pack('<H', 0xbd10)
        uc.mem_write(SAVE, code)

    def reg(self, n, value=None):
        r = getattr(A, f'UC_ARM_REG_{n.upper()}')
        if value is None:
            return self.uc.reg_read(r)
        self.uc.reg_write(r, value & 0xffffffff)

    def u32(self, va, value=None):
        if value is None:
            return struct.unpack('<I', self.uc.mem_read(va, 4))[0]
        self.uc.mem_write(va, struct.pack('<I', value))

    def _return(self, r0):
        self.reg('r0', r0)
        self.reg('pc', self.reg('lr'))

    def _lock(self, mutex):
        if mutex == self.stop_before:                       # not taken: the task is put aside just before
            self.stop_before = None
            self.uc.emu_stop()
            return
        owner, n = self.owner.get(mutex, (None, 0))
        if owner not in (None, self.task):
            self.waits[self.task] = mutex
            self.uc.emu_stop()
            return
        self.owner[mutex] = (self.task, n + 1)
        self.log.append((self.task, 'lock', mutex))
        self._return(1)

    def _unlock(self, mutex):
        owner, n = self.owner.get(mutex, (None, 0))
        assert owner in (None, self.task), f'{self.task} lets go a lock of {owner}'
        if owner:                   # the setter lets CT go once more than this counted; of a free mutex it changes nothing here
            self.owner[mutex] = (owner, n - 1) if n > 1 else (None, 0)
        self._return(1)

    def run(self, task, fn=None, args=(), until=None):
        """Starts fn in task, or resumes it; True when it returned, False when it waits or is about to take the mutex until."""
        self.task = task
        if fn is None:
            self.uc.context_restore(self.parked.pop(task))
            fn = self.reg('pc')
            self.waits.pop(task, None)
        else:
            for i, a in enumerate(args):
                self.reg(f'r{i}', a)
            self.reg('sp', STACKS[task])
            self.reg('lr', m4emu.RETURN | 1)
        self.stop_before = until
        self.uc.emu_start(fn | 1, m4emu.RETURN, count=m4emu.STEPS)
        if self.reg('pc') == m4emu.RETURN:
            return True
        self.parked[task] = self.uc.context_save()
        return False

    def assignment(self):
        """The controllers' lists, empty, and an on/off of block 3 on EXP 1."""
        for c in range(24):
            head = CTRLS + 0xc + 8 * c
            self.u32(head, head)
            self.u32(head + 4, head)
        for i in range(64):
            self.uc.mem_write(CTRLS + 0xac + 0x48 * i + 0x44, b'\x40')
        node, head = CTRLS + 0xac, CTRLS + 0xc + 8
        for off, v in ((0, head), (4, head), (0x10, 1), (0x2c, BLOCK)):
            self.u32(node + off, v)
        self.uc.mem_write(node + 0x28, b'\x02')
        self.uc.mem_write(node + 0x44, b'\x00')
        self.u32(head, node)
        self.u32(head + 4, node)

    def pending(self):
        return [c for c in range(10, 20) if self.u32(CTRLS + 0xc + 8 * c) != CTRLS + 0xc + 8 * c]

    def drive(self, task, x):
        return self.run(task, SETTER, (CTRLS, 1, 0, f32(x)))

    def listener(self):
        return self.u32(LIT) & ~1


def _mov32(_, rd, value):
    out = b''
    for op, v in ((0xf240, value & 0xffff), (0xf2c0, value >> 16)):         # movw, movt
        out += struct.pack('<2H', op | (v >> 11 & 1) << 10 | v >> 12, (v >> 8 & 7) << 12 | rd << 8 | v & 0xff)
    return out


def _bl(site, target):
    off = target - (site + 4)
    s = (off >> 24) & 1
    j1, j2 = (~((off >> 23) ^ s)) & 1, (~((off >> 22) ^ s)) & 1
    return struct.pack('<2H', 0xf000 | s << 10 | (off >> 12) & 0x3ff, 0xd000 | j1 << 13 | j2 << 11 | (off >> 1) & 0x7ff)


@pytest.fixture(scope='module', params=['stock', 'built'])
def image(request):
    return request.param, stock_e0() if request.param == 'stock' else built_e0({'HX_MORE_SNAPSHOTS': '1'})


def toggle_pending(e0):
    u = Unit(e0)
    u.assignment()
    assert u.drive('key', 1.0) and u.drive('key', 0.0)
    assert u.pending() == [11], 'driven back, the on/off waits in list 11'
    u.log.clear()
    return u


def two_tasks(u, other, args):
    """The other task up to where it holds D and is about to take CT; then the listener; then each as it can. -> who still waits."""
    assert not u.run('save', other, args, until=CT), 'put aside with D its own, about to take CT'
    assert u.owner.get(D, (None,))[0] == 'save' and u.owner.get(CT, (None,))[0] is None
    done = {'key': u.run('key', u.listener(), (EVENT, EVENT))}
    done['save'] = u.run('save')
    if not done['key']:
        done['key'] = u.owner.get(u.waits['key'], (None,))[0] in (None, 'key') and u.run('key')
    return {t: u.waits[t] for t, ok in done.items() if not ok}


@pytest.mark.parametrize('other, args', [(SAVE, ()), (SETTER, (CTRLS, 1, 0, f32(1.0)))], ids=['a save', 'a drive'])
def test_a_task_under_d_and_a_pending_toggle(image, other, args):
    kind, e0 = image
    u = toggle_pending(e0)
    waiting = two_tasks(u, other, args)
    if kind == 'stock':
        assert waiting == {'key': D, 'save': CT}, 'each holds what the other waits for'
    else:
        assert waiting == {}
        assert all(owner is None for owner, _ in u.owner.values())
        assert u.pending() in ([], [11]) and (u.pending() == [] or other == SETTER), 'the toggle was run'


def test_alone_the_listener_runs_the_toggle(image):
    _, e0 = image
    u = toggle_pending(e0)
    assert u.run('key', u.listener(), (EVENT, EVENT))
    assert u.pending() == [] and (('key', 'lock', D) in u.log) and all(owner is None for owner, _ in u.owner.values())


def test_nothing_pending_takes_no_lock(image):
    _, e0 = image
    u = Unit(e0)
    u.assignment()
    assert u.run('key', u.listener(), (EVENT, EVENT)) and u.log == []


def test_the_built_listener_takes_d_before_the_controllers_lock(image):
    kind, e0 = image
    u = toggle_pending(e0)
    assert u.run('key', u.listener(), (EVENT, EVENT))
    first = next(m for _, _, m in u.log if m in (D, CT))
    assert first == (CT if kind == 'stock' else D)
