# Real costs (`HX_REAL_COSTS=1`, `tools/features/real_costs.py`, `tools/model_costs.csv`) [verified on unit from RAM, 2026-12-20; HX Stomp only; not on the setup page]

The DSP budget counts what each model takes of the DSP on a unit. Status tags as in [conventions.md](../conventions.md); how the M4 counts is in [m4/dsp-cost.md](../m4/dsp-cost.md).

Stock admits a block while `1500 + the blocks' Static Model Table costs <= 9000`, hundredths of a per cent. With `HX_REAL_COSTS=1`:

- each measured model's cost is the heavier of its measures (`tools/model_costs.csv`, `real_costs.rule`, below), written only while the model's row still holds the stock cost its measure names (`priced`). A model another step put on a stock preset ID keeps its own cost, and the build says so: NAM A2 Lite takes preset ID 555, Xenomorph Fuzz Mono's (`build.py` `NAM_EQ`), and keeps its 2275 (`[=] real costs: model 555 costs 2275, not the stock 1000 ...` if that measure were trusted; today it is under `TRUST` and not applied at all). The DSP steps that add to a row (the FX Loop gate, Gate Sidechain) run after `patch_menu.py`, on the measured cost [verified offline: `tests/test_real_costs.py`, `tests/test_block3.py` `owners_table`, in the owner's build];
- the fixed part is 2100 (`movw r3, #1500` at `0x28dfa330` and `addw r3, r3, #1500` at `0x28dfa334`, in the preset total `0x28dfa31c`): `EMPTY` 2000, the empty preset's measured load with I/O Number on ("The empty preset with the I/O meters", below), plus `SPREAD` 100, plus `FIXED`'s addition for each feature the build has that loads every preset (below);
- the limit is 9500, for what the player adds or changes; a preset that loads is let in over it (`src/m4/real_costs.s`, in place of the limit check `0x28e01e88`; "A preset over the limit", below);
- the DSP meter's `used/75` becomes `used/74` (`DSP_BUDGET` in `dsp_meter.inc`): the limit less the fixed part, in whole per cent (`real_costs.of`).

