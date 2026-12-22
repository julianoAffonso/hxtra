# Overload Guard

The setup page builds it always, as the I/O meters (no box, no setting); `HX_OVERLOAD_GUARD=1` for `build.py`. HX Stomp only. `tools/features/overload_guard.py`, `tools/patch_overload.py`, `src/sharc/overload_guard.asm`, `src/m4/overload_guard.s`, `tests/test_overload_guard.py`, `tests/test_overload_notice.py`. [Hang Guard](hang-guard.md) is its other half.

## The fault [on unit, 2026-12; stock 3.80 run from RAM]

Over 100% load the SHARC's audio task never waits for its semaphore: the next block is due before the last one ends. Every task under it gets no time, the link task to the M4 among them, so the link carries no data frames while the load stays over 100%. That alone does not stop the M4: the unit still answered after 120 s at 103% and 60 s at 109%.

A preset written over USB in that state does stop it. The M4's 1 KB send buffer to the SHARC fills, and the key task waits for room with no timeout. 10 s later the key queue is full and its put stops the M4 for good ([Hang Guard](hang-guard.md)). Writes made while over 100% stopped the unit 4 times in 5 (stock 3.80 1 of 1, at about 115%; the DSP meter build 3 of 4). 33 writes at 94–98% on the meter build never did.

## The DSP side: give blocks away

The audio task's wait is the `CJUMP 0x8eaf4 (DB)` at VISA `0x1763a7`. A tag-3 LDR block points it at `ay_wait` in `src/sharc/overload_guard.asm`, which calls the stock wait and then decides whether to run the block it was released for.

- `AY_B` is a bucket of cycles (`EMUCLK`). Each wait adds the cycles the tasks under the audio task got while it slept, and takes off 1/16 of the cycles the audio task was busy before it. It is capped at 128 blocks' worth.
- While the FFT worker was busy (`0xc4d18` not its own address), the time it took is its own and adds nothing.
- With the bucket at 0 or less and a third task ready (audio and idle always are), the block is given away: the task sleeps again, with the semaphore set to 0, so a release already counted goes too. With nobody else ready the bucket is set to at least 16 blocks' worth.
- Each block given away adds one to `AY_N`. Its low 16 bits go to the M4 in word 252 of both outgoing SPI frames, high half `0x0F5A`, unless the frame's payload reaches that word. Interrupts are off for the two writes.

Below 100% the tasks under the audio task get far more than 1/16, so the bucket stays full and nothing is given away. 83 instructions and 7 data words in Block 3 (`tools/block3.py`: 135 words; Entry 2: 544 bytes). The count's word and the load meter's go out through one routine, `ay_put`, with the word's index in M4 (before, two copies of the frame write and of the call sequence around it: 107 instructions with the load meter, 97 now; 75 without it, 78 now). A block that runs takes 35 of its instructions, 39 with the load meter (counted in ssim, `tests/test_overload_guard.py`; not measured on a unit).

## Only while the link task has messages to take [on unit, 2026-12-20; offline: disassembly, tests/test_overload_guard.py]

Just past 100% stock still plays clean and still answers (the table under "The fault": 103% for 120 s); only a write needs the link. Giving 1/16 away all the time costs that player dropouts stock does not have (3.8% of blocks at about 102%, below). So with the bucket at 0 or less and a third task ready, a block is given away only while the link task has messages from the M4 that it has not taken:

- **The count** [verified offline: disassembly]. The link's receive callback takes a buffer for each incoming message (`0x1742f9`), takes 1 off the count at `+24` of the link's state (`0x173c6a`: `DM(19, I3)`, `I3` the state + 5), copies the payload in and queues it for the link task (`0x17493e`); where it gives the buffer back at once it puts the 1 back (`0x173cb2..0x173cbb`). The state is the callback's argument, kept at `DM(0xc4cc9)`.
- `ay_wait` keeps the most that count has ever been (`AY_M`): all the buffers free. A count under it means the link task holds messages it has not taken, and the block is given away. That the count comes back to its most once everything is taken was not read from the code; the sound below fits it (the steps nearly stop between writes).
- With the count at its most, the block runs and the bucket is put back to 0, so no debt builds up for the first write to pay.
- With no link yet (`DM(0xc4cc9)` 0), the block is given away as before.
- No block is given away on a timer as a net. A version that gave one in 4,096 away whatever its signal said did not keep the unit answering when that signal was wrong (the two header versions below had it), and it cost a block every 1.4 s. Taken out; the recipe then ran twice more with every write returning.

