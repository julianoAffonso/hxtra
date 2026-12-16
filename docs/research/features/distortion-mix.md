# Distortion Mix (HX_DIST_XOVER)

Frequency, Mode and Mix knobs on the mono distortions, with Auto-Gain keeping the block about as loud as its input. Built by `tools/patch_dist.py` (with `tools/patch_teemah.py`'s blob tools) after every step that adds a model and before `tools/patch_comp.py`; `tools/e4_compact.py` runs last in the same builds. HX Stomp only: `build.py` refuses `HX_DIST_XOVER` for the HX Stomp XL, and the feature has no `XL_PORTED`, so the XL's page cache leaves it out. Status tags as in [conventions.md](../conventions.md).

The DSP side is in the system notes, not here:
- [sharc/cores/teemah.md](../sharc/cores/teemah.md): the test builds A to D on Teemah! and Rollouts D2 to D9 (every core and legacy mono distortion, the stock root nested in a new composite, root switches, Minotaur and Xenomorph, Freq's Off end).
- [sharc/model-blobs.md](../sharc/model-blobs.md): parameter maps, nested maps, sub-bindings, and the messages between DSP code and parameter maps that Auto-Gain's switch uses.
- [sharc/mix-laws.md](../sharc/mix-laws.md): the stock Mix and Blend laws the Mix knob was chosen against.
- [sharc/cores/filters.md](../sharc/cores/filters.md): the `0x102` types of the LR4 crossover.

## What a build gets [verified offline: built on next 95b9c82]

- 57 models on 41 new composites beside 2 NAM slots: the 44 core mono distortions and the 17 legacy ones, minus `patch_dist.SKIP` (Kinky Boost, Vital Boost, Regal Bass DI) and minus Xenomorph Fuzz Mono, which NAM A2 Lite takes; with `HX_NAM_SLOTS=0` Xenomorph Fuzz gets the knobs too. Obsidian 7000 gets Frequency and Mode only (`XOVER`); Minotaur is crossed over in place and gets Mix too. Stereo distortions stay stock.
- Each changed model's Static Model Table cost rises by `patch_dist.COST` (100, 1 % of the DSP limit), whatever its knobs are set to.
- Room with every other feature that fits beside 2 NAM slots (all DSP options but Hold Sustain), the knobs before the GR knobs: Entry 3 grows by 24,604 bytes (0xe5508 → 0xeb524) and the image ends at 0xed5ac, 15,172 bytes under the 0xf10f0 known to work (docs/resource-limits.md); Blob 0 503,210 → 517,175 words (68,041 free); Entry 4 13,479,700 bytes of 16,248,832. With Distortion Mix alone, Entry 3 shrinks (0xf0d00 → 0xdd31c): `patch_dist` first moves Entry 3's strings and model table back home (`patch_comp.e3_add_strings(..., home=True)`), which takes back the stock tables the first add-model left dead.
- Entry 2's size is unchanged: the Blob 0 buffer is enlarged in place (`kit_patch_amp.expand_sharc_blob0_buffer`, a no-op after NAM's add-model), so `tools/block3.py`'s Entry 2 budget needs no entry for it.
- Label Color colours the new knobs: `tools/features/label_color.py` reads `HX_DIST_XOVER` and adds each changed model with the slot its new knobs start at (`patch_dist.insert_at`), so the M4 module differs with the box ticked (the page cache keys it by its .inc).
- `tools/hxf_ram.py` sizes the RAM run's write pool to fit (`pool_fit`): `patch_dist` writes Entry 4 without gaps, which moves every blob, so the overlay is larger than other builds'.

## Presets [hypothesis unless tagged]

- A preset saved on stock firmware or without the box opens on a build with it: the model has more parameters than the preset stores, and the new knobs start at their defaults (Frequency Off, Full, Mix 100 %), which sound as the stock block.
- [verified on unit, in the build this port comes from, 2026-12-02] A preset that stores a different number of a model's parameters than the model has, more of them than it knows, is dropped whole by the HX Stomp: presets saved with an earlier four-knob version of the feature did not load on the three-knob one. So a preset saved with a changed distortion likely opens with no blocks on a build without the box and on stock firmware, as one with a Noise Gate's Input Sidechain does (README, Known issues). Not checked yet.
- HX Edit doesn't show the new knobs and its exports drop them: it has its own list of each model's knobs.

## History

- Ported from the HXtra fork that built it (its branch `bass`, based on next 33e40e1), onto next 95b9c82. Taken as is: `patch_dist.py`, `patch_teemah.py`, `e4_compact.py`, `space_report.py`, `hx_xover_resp.py` (the unit measurement over USB), the tests and the DSP notes. Left out: the fork's `e2_compact.py` step and its unconditional `e4_compact.py` step, which changed every build's image; here `e4_compact.py` runs only in `HX_DIST_XOVER` builds, so no other build's MD5 moves.
- Fork's unit runs [verified on unit there, not yet on this branch]: from RAM, Mix 100 % has the stock block's latency and Mix 0 % equals the dry input; a listening test of Auto-Gain, the Mix curve and the comb filtering at in-between Mix values passed (2026-12-02).
