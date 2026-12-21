"""tools/frame_words.py: the frame words HXtra's DSP code writes for its M4 code. No word is claimed twice, and every source
writes or reads the words on its line."""
import re
from pathlib import Path

import pytest

import frame_words as fw
import patch_iometer
import patch_overload
from features import io_meter

ROOT = Path(__file__).resolve().parent.parent
SHARC, M4 = ROOT / 'src' / 'sharc', ROOT / 'src' / 'm4'


def equ(path, name):
    """The value of `.equ name, value` in a source."""
    m = re.search(rf'^\.equ\s+{name},\s*(\w+)', path.read_text(), re.M)
    assert m, f'{path.name}: no .equ {name}'
    return int(m.group(1), 0)


def test_no_word_is_claimed_twice():
    taken = fw.claims()
    assert len(taken) == sum(count for _, count, *_ in fw.WORDS)
    assert set(taken) == {200, 216, 217, 218, 219, 220, 221, 222, 223, 224, 240, 241, 242, 243, 244, 249, 250, 251, 252}


def test_an_overlap_is_refused():
    """As the load meter's 251 was the GR meter's Release coefficient's."""
    with pytest.raises(SystemExit, match='frame word 251 is claimed by gr and by dsp_meter'):
        fw.claims(tuple(w for w in fw.WORDS if w[2] != 'dsp_meter') + ((251, 1, 'dsp_meter', 'overload_guard.asm', 'the load'),))
    with pytest.raises(SystemExit, match='frame word 224 is claimed by io_meter and by new'):
        fw.claims(fw.WORDS + ((224, 2, 'new', 'new.asm', ''),))


@pytest.mark.parametrize('word, why', [(253, 'never reached'), (255, 'trailer'), (254, 'frame search'), (1, 'header'), (0, 'magic')])
def test_a_word_that_is_not_free_is_refused(word, why):
    with pytest.raises(SystemExit, match=why):
        fw.claims(fw.WORDS + ((word, 1, 'new', 'new.asm', ''),))


def test_a_word_outside_the_tail_is_refused():
    with pytest.raises(SystemExit, match='outside the tail'):
        fw.claims(fw.WORDS + ((70, 1, 'new', 'new.asm', ''),))
    with pytest.raises(SystemExit, match='outside the tail'):
        fw.claims(fw.WORDS + ((256, 1, 'new', 'new.asm', ''),))


def test_the_gr_meter_writes_and_reads_its_words():
    asm = (SHARC / 'gr.asm').read_text()
    start = asm.index('    R6 = 0x600DF00D;')
    wrote = sorted(int(w) for w in re.findall(r'DM\((\d+), I4\) = R\d+;', asm[start: asm.index('RTS', start)]))
    assert wrote == fw.written_by('gr.asm') == fw.of('gr') == [200, 216, 217, 218, 250, 251]
    m4 = (M4 / 'gr.s').read_text()
    for offset, word in ((800, 200), (864, 216), (868, 217), (872, 218), (1000, 250), (1004, 251)):
        assert offset == 4 * word and re.search(rf'\[r7, #{offset}\]\s+@ (the DSP\'s marker|word {word}:)', m4), word


def test_the_io_meters_write_and_read_their_words():
    assert list(patch_iometer.WORDS) == fw.of('io_meter') == fw.written_by('io_meter.asm')
    assert io_meter.WORD == fw.of('io_meter')[0] and io_meter.WORDS == len(fw.of('io_meter'))
    asm = (SHARC / 'io_meter.asm').read_text()
    assert equ(SHARC / 'io_meter.asm', 'FIRST') == 219
    assert sorted(int(w) for w in re.findall(r'DM\((\d+), I4\) = R\d+;', asm)) == fw.of('io_meter')


def test_the_overload_guard_and_the_load_meter_write_and_read_their_words():
    asm = SHARC / 'overload_guard.asm'
    assert [equ(asm, 'LWORD'), equ(asm, 'WORD')] == fw.written_by('overload_guard.asm') == [249, 252]
    assert [equ(asm, 'WORD')] == fw.of('overload_guard') == [patch_overload.WORD] == [equ(M4 / 'overload_guard.s', 'WORD')]
    assert [equ(asm, 'LWORD')] == fw.of('dsp_meter') == [equ(M4 / 'dsp_meter.s', 'LOAD_WORD')]


def test_the_probe_writes_and_reads_its_words():
    asm = SHARC / 'dsp_probe.asm'
    assert [equ(asm, n) for n in ('WORD', 'WORD1', 'WORD2', 'WORD3', 'WORD4')] == fw.of('dsp_probe') == fw.written_by('dsp_probe.asm')
    assert equ(M4 / 'dsp_probe.s', 'WORD') == fw.of('dsp_probe')[0]


def test_no_other_dsp_source_writes_a_frame():
    """A source that names the send buffers or the frames' magic has a line in the table."""
    named = {p.name for p in SHARC.glob('*.asm') if re.search(r'0xc4cc5|FACEF00D', p.read_text())}
    assert named == {src for _, _, _, src, _ in fw.WORDS}


def test_the_notes_name_the_words():
    link = (ROOT / 'docs' / 'research' / 'm4' / 'dsp-link.md').read_text()
    assert 'tools/frame_words.py' in link
    for first, count, *_ in fw.WORDS:
        assert str(first) in link, first
    assert fw.free()[:3] == [201, 202, 203] and 248 in fw.free()
