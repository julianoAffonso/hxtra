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

Below 100% the tasks under the audio task get far more than 1/16, so the bucket stays full and nothing is given away. 86 instructions and 6 data words in Block 3 (`tools/block3.py`: 135 words; Entry 2: 556 bytes), with what "A preset written past 100% was heard late" below added (the count alone took 78 and 6: 123 words, 508 bytes). The count's word and the load meter's go out through one routine, `ay_put`, with the word's index in M4 (before, two copies of the frame write and of the call sequence around it: 107 instructions with the load meter, 97 now; 75 without it, 78 now). A block that runs takes 35 of its instructions, 39 with the load meter (counted in ssim, `tests/test_overload_guard.py`; not measured on a unit).

## Only while the link task has messages to take [on unit, 2026-12-20; offline: disassembly, tests/test_overload_guard.py]

Just past 100% stock still plays clean and still answers (the table under "The fault": 103% for 120 s); only a write needs the link. Giving 1/16 away all the time costs that player dropouts stock does not have (3.8% of blocks at about 102%, below). So with the bucket at 0 or less and a third task ready, a block is given away only while the link task has messages from the M4 that it has not taken:

- **The count** [verified offline: disassembly]. The link's receive callback takes a buffer for each incoming message (`0x1742f9`), takes 1 off the count at `+24` of the link's state (`0x173c6a`: `DM(19, I3)`, `I3` the state + 5), copies the payload in and queues it for the link task (`0x17493e`); where it gives the buffer back at once it puts the 1 back (`0x173cb2..0x173cbb`). The state is the callback's argument, kept at `DM(0xc4cc9)`.
- `ay_wait` keeps the most that count has ever been (`AY_M`): all the buffers free. A count under it means the link task holds messages it has not taken, and the block is given away. That the count comes back to its most once everything is taken was not read from the code; the sound below fits it (the steps nearly stop between writes).
- With the count at its most, the block runs and the bucket is put back to 0, so no debt builds up for the first write to pay. Two cases give a block away all the same since 2026-12-22, both below: the blocks right after one given away, while somebody still waits, and one waiting block in 512.
- With no link yet (`DM(0xc4cc9)` 0), the block is given away as before.
- No block is given away on a timer whatever the tasks do. A version that gave one in 4,096 away whatever its signal said did not keep the unit answering when that signal was wrong (the two header versions below had it), and it cost a block every 1.4 s. Taken out; the recipe then ran twice more with every write returning. The net of 2026-12-22 (below) is another thing: it gives a block only to a task that is ready and has waited.

What this did not serve until 2026-12-22: anything the DSP's lower tasks send of their own accord while the load is over 100% and the M4 sends nothing. Stock does not serve it either. It is what made a preset written later wait (next section).

### What did not work [on unit, 2026-12-20]

