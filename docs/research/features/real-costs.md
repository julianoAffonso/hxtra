# Real costs (`HX_REAL_COSTS=1`, `tools/features/real_costs.py`, `tools/model_loads.csv`) [verified on unit from RAM, 2026-12-20; HX Stomp only; not on the setup page]

The DSP budget counts what each model takes of the DSP on a unit. Status tags as in [conventions.md](../conventions.md); how the M4 counts is in [m4/dsp-cost.md](../m4/dsp-cost.md).

Stock admits a block while `1500 + the blocks' Static Model Table costs <= 9000`, hundredths of a per cent. With `HX_REAL_COSTS=1`:

- each measured model's cost is its measured load (`tools/model_loads.csv`), written only while the model's row still holds the stock cost its measure names (`priced`). A model another step put on a stock preset ID keeps its own cost, and the build says so: NAM A2 Lite takes preset ID 555, Xenomorph Fuzz Mono's (`build.py` `NAM_EQ`), and keeps its 2275 (`[=] real costs: model 555 costs 2275, not the stock 1000 ...` if that measure were trusted; today it is under `TRUST` and not applied at all). The DSP steps that add to a row (the FX Loop gate, Gate Sidechain) run after `patch_menu.py`, on the measured cost [verified offline: `tests/test_real_costs.py`, `tests/test_block3.py` `owners_table`, in the owner's build];
- the fixed part is 1900 (`movw r3, #1500` at `0x28dfa330` and `addw r3, r3, #1500` at `0x28dfa334`, in the preset total `0x28dfa31c`): `EMPTY` 1800, the empty preset's measured load, plus `SPREAD` 100, plus `FIXED`'s addition for each feature the build has that loads every preset (below);
- the limit is 9500 (`movw r0, #9000` at `0x28e01e88`, the limit check);
- the DSP meter's `used/75` becomes `used/76` (`DSP_BUDGET` in `dsp_meter.inc`): the limit less the fixed part, in whole per cent (`real_costs.of`).

A model measured at rest under 0.7 of its stock cost keeps the stock cost (`TRUST`): its load may follow its input, which the sweeps did not play (the Poly pitch models read 3 to 5% for a declared 36 to 40%).

## The measure

`tools/qa/load_sweep.py` (branch `load-probe`: a measuring build whose audio task's wait sums the task's busy cycles) writes one block into an otherwise empty preset and reads the audio task's busy share of the DSP's cycles over 1 s, less the empty preset's (15.83%). Two sweeps, at rest:

- 269 models through the factory block that holds them (`hx_ctl.set_model`);
- 480 more, which no factory preset holds, built from the model's own knob list (Entry 3: types and defaults) with the kind tried by family (an amp or preamp 17; an effect 1; a cab from a factory cab block with the model swapped, kinds 15 and 31). 42 were not placed (the loopers, sends and returns, the IR blocks, 24 `WithPan` cabs).

`tools/qa/model_loads.py` makes the file from the two. 36 of the first sweep's models went in through a factory block with a second model, which the unit charges too (an amp with its cab, kinds 18 and 33; a dual cab, 16 and 32): the second's own load comes off (a dual cab with itself: half). Before that correction those amps read 5 to 7% over their declared cost; after it, within 1%.

748 models, 706 trusted: 538 take less than they declare and 164 more; in all 7,396 against 7,813 declared. The largest under-declared: Preamp Brit 2203 (19.5 declared, 26.9), Preamp Mandarin Rocker (13.4, 18.3), the two spring reverbs (13.4, 17.6), Preamp Brit Plexi Nrm (13.2, 16.9), the two stereo wahs (3.0, 5.9).

The loads add up [verified on unit]: presets of 4 to 8 measured blocks, the audio task's busy share against the sum of the single measures: 62.3 against 62.2, 66.0 against 66.1, 71.8 against 71.5. A 220 Hz sine at −12 dBFS into the Input block changes none of them by more than 0.3.

## The fixed part and the limit

The empty preset's real load is 18% (the stock load word `DM(0xc2fd5)`, 100 less the idle task's share: the audio task's 16% and the other tasks' 2). On full presets the load word read 0.2 under to 1.7 over `18 + the measures` on the measuring build (six presets of 88 to 94%), and the screen's whole per cent 0.3 to 2.3 over on a build with this feature (four presets of 89 to 94%). So the fixed part is 19. With 9 to 16 blocks (More Blocks, below) the corner read up to 2.7 over that sum, so the limit is 95: the most a preset at the limit was seen to take is then under 98.

What that changes, by a simulation over the trusted models (2 to 8 blocks drawn at random, at most 2 amp-class, real load as `18 + the measures`):