**The cost of a model** (`real_costs.rule`; `tools/model_costs.csv` holds every input and the result, and a test recomputes each row) [verified offline; the second measure is kazt81's, Issue 464, 2026-12-22, taken on another unit and not repeated here]: two measures go in. `mine` is the load at rest (`tools/model_loads.csv`, The measure, below). `theirs` is the heaviest second over five signals at the model's default settings (silence, a sine at -12 dBFS, noise at -12 and -3 dBFS, a plucked string), every task's load for the nine models whose FFT runs outside the audio task. A model with a trusted rest measure costs the heavier of the two; any other costs the heavier of its stock cost and `theirs`. The cost is then raised to the heavier of the two knob ends where they were measured (`knobs_min`, `knobs_max`: every knob at its minimum with switches off, and at its maximum with switches on; measured for the 450 models the first table counted lighter than stock). Fifteen models (14 amps and a cab) hold kazt81's second reading, 2026-12-23, each alone in its block: the first took them out of a block they shared with another model and read 10 to 124 too little. 732 of the 823 models cost other than stock: 389 less, 343 more. Under the rest measures alone, by the second measure, five Twin Harmony stereo added up to 113% and two Poly Pitch with a Gray Flanger to 102.1%; with this table the heaviest real load it admits is given there as 96%. Not checked on this unit: which reading is right where the two differ by more than a point (20 models).

A model measured at rest under 0.7 of its stock cost has no trusted rest measure (`TRUST`): its load may follow its input, which the sweeps did not play (the poly pitch models read 3 to 5% for a declared 36 to 40%; Poly Pitch has a later measure, below).

## The measure

`tools/qa/load_sweep.py` (branch `load-probe`: a measuring build whose audio task's wait sums the task's busy cycles) writes one block into an otherwise empty preset and reads the audio task's busy share of the DSP's cycles over 1 s, less the empty preset's (15.83%). Two sweeps, at rest:

- 269 models through the factory block that holds them (`hx_ctl.set_model`);
- 480 more, which no factory preset holds, built from the model's own knob list (Entry 3: types and defaults) with the kind tried by family (an amp or preamp 17; an effect 1; a cab from a factory cab block with the model swapped, kinds 15 and 31). 42 were not placed (the loopers, sends and returns, the IR blocks, 24 `WithPan` cabs).

`tools/qa/model_loads.py` makes the file from the two. 36 of the first sweep's models went in through a factory block with a second model, which the unit charges too (an amp with its cab, kinds 18 and 33; a dual cab, 16 and 32): the second's own load comes off (a dual cab with itself: half). Before that correction those amps read 5 to 7% over their declared cost; after it, within 1%.

748 models, 707 trusted: 539 take less than they declare and 164 more; in all 7,431 against 7,853 declared. The largest under-declared: Preamp Brit 2203 (19.5 declared, 26.9), Preamp Mandarin Rocker (13.4, 18.3), the two spring reverbs (13.4, 17.6), Preamp Brit Plexi Nrm (13.2, 16.9), the two stereo wahs (3.0, 5.9).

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

## A preset over the limit [verified offline: disassembly, and the built code in unicorn, `tests/test_real_costs.py`; not run on a unit yet]

A preset stock takes may count over 9500 here: Preamp Brit 2203 declares 19.5 and counts 27.1. Until 2026-12-24 one limit held for everything, as in stock. The load placed the preset's blocks one by one, the one that passed the limit was refused with -19, and the unit cleared the preset: it opened empty, from a slot and from an editor's `0x15` write alike.

Two limits now:

- **While a preset loads**: up to the fixed part plus 18500 (`LOAD_BLOCKS`). Stock lets a preset's blocks declare 7500. The heaviest 7500 there is counts 18109 here, whatever the kinds of its blocks: 32 models (16 blocks of More Blocks, each with a second model), with the other DSP steps' additions and with NAM A2 Lite in Xenomorph Fuzz Mono's place (a test works it out again). So every preset any stock check let in opens. A total over that came from no check, and is still refused.
- **At any other time**: 9500, or what the open preset counted when it opened, if that is more.

**Why the second half of that rule.** A move frees the block and then places it again (`0x28e0d5a4`: `0x28e0c668`, then `0x28e0cc80`). With a plain 9500 the second step would be refused in a preset over the limit, and the block would be gone. With "what it counted when it opened":

| on an open preset over the limit | |
|---|---|
| add a block, or change a model for a heavier one | refused, and grey in the model browser |
| change a model for a lighter one | let in |
| move, swap or bypass a block, turn a knob, recall a snapshot | as in any preset: none makes the total higher than it opened (a swap and a bypass are not checked at all) |
| undo a removal, paste a block back | let in: the total is again at most what it opened with |
| Edit Keep's rebuild, an editor's whole-preset write | a load, with the load's limit |
| save | not checked, so the preset is kept as it is |
| the corner's total | goes over 74 (`102/74`), or the real load with `HX_LOAD_METER` |

**It cannot stay open.** `rc_loading` and `rc_opened` stand around the loader's one call (`0x28e0e5d0`, called at `0x28e0251e` in `0x28e024e0`), which a stored preset, its second try and a `0x15` write all come through (`0x28deb1d4`). The loader returns there whatever happened, so a load that fails closes the check too. The block model's lock is held around all of it, and the browser's own check (`0x28e11e84`) and every placement take that lock, so nobody else sees the load's limit. After a load that failed the unit clears the preset (`0x28e022d4`), and `rc_opened` runs there as well: the limit is then the plain 9500.

**What a preset over the limit does to the sound.** Its real load is what it is on stock too: those saved on stock are presets a stock unit plays at 90 to 110% of the DSP, and those saved on a build with Real costs play as they did on it (a higher count changes what may be added, not what a preset loads the DSP with). With `HX_OVERLOAD_GUARD=1` a preset past 100% keeps the unit answering ([overload-guard.md](overload-guard.md)). Without the guard it is as on stock: it may crackle, and a preset written over USB while the load is over 100% can hang the unit. The load's limit is the same in both builds. A lower one without the guard would only bring the empty preset back, on presets the player already plays on stock.

**The other way round.** A preset made here can declare more than stock's 7500 (many models count less than they declare). Stock, or a build without `HX_REAL_COSTS`, still opens such a preset empty.

## The empty preset with the I/O meters [verified on unit, 2027-01-01]

HXtra + HXpad 1.6 as installed on an HX Stomp, command `0x36`, whole per cents:

| | load |
|---|---|
| a preset with no block, I/O Number Off (I/O Meters Off or Home) | 19 |
| a preset with no block, I/O Number Live or Max 10s | 20 |
| the Bassist, mono, all five voices at Body 5 and Moog at Body 10, a guitar take playing, knobs still | 25.83 (6.8 over the empty preset's 19.00) |
| the same, Tone moving all the time (measured on Precision) | 27 (8 over) |
| the Bassist with nothing playing: still, and with Tone moving (every voice alike; this run may include the I/O Number's 1) | 25, 26 |

- `EMPTY` is 2000, not the 1900 of the Off reading: I/O Number is a setting a person turns on at any time and the unit refuses a block only as it is added, so a preset filled with the number off would pass the count once it is on. With it off, 1% of the DSP is counted that the unit does not use. `SPREAD` stays for what it was measured for.
- `FIXED['io_meter']` stays 0: the meters' own cost was not measured with and without the feature. Every build of this fork has them, so `EMPTY` holds it.
- The Bassist declares 800 in a build with Real costs (`tools/patch_bass.py`). Without Real costs it declares 690, as 1.6 did: stock's check has one limit for adding a block and for loading a preset, so a higher number would open a stored preset near 9000 with no blocks.
- **Presets already stored** open whole: a load is let in over the limit ("A preset over the limit", above). On the 126 presets of one unit (a backup of 2026-12-31, loaded and every block moved in the built check, in a simulator), four count over 9500 that did not before: 9736, 9648, 9618 and 9568. Three of the four hold the Bassist; with `EMPTY` 1900 instead, the first three would still count over and the 9568 one would not.
- Not run on a unit with these numbers.

## Measuring the fixed part again [the tools verified offline; the numbers are a unit's to give]

The fixed part is counted in every preset, so each 1% it is over the truth is 1% of the DSP no block may use. It was first measured (18%, `EMPTY` 1800) on a build without the I/O meters, and again with them (19%, 20% with I/O Number on: above), in whole per cent.

- **What `FIXED` is for**: a feature that runs in every block whatever the preset holds. `FIXED = {'io_meter': 0}`: with I/O Number Off the meters take the peaks and three wrappers, counted under 0.3% [counted, not measured], so 0 until a unit says otherwise. The K filter (about 0.9%, [io-meters.md](io-meters.md)) is not counted here: it belongs to I/O Number being on.
- **On the unit**, with the build to be used (`HX_EDITOR_EXTRAS=1 HX_DSP_METER=1 HX_LOAD_METER=1 HX_OVERLOAD_GUARD=1` among its flags), run from RAM ([RAM_RUN.md](../../../RAM_RUN.md)):
  1. load a preset with no block (an empty one: the Input and Output only), I/O Number Live, the heavier setting, no signal;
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

## What HXtra's own DSP code takes of a block [counted in ssim, 2026-12-21; not measured on a unit]

The fixed part and the model measures above are from builds whose DSP wrappers ran in every block whatever the preset held. Counted for a preset with no Noise Gate, FX Loop or Return (its graph: 10 USB out calls, 13 meters, 6 jack reader calls, 2 Send readers and 2 stereo bus readers a block, from blob 0's root list and the models' composites), in a build with the FX Loop gate, Input Sidechain, the I/O meters and the overload guard with the load meter, instructions a 16-sample block:

| | before the audit | after it |
|---|---|---|
| FX Loop gate: the root's two Send readers | 172 | 6 |
| Input Sidechain: both Input blocks' captures, the jack readers, every meter | 421 | 57 |
| Input Sidechain with Input Gate on: the Input gate's four cores | 268 more | 12 more |
| I/O meters: the K filter, the peaks, every USB out call and meter | 1,976 | 271 (1,582 while I/O Number shows) |
| Overload guard and load meter: the audio task's wait | 39 | 39 |
| all | 2,608 (2,876) | 373 (385) |

- That is 2,235 instructions a block less (2,491 with Input Gate on): 1.5% of a block's 150,000 cycles at a cycle an instruction (1.7%).
- One measure ties instructions to cycles: the empty preset's audio task read 16.29% in a build with the FX Loop gate and Input Sidechain and 15.83% in one without ([fx-gate.md](fx-gate.md)): 0.46%, 690 cycles, for the 593 instructions the two took then. At that 1.16 cycles an instruction the audit's part is 1.7% (1.9%). Two images, so a rough ratio.
- **None of it scales with the number of blocks.** A block adds to these only through a meter `0x2390` (6 instructions now, 14 before), a gate core or an FX Loop's reader in its composite; of the models counted, only the Send blocks have one meter. So the 1.5 to 2.7% that presets of 9 to 16 blocks read over their sum is not these wrappers growing with the blocks. If those runs' build had the I/O meters (their 1.3% was in no measure) and the gates' wrappers (0.46% measured), that alone is 1.8% in every preset [hypothesis: the builds' flags are not on record here].
- **The budget is the M4's sum, not the DSP's cycles**: a preset is admitted while 2100 + its models' costs is at most 9500, whatever the DSP does. These savings lower what the unit measures (editor command `0x36`, the Edit view's corner), not that sum. To turn them into room for more blocks, measure the empty preset and a few full ones with this code, then lower the fixed part or the 5% kept under 100% by what they show.
- **Poly Pitch's rest measure is 35.00%; it is counted at 37.63%, the second measure** (the rule above). The 35.00% [verified on unit, 2026-12-21, a RAM run read with command `0x36`]: alone in a preset it read 51.9% at rest and 50.0 to 51.6% playing (a synthetic 12-string signal on USB 5/6) against 18.1% empty, 53% at the most, over Interval -24..+24, Tracking 0..3, Mix, Auto EQ and the shift times. The sweep's 4.28% was wrong, for a reason not found, so `tools/model_loads.csv` holds 3500 for it by hand (`tools/qa/model_loads.py` would write the sweep's value again). The other poly models were not measured again and keep their stock cost by `TRUST`.
- LTD 12 (8 blocks) read 84.2% at rest and playing, against a sum of 91.76 with the stock 40% and 86.76 with 35%.

## Not done

- With signal only a sine was played; a model whose load follows its input and reads over 0.7 of its cost at rest is counted at rest.
- The 42 models not placed and the 75 no browser list holds keep their stock cost. The HX Stomp XL has no measures.
- Some presets of the first tries were dropped by the unit for a reason not found (several held `Dynamic Room`, or two cab blocks): they are not in the numbers above.
- A preset over the limit was not tried on a unit. On the 126 presets of one unit four count over 9500 ("The empty preset with the I/O meters", above).
