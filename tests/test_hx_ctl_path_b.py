"""set-model keeps path B's split, join and preset[0][21] in step with its blocks (issue #525). The rules are the ones
muetze-online measured on an HX Stomp and wrote for pull request #534."""
import pytest

import hx_ctl as h


def preset():
    grid = [{19: h.EMPTY_TYPE, 20: None} for _ in range(20)]
    grid[10] = {19: 2, 20: {14: {5: 0}, 15: {8: 257, 13: 0}, 18: False}}
    grid[19] = {19: 3, 20: {16: {6: 0}, 17: {8: 151, 13: 0}, 18: False}}
    return {0: {21: 16, 22: grid}}


def ends(sec):
    grid = sec[0][22]
    return tuple((grid[i][20][18], grid[i][20][part][13]) for i, part in ((10, 15), (19, 17)))


def put(sec, path, pos, **kw):
    h.set_model(sec, path, pos, 200, kind=1, params=[0.5], **kw)


def test_the_first_block_on_path_b_brings_split_and_join_and_the_last_takes_them():
    sec = preset()
    put(sec, 1, 2)
    assert sec[0][21] == 17 and ends(sec) == ((True, 3), (True, 9))
    put(sec, 0, 1)
    assert sec[0][21] == 17 and ends(sec) == ((True, 3), (True, 9))
    put(sec, 0, 1, clear_path_b=True)
    assert sec[0][21] == 16 and ends(sec) == ((False, 0), (False, 0))


@pytest.mark.parametrize("pos, split, join", ((0, 1, 5), (3, 3, 5), (6, 3, 8)))
def test_split_and_join_make_way_for_a_block_outside_them(pos, split, join):
    sec = preset()
    put(sec, 1, 2)
    sec[0][22][19][20][17][13] = 5
    put(sec, 1, pos)
    assert ends(sec) == ((True, split), (True, join))


@pytest.mark.parametrize("routing", (0x12, 0x13, 0x24))
def test_a_split_or_join_down_and_the_more_blocks_flag_stay(routing):
    """Low nibble: stock's routing, 2..4 a split or join down. High nibble: More Blocks' serial or tail flag."""
    sec = preset()
    put(sec, 1, 2)
    sec[0][21] = routing
    put(sec, 0, 1)
    assert sec[0][21] == routing
    put(sec, 0, 1, clear_path_b=True)
    assert sec[0][21] == routing & 0xf0