| presets within 3% of the limit | real load: median | 95% | 99% | most |
|---|---|---|---|---|
| stock (declared total 87..90) | 86.9 | 91.7 | 94.7 | 99.6 |
| stock costs, limit 93 | 89.8 | 94.0 | 97.5 | 100.8 |
| stock costs, limit 95 | 92.1 | 96.6 | 99.5 | 104.9 |
| real costs (19 + measures 92..95) | 92.4 | 93.8 | 94.0 | 94.0 |

A stock preset at its limit runs anywhere from about 80% to 100% of the DSP; with real costs it runs at 91 to 94 by that sum (up to 2.7% more on the unit, as above), about 5% of the DSP more for the middle preset, and none past 100.

On the unit (`HX_REAL_COSTS` with the overload guard, the DSP meter and its real-load total, RAM run): ten presets written to the edit buffer by their predicted load. Four of 92.7 to 93.7% (stock totals 92.3 to 93.5, which stock refuses) were kept and read 94 to 95% in the corner; four of 96.5 to 98.0% were refused; two of 88.6 and 89.5% were kept (91% in the corner for the second).

## Measuring the fixed part again [the tools verified offline; the numbers are a unit's to give]

The fixed part is counted in every preset, so each 1% it is over the truth is 1% of the DSP no block may use. It was measured (18%, so `EMPTY` 1800) on a build without the I/O meters, in whole per cent.

- **What `FIXED` is for**: a feature that runs in every block whatever the preset holds. `FIXED = {'io_meter': 0}`: with I/O Number Off the meters take the peaks and three wrappers, counted under 0.3% [counted, not measured], so 0 until a unit says otherwise. The K filter (about 0.9%, [io-meters.md](io-meters.md)) is not counted here: it belongs to I/O Number being on.
- **On the unit**, with the build to be used (`HX_EDITOR_EXTRAS=1 HX_DSP_METER=1 HX_LOAD_METER=1 HX_OVERLOAD_GUARD=1` among its flags), run from RAM ([RAM_RUN.md](../../../RAM_RUN.md)):
  1. load a preset with no block (an empty one: the Input and Output only), I/O Number Off, I/O Meters as it will be used, no signal;
  2. close HX Edit and run `python3 tools/hx_load.py 20`. It polls command `0x36` ten times a second and means the loads (key 2) of the polls whose reading count (key 6) moved, and prints `load 18.00% (...)   as an empty preset: HX_REAL_EMPTY=1800`;
  3. the corner of the Edit view shows the same number, whole.
- **Where the number goes**: build again with `HX_REAL_EMPTY=<that number>` (hundredths, 1000..3000) beside `HX_REAL_COSTS=1`: the fixed part becomes that plus `SPREAD`, with no `FIXED` on top (it was measured on the very build), in the two instructions above and in the meter's `used/N`. To keep it, write it into `EMPTY` in `tools/features/real_costs.py` (and, measured with and without `HX_IO_METER=1`, the difference into `FIXED['io_meter']`).
- **What can come off**: `SPREAD` (100) is how far full presets read over `EMPTY` + their blocks' measures, 0.2 under to 1.7 over on six presets. It is not measured by the empty preset. Lowering it lets a preset in whose real load may pass the limit by as much; the limit (95) keeps 5% under 100, and with 9 to 16 blocks the corner read up to 2.7 over the sum.
- The load the DSP sends is a whole per cent, so one reading is good to 1%: the mean over 20 s tells more only if the reading flickers between two values [hypothesis].

## With More Blocks [verified on unit from RAM, 2026-12-21, limit 9600 then]

Presets of 9 to 16 different measured models on both rows (`HX_MORE_BLOCKS=1` beside this feature, the guard and the real-load meter), written to the edit buffer and read back:

| blocks | by the sum (19 + measures) | the corner |
|---|---|---|
| 9 | 57.3 | 60% |
| 12 | 75.5 | 77% |
| 14 | 82.4 | 85% |
| 16 | 80.4 | 82% parallel, 80% serial |

Every preset of 9, 10, 12, 13, 14, 15 and 16 blocks read back with its models in place (two more of 16 too). One of 16 was refused, rightly: it held the Feedbacker, measured at 4.9% at rest and so kept at its stock 22%, which made the unit's count 106.7%. A 16-block preset saved on the unit came back the same after each of 8 rounds of three preset selects, and went serial and back to parallel on the Output's Lower Knob with its 16 blocks.

## Not done

- With signal only a sine was played; a model whose load follows its input and reads over 0.7 of its cost at rest is counted at rest.
- The 42 models not placed and the 75 no browser list holds keep their stock cost. The HX Stomp XL has no measures.
- Some presets of the first tries were dropped by the unit for a reason not found (several held `Dynamic Room`, or two cab blocks): they are not in the numbers above.
- A preset saved on a stock unit near its limit may count over 9500 here; what the unit does on loading one was not tried. None of the 126 presets of the unit these runs were made on does: the largest counts 92.6% (89.3% by stock's costs).
