"""Edit Keep: the knobs HXtra adds to stock models (the FX Loop gate's, the Noise Gate's Input SC) keep their values when HX Edit
writes the whole preset. HX Edit does that when a drag makes another block change places, from its own copy, which has only its own
model list's knobs, and the unit then leaves the added ones at their defaults (issue #447). src/m4/edit_keep.s notes each block's
first list of values before that write rebuilds the preset and puts the missing ones into the block's record as it is applied
(docs/research/features/edit-keep.md). HX_EDIT_KEEP for build.py; HX Stomp only; not on the web page yet."""

FLAG = 'HX_EDIT_KEEP'
STOMP_ONLY = True
MENU = False
WEB = False
MODULE = 'src/m4/edit_keep.s'

REBUILD_CALL, REBUILD = 0x28df03bc, 0x28df2038      # in 0x28df03a8 (editor command 0x15's parse): its call of the rebuild
APPLY, APPLY_STOCK = 0x28e0cc80, bytes.fromhex('2de9f04f')      # (model, &{kind, path}, record); push.w {r4-r11, lr}
# The firmware functions src/m4/edit_keep.s calls, by their first bytes
CALLED = ((0x28e0fe94, 'f0b5 0646 97b0', "a block's info by its position"),         # push {r4-r7, lr}; mov r6, r0; sub sp, #0x5c
          (0x28e11338, None, "a block's parameter by its position and index"),
          (0x28d92a98, None, "the block model's context"))


def apply(p):
    for va, stock, what in CALLED:
        if stock:
            p.expect(va, bytes.fromhex(stock), what)
    m = p.module(MODULE)
    p.chain_bl(REBUILD_CALL, REBUILD, before=m['ek_arm'], after=m['ek_disarm'])
    p.chain_entry(APPLY, APPLY_STOCK, before=m['ek_apply'])