What this does not serve: anything the DSP's lower tasks send of their own accord while the load is over 100% and the M4 sends nothing. Stock does not serve it either.

### What did not work [on unit, 2026-12-20]

Reading the M4's incoming frames instead: a block given away when a frame's header (word 1, the payload's length in its low half) had a length, first for 64 more blocks, then latched until nobody else was ready. Both stopped answering in the recipe below where the code before this change did not (the first at the 8-block write, the second at the 7-block one). The incoming frames do arrive with no task running (the set-up at `0x175ec1..0x175f92` chains two TCBs each way in a ring), but no payload was seen in their headers while a write waited.

#The Alert view's four calls are written once, in `tools/features/overload_guard.py` `ALERT`, which gives the module their addresses as `guard.inc` and asserts each one's first bytes [verified offline, `tests/test_overload_notice.py`].

## On a unit [2026-12-20, HX Stomp, RAM run, with the DSP meter]

Presets written to the edit buffer over USB (`hx_ctl.py load-preset`, and `set_preset_blob` for the timed runs), all blocks on path A: 2x Spring, 2x '63 Spring (4 blocks), + 10 Band Graphic, + Kinky Boost stereo (6), + Kinky Boost stereo (7), + Hard Gate (8). The loads are the ones the note above measured for the same steps: about 91%, 93%, 103%, 109% and 115%. No load or audio was measured in these runs.

| Build | Writes at 4 to 6 blocks | 7 blocks over the 6 | 8 blocks over the 7, three times | Back to 4 |
|--|--|--|--|--|
| before this change (control) | return, unit answers | returns, answers | return, answers 18 of 18 | fine |
| incoming frames' headers, 64 blocks | return, answers | returns, answers 8 of 8 | first never returned (40 s); 0 of 9 answers | not reached |
| incoming frames' headers, latched | return, answers | never returned (40 s); 0 of 5 answers | not reached | not reached |
| this change (the count), with and without the one-in-4,096 net | return, answers | returns, answers | return, answers 18 of 18 | fine |

Timed in one process with the screen mirror, a frame grabbed as soon as each write returned: every write returned in 2.52 to 2.63 s in both the control and this change.

The notice tells the two apart. It shows at an overloaded half second (5 or more blocks given away) and is armed again only after 10 half seconds in a row without one:

| Build | 6 blocks | 7 | 8 | 8 again | 8 again |
|--|--|--|--|--|--|
| control | notice | none | none | none | none |
| this change | notice | none | none | none | notice |

The writes were 12 to 14 s apart. In the control the notice never came back: blocks were given away all the while. With this change it came back, so there were at least 5 s in a row with fewer than 5 blocks given away each half second while the load stayed over 100% and nothing was written. Without the net the notice also came up once with nothing being written, 14 s after the 6-block write: the M4 sends things of its own now and then, and they are served.

### The sound [2026-12-20, HX Stomp, RAM run]

A 751 Hz sine into USB 5/6 (the Input block on USB 5/6), USB 1 recorded at 48 kHz, 10 s a take, two takes a step, each step 3 s after its write. The two Spring and two '63 Spring blocks had Mix at 0, so the sine went through dry and a lost block was not smeared by their tails; their load with Mix at 0 was not measured. Phase steps: the sine mixed down and averaged over 64 samples, read every 64 samples, a step being a change of more than 0.5 rad between readings (a block of 16 samples is 1.57 rad at 751 Hz). Off-harmonic: the energy outside the sine's harmonics over the whole, from 1 s spectra.

| Blocks (load by the earlier runs) | before this change: steps a second, off-harmonic | this change, no net |
|--|--|--|
| 4 (about 91%) | 0, -64 dB | 0, -64 dB and -47 dB |
| 5 (about 93%) | 0, -37 dB and -49 dB | 0, -65 dB |
| 6 (about 103%) | 35 and 32, -12 dB | 2.7 and 0.3, -23 dB and -33 dB |
| 7 (about 109%) | 305 and 303, -4 dB | 257 and 262, -4 dB |
| 8 (about 115%) | 524 and 520, -2 dB | 514 and 521, -2 dB |

Just past 100% the sound is far cleaner than before this change, and not as clean as under 100%: a few steps a second remain, more in the take nearer the write. From about 109% the two are alike: the audio task misses blocks whoever gives them away. The step count is a relative measure, not a count of blocks (at about 103% the earlier runs had 3.8% of 3,000 blocks a second given away). Stock was not recorded here.

## The load probe in its place (`HX_LOAD_PROBE=1 HX_DSP_PROBE=1`) [verified offline: `tests/test_dsp_probe.py`]

A measuring build puts `src/sharc/dsp_probe.asm` at the audio task's wait instead of `overload_guard.asm` (`tools/patch_overload.py` `source`): it sums the audio task's busy cycles into frame words 240..244 and gives no block away, so such a build has no overload guard. `src/m4/dsp_probe.s` (`HX_DSP_PROBE=1`, editor command `0x4f`, `tools/hx_probe.py`) is the only reader. The build refuses the combinations whose two sides do not meet, in `build.py` before any step (`check_build`) and again in the step (`tools/patch_menu.py` alone, Entry 0 with no step, does not: the tests build it with every feature's flag):

- `HX_LOAD_PROBE` without `HX_DSP_PROBE`: the guard would be gone with nothing reading the probe;
- `HX_DSP_PROBE` without `HX_LOAD_PROBE`, or without `HX_OVERLOAD_GUARD` (whose step installs the DSP code): a probe that never reads;
- `HX_LOAD_PROBE` with `HX_LOAD_METER`: the load meter's lines are the guard's source's.

`build.py` prints `the audio task's wait: src/sharc/<file>` first, and the step's log names the source again.

## The M4 side: the notice

`notice_frame` runs before the DSP stream's receive callback (`0x28da6134`) and keeps the last count from a frame with word 0's magic, word 252's tag and a payload short of it. `notice_post` runs before the UI events' post (`0x28db8830`) and counts the key loop's 100 Hz tick (class 3). Every 50 ticks it reads the count's rise: 5 or more is an overloaded half second.

- Once the first preset has loaded, an overloaded half second while armed shows the stock Alert view (as "DSP Bypass!" does) with "DSP Overload!" / "Sound may glitch". It is armed at first, and again after 10 half seconds in a row without overload.
- While another alert is up or asked for, it waits, armed.
- The Alert view counts its time down by one at each tick it is handed (the class-3 listener `0x28dcf764`; `0x28dcf7ec` sets ms / 10 at `+0x128`). Ticks queued while the key task was held up by a preset write come all at once and would close it at once. So while the alert's line 1 is the notice's and it was shown less than 2 s ago, each tick sets the count to the time left by the SysTick count (`0x10081008`, 10 µs).

## On a unit [2026-12-19 and 20, HX Stomp, RAM run]

These runs are of the code before "Only while the link task has messages to take": every block the bucket asked for was given away.

A prototype of both sides, run from RAM on top of the DSP meter build, two runs of 11 steps. The unit never stopped. Every write made while over 100% returned in 2.5–2.6 s and read back correctly, and HX Edit's link answered after every step.

| Load (meter build) | Blocks given away | Blocks missed anyway | Recording | Notice |
|--|--|--|--|--|
| 92–93% for 5–10 min | 0 | 0 | clean | none |
| about 102% | 3.8% | 0 | dropouts | at the start |
| about 112% | 4.4–4.7% | 7.4–7.6% | dropouts | none (still over) |
| back to a light preset | 0 | 0 | clean | none |

At about 112% giving blocks away is not enough, and the audio task still misses some, but the link keeps running. The notice showed in the first mirror frame after each write that started an overload; the mirror's next frame, 0.3 s later, showed the screen from before it. That was before the 2 s hold above.

The final code, built with the daily all-in's other features, run from RAM after power-on (2026-12-20, two boots, 15 writes): every write returned in 2.54–2.62 s and the unit answered after each. Blocks given away, at 3,000 blocks a second (16 samples at 48 kHz): 3.8% at the step the meter build read as about 102%, and 4.8% at about 112%. A diagnostic build of the same code also drew the notice's state as dots on the screen:

- The count reached the M4 in every frame, about 2,350 a second, and stayed flat while the load was under 100%.
- A notice was shown at each start of an overload, while the write was still going on.
- The first mirror frame after the write returned, 0.15 s later, showed the notice 1.80 s after it was shown. It closed at 2.0 s, ended by the hold's SysTick count (2.005 s).
- The key loop's ticks never paused for more than 63 ms during the write, so the notice is drawn while the preset loads.