Reading the M4's incoming frames instead: a block given away when a frame's header (word 1, the payload's length in its low half) had a length, first for 64 more blocks, then latched until nobody else was ready. Both stopped answering in the recipe below where the code before this change did not (the first at the 8-block write, the second at the 7-block one). The incoming frames do arrive with no task running (the set-up at `0x175ec1..0x175f92` chains two TCBs each way in a ring), but no payload was seen in their headers while a write waited.

#The Alert view's four calls are written once, in `tools/features/overload_guard.py` `ALERT`, which gives the module their addresses as `guard.inc` and asserts each one's first bytes [verified offline, `tests/test_overload_notice.py`].

## A preset written past 100% was heard late (issue 441) [on unit, 2026-12-22; offline: disassembly, tests/test_overload_guard.py]

With the count alone, a preset written to the edit buffer past 100% was heard late in 8 of 18 switches, up to 13.8 s after the call (0.3 to 0.45 s otherwise), and a read of the edit buffer right after the write waited with it (3 of 10). `guard-hold` (not merged) kept dropping the next 2,048, 256 or 16 would-be-dropped blocks after a message: on time with 256 and more, but any message armed it, so the rest was noisy (table below).

### What the recordings show [on unit]

`m441.py` plays a 751 Hz sine into USB 5/6, records USB 1 and writes T6 (just past 100%) and T7 (well past) by turns, 35 s apart with the USB session open, and rests 22 s on each with the session closed. A dropped block is one disturbance of the sine's phase about 2 blocks long, so the blocks given away can be timed one by one (`drops.py`, `late.py`, `backlog.py` beside the recordings; they are not in the repository).

- **Past 100% the DSP is in one of two states.** Talking: every 200 ms or so a few blocks go (count, session open: 3 to 5 blocks 26 apart, 18 to 20 a second). Quiet: none at all for the rest of a 35 s window, the M4 sending nothing either. The quiet state is the clean one (0 steps a second at T6, 253 to 262 at T7 against 279 to 284), and the late presets followed it: at T6 the 2 of the count's 9 and the 4 of hold 16's, at T7 the count's 6 of 9, each after a quiet window and none after a talking one.
- **A late write's first message arrives when an on-time one's does**, 0.30 to 0.32 s after the call. Then a block goes every 26 (8.67 ms), all with a message held, and only after N of them the old preset is muted and the new one built. N is 13.2 for each second the DSP had been quiet: 111 after 8.1 s, 242 after 18.3 s, 363 after 27.2 s, 427 after 32.5 s, 459 and 462 after 35.1 and 35.2 s. So work piles up on the DSP side while it is quiet, about 13 pieces a second without a bound seen, and each piece takes one dropped block before the link task gets to the write's message. What the pieces are was not read from the code [hypothesis: what the DSP's timers queue for the M4 with nobody to send it].
- **The 26 blocks are the bucket's**: with nobody waiting it is put back to 16 blocks' worth, which the share uses up in 17 blocks once somebody waits again; the other 8 or so (2.7 ms) pass before the next piece is ready.
- **Well past 100% a dropped block is short.** The audio task is more than a block late there, its wait returns at once, and the block it drops lasts only to the next release: any part of a block. At T7 neither the count nor a net alone kept the DSP talking (a measuring build that dropped one waiting block in 64, 160, 400 and 1,000 by turns: T6 never quiet, 9 of 9 on time from it; T7 quiet in about half the windows, 5 of 9 late from it).

### What the DSP's code shows [verified offline: disassembly, `tools/sharc/visa_dis.py`]

- The tasks, by the priority their creation gives them (`0x8ebe4`, R12): audio `0x5a` (`0x1763a4`), the FFT worker `0x58` (`0x177934`), a timer task `0x56` (`0x173fdf`), `0x55` (`0x176790`), the message bus `8` (`0x17a659`), and at `1`, the lowest but idle, a work queue's task (`0x1738fe`, queue `0xc3a8b`): its loop (`0x1741c7`) takes the queue's items and calls each one's function. The link's set-up hands the buffer's return `0x1739c7` over as a callback (`0x608403`); that this task is the one that takes the link's messages is issue 441's reading, which the priorities fit.
- The core timer's period is 100 × `0x6ddd0` cycles (`0x176308`): 100 ms at 450 MHz (the measuring build's four-way turn by EMUCLK's top bits fitted 450.00 MHz). Its handler gives the timer task's semaphore (`0x173fcf`), and the timer task runs the timers that are due (`0x175cb3`). The work queue's task starts one of 200 ms (`0x174073`, callback `0x1738ec`), which walks a list of the message layer (`0x174a41`). So the DSP has work of its own every 100 and 200 ms, whoever sends.
- The link's set-up (`0x6082b3`, called at `0x60848c` with 5) builds 5 receive buffers. A frame's word 1 carries a sequence number (bits 31..24) and the number it acknowledges (bits 23..16) beside the length: the receive callback (`0x173b1d`) frees what was acknowledged and drops a frame out of sequence, and the send callback (`0x173d12`) writes both numbers; the M4's two callbacks are the same code (`0x10001094`, `0x10000e94`).

### What the wait does now

