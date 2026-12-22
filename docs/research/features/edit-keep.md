# Edit Keep (`HX_EDIT_KEEP=1`, `tools/features/edit_keep.py`, `src/m4/edit_keep.s`) [verified on unit from RAM, 2026-12-21; HX Stomp only; not on the setup page]

The knobs HXtra adds to stock models keep their values when HX Edit writes the whole preset (issue #447). Status tags as in [conventions.md](../conventions.md).

## What is lost, and where

- HX Edit 3.82 writes the edit buffer whole (editor command `0x15`) when a drag makes another block change places; a drag to a free slot is a move, `0x2b` ([m4/usb-editor.md](../m4/usb-editor.md)). The preset it sends is its own copy, in which a block has only the knobs HX Edit's model list gives it: FX Loop L comes as Send, Return, Mix and Trails, the Noise Gate as Threshold, Decay and Level.
- `0x28e0cc80(model, &{kind, path}, record)` applies one block's record ([m4/presets.md](../m4/presets.md)). An effect's record (type 6, the branch at `0x28e0cec8`) [verified offline, disassembly]: the model's preset ID a u32 at `+6`, the values' count at `+0x10` (the preset's key 2), the first list's count at `+0x11` (key 3), and the values from `+0x12`, 5 bytes each, `{u8 type, u32 value}`. Its loop (`0x28e0cf7e`..`0x28e0cfc2`) sends value i as index i of the first list while i is under the first list's count, and as index i less that count of the second list after it (`0x28e08454`, with the request `{-2, index, u8 list}`). Nothing is sent for an index the record does not have: the block keeps the default it was made with.
- The added knobs sit at the end of the first list: FX Loop L's values are Send, Return, Mix, Gate, Thresh, Decay, then Trails in the second list (counts 7 and 6; HX Edit's 4 and 3); the Noise Gate's are Threshold, Decay, Level, Input SC (4 and 4; HX Edit's 3 and 3).

## The fix

- `ek_arm`, before `0x15`'s rebuild of the preset (the call of `0x28df2038` at `0x28df03bc`, in the parse `0x28df03a8`): for each block position of the two rows (1..8 and 11..18) it notes the model's preset ID (`0x28e0fe94`, at info `+1`) and the first list's values, read one by one with `0x28e11338` (the read the MIDI block uses): as many as the block's info counts at `+0x1c`, the count a preset holds as the first list's (its key 3), and fewer if a read fails. `ek_disarm` after that call.
- `ek_apply`, before `0x28e0cc80`, while armed: a type-6 record whose first list is shorter than the one noted for the same model gets the noted values from its own count on put in, its second list moved up, and both counts raised, so the stock loop sends them as it sends the rest.
- Each noted block serves one record: first the one whose values equal the record's as far as the record's first list goes (a block that only changed places), or else the first of the model not used yet.

On the unit (`HX_EDIT_KEEP=1 HX_FX_GATE=1 HX_GATE_SC=1`, with `HX_EDIT_LOG=1` to see the commands; the edit buffer read with `hx_ctl.py` after HX Edit was closed):

| edit buffer | drag in HX Edit | sent | after |
|---|---|---|---|
| FX Loop L (Gate On, −37 dB, 300 ms), Noise Gate (Input SC On) | FX Loop L past the Noise Gate | `0x15` | every value kept (without Edit Keep: Gate Off, −48 dB, 100 ms, Input SC Off) |
| Noise Gate (−41 dB, SC On), Noise Gate (−20 dB, SC Off), FX Loop L (Gate On) | the first Noise Gate past the second | `0x15` | the two gates in the new order, each with its own Input SC; the FX Loop's gate kept |

## The read does not tell where the first list ends [verified on unit from RAM, 2026-12-22]

- Until 2026-12-22 `ek_arm` read values until a read failed. On some blocks the read of the index right after the first list gives a value: models 86 and 332 gave 13 for a first list of 12, 394 gave 16 for 15, 80, 92 and 76 one more than their 6, 7 and 8 (each with Trails as a second list), and 172 and 167 gave 10 and 15 for 9 and 14 (no second list). All 14 cases were blocks whose info shows two values fewer than it saves (`+0x14` against `+0x1c`: the delays and modulations with a note value and a sync switch), 13 of them with the switch on; 54 other such blocks with it on were read exactly. Which block gives the extra value depends on what the unit held before, not on the preset alone: the same preset gave it in one order of loads and not in another. Why the read gives it was not followed in the disassembly.
- A note one value longer than the list made the block's own, whole record look short. `ek_apply` put the extra value in and raised both counts, the loader refused the record, and the unit was left with an empty preset under the old name. The reply to `0x15` is the same as for a write that went well (status 1, then the completion on the notify stream).
- Seen as: a preset of the unit read from the edit buffer and written back to it (`0x15`) came back empty. Eight of 126 presets in one order of loads on the owner's build; none on stock 3.80 and none on the same build without `HX_EDIT_KEEP`, each run from RAM. A diagnostic build that sent what was noted and what each apply did showed the note of 13 against a record of 12 of 13 and the values put in, in every emptied preset, and in none that was kept; run over presets 0 to 51 in the first run's order it emptied the same eight.
- The info `0x28e0fe94` fills has the count at `+0x1c` ([di-blend.md](di-blend.md): shown at `+0x14`, saved at `+0x1c`). It was the document's key 3 in each of 496 blocks read on the unit (four runs), the FX Loop with its gate (6) and the Noise Gate with Input SC (4) among them, so the note now ends there.

## Limits and what is open

- A whole preset from HX Edit that is not the edit buffer's own (a `.hlx` file imported, a preset pasted) takes the added knobs of the edit buffer's blocks of the same models. Loading a preset of the unit from HX Edit is `0x14`, not `0x15`, and is not touched.
- A knob a feature adds elsewhere than at the end of the first list would be put in at the wrong index. Checked for the FX Loop gate and Input Sidechain only.
- Whether the DSP takes the values was not listened to: the stock loop sends them like any other, and they read back from the block.
- The HX Stomp XL is not looked up.
- The loader applies a block of the second row twice (seen in the diagnostic build's log: the second apply finds its note used). Whether a second-row block then keeps its added knobs when HX Edit writes the preset was not tried.
- A note often does not equal its own block's record value for value (the second pass serves it): the read and the record do not write every value the same way. Two blocks of one model that trade places are told apart only where they do.

- **The stock functions it calls** are written once, in `tools/features/edit_keep.py` `CALLED`, which gives `edit_keep.s` their addresses as `keep.inc` and asserts each one's first bytes before the build writes anything: the block model's context `0x28d92a98` (`7cf0 74b8`, a `b.w 0x28e0eb84`), the block's info `0x28e0fe94`, the parameter read `0x28e11338` (`2de9 f043 85b0`) and the ROM's memset through its veneer `0x28e24b78` (`5ff8 00f0 2913 0010`) [verified offline against the stock file, `tests/test_edit_keep.py`]. Until 2026-12-21 the module had its own copy of the addresses, and two of the four had no bytes to check.