- **A dropped block is followed while somebody still waits.** A block given away for a held message, or by the net, leaves the bucket `LATCH + FILL` in debt (`0x40000` + 460,000 cycles). With the debt past `LATCH` the next block goes too, whatever the count says. Each dropped block's sleep pays its cycles, so it ends after 3 blocks' worth and a little: 3 more blocks after a whole first one, 3 or 4 after a short one. It ends at once when nobody waits (the bucket is put back to 16 blocks' worth as before). The work a message asks for comes after the link task has taken it, with the count back at its most; this is what serves it, and what makes up for T7's short blocks.
- **While messages stay held, every block goes.** When the sleeps have paid one debt and the count still shows a held message, the next debt starts: where the bucket alone gave one block in about 17, the work in front of the link task now takes as many blocks in a row as it needs. Not bounded by a count: it ends when the link task has taken its messages.
- **The net: one waiting block in 512.** With nothing held, somebody waiting and the bucket empty, the block runs and the bucket is put back to 0 as before, but for the block whose wait ended with EMUCLK's bits 4..12 all 0: that one is given away (and followed as above). No memory counts it; a wait ends on a cycle that differs from block to block, so it is one in 512 on average, 170 ms of waiting. It keeps the DSP's own timers going when the M4 is quiet.
- Under 100% nothing changes: all of it sits behind the bucket's test, and a block that runs on its bucket takes the 35 instructions it took (39 with the load meter, and 80 in the one block in 64 that writes the load, 3 of them since 2026-12-31 for the spent bucket).

### Measured [on unit, 2026-12-22, HX Stomp, RAM runs]

The installed build's flags less `HX_REAL_COSTS` (`HX_NAM_SLOTS=2`, the overload guard with the DSP and load meters, More Blocks, the FX Loop gate, the Input Sidechain, Real block names, long press, Volume Off, Edit Keep, the I/O meters, Editor extras). 18 switches a build. Steps a second as [the sound](#the-sound-2026-12-20-hx-stomp-ram-run) counts them; dropouts a second count each disturbance once.

| | the count | hold 256 | fill 0.9 block + net | **fill 3 blocks + net (this code)** |
|--|--|--|--|--|
| New preset heard, from the call: T6 → T7 | 0.26–0.34 s in 7, 1.26 and 2.41 s | 0.27–0.33 s | 0.27–0.34 s | 0.25–0.34 s |
| the same, T7 → T6 | 0.41–0.46 s in 3, 2.2–13.8 s in 6 | 0.41–0.47 s | 0.39–0.50 s in 4, 0.63–0.85 s in 5 | 0.39–0.45 s in 7, 0.53 and 0.73 s |
| Switches heard more than 1 s after the call | 8 of 18 | 0 | 0 | 0 |
| Edit buffer read right after the write | 0.02 s in 7, 0.93, 4.92 and 6.68 s | 0.02 s in 10 | 0.02 s in 10 | 0.02 s in 10 |
| Rest at T6, no session: steps a second (dropouts) | 6.6 (7.4) | 30.4 (28.7) | 10.4 (11.0) | 9.7 (9.6) |
| T6, session open, last 10 s of each window | 14.3–17.8 talking (18–22), 0, 3.4 and 5.4 quiet | 68.7–93.7 (71–97) | 14.4–18.1 (12–16) | 17.5–22.9 (11–16) |
| Rest at T7, no session | 255 (quiet) | 272 | 276 | 272 |
| T7, session open, last 10 s | 253–262 quiet, 279–284 talking | 265–278 | 264–276 | 272–279 |
| Under 100% (T5) | 0 | 0 | 0 | 0 |

- Every switch of the last two builds was heard before its write returned (1.5 s), and none of their windows was quiet.
- At T6 the session's dropouts are fewer than the count's while it talked; the steps are a few more with 3 blocks because a dropout of 2 blocks reads as a step more often than one of 1. The count's 0 and its 255 at T7 are the quiet state, the one a late preset follows: no build was on time from it.
- With the session closed the rest is 3 steps a second over the count's one 21 s take, and a third of the hold's.
- `FILL` at 135,000 (0.9 of a block: a second block only after a short one) is the build of the third column: quieter with the session open, and T7 → T6 0.2 to 0.4 s later in 5 of 9.

Not measured: a load between 94 and 100%, a preset whose models keep the FFT worker busy, the footswitches and the unit's own preset select (the recipe writes the edit buffer over USB only), stock.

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
