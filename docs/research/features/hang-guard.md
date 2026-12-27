# Hang Guard

Always built, no setting. `tools/features/hang_guard.py`, `tests/test_hang_guard.py`.

## The fault [verified offline: tests/test_hang_guard.py; on unit, 2026-12]

Every UI event goes through the key queue's put, `0x28db88fc(event)`, and only the key task drains the queue ([the key queue](../m4/footswitches.md)). The key task hands each event to the UI's listeners through `0x28db8830`, so the listeners run in the key task. The key loop puts a tick every 10 ms whatever the key task is doing, so the queue's 1000 events fill 10 s after the key task last came back.

Every path of the put that queues a new event reaches `0x28db8916`, which reads the queue's free bytes (`0x28db9a58`). With fewer than 8, at `0x28db89a6`, the put lets the queue's lock go and runs `bkpt #0` at `0x28db89ac`. No debugger is attached, so the HardFault handler returns to the same `bkpt` for ever. From then on the unit answers nothing over USB, and only a power cycle brings it back.

One way there: a preset written over USB while the DSP needs more than 100%. The SHARC's link task gets no time, the M4's send buffer to it fills, and a listener waits for room with no timeout, so the key task does not come back. On a unit, 4 such writes of 5 stopped it: stock 3.80 in 1 of 1, a build with a DSP meter in 3 of 4.

## The fix

The `bkpt` at `0x28db89ac` becomes a `nop`. The put has already let the lock go there, so it returns as it does after an event that fit: the event is dropped and the key task's semaphore is not given. The put's other `bkpt`, at `0x28db8936`, runs only when the write under the lock writes less than the free bytes it was checked against; it is left alone.

Each unit's stop is a fixed address in the module's layout: `0x28db89ac` on the HX Stomp, `0x28dbbad4` on the HX Stomp XL, whose put (`0x28dbba24`) is the same code at other addresses [verified offline: tests/test_hang_guard.py]. The build expects the stock `bkpt #0`; `add sp, #0x2c`; `pop {r4-r7, pc}` there and fails if they differ.

## On a unit [2026-12-20, HX Stomp, RAM run]

A test-only build (not in the repository) held the key task in a sleep for 5, 15 and 15 s while the key loop went on putting ticks, and counted the puts that found the queue full. A script asked the unit over USB every 2 s and kept a mirror frame each second.

| | With the `nop` | Stock `bkpt` |
|--|--|--|
| USB answers | 135 of 135 over 270 s, none slower than 0.77 s | 58 until 114.5 s, then none (the Mac's kernel log shows no disconnect) |
| Mirror frames (over USB) | the tempo blink went on through each sleep | none after 115.2 s |
| Full puts | 904, all in the two 15 s sleeps | — |

Without the `nop` the unit stopped about 10 s into the first 15 s sleep, when the queue filled.

## The request task's stack [the fault: verified on unit, 2026-12-26, HX Stomp, RAM runs of all-in builds; the fix: verified offline and on unit, 2026-12-27, HX Stomp, RAM runs]

A preset selected over USB (HX Edit's `0x14`) loads in the request task (priority `0x3c`). Its creation, `0x28d969a8`, passes the task-create function `0x28dada84` a stack of `0x1000` bytes at `0x28124210` (the literal at `0x28d96a58`; the size is the `mov.w r3, #0x1000` at `0x28d969c4`). The task-create function fills the stack with `0xffffffff` and puts `0xdeadbeef` in its bottom word; the scheduler (`0x10000759`, from PendSV) checks that word at each switch and, when it has changed, runs `cpsid i; bkpt` at `0x10000770`. With interrupts off and no debugger, the HardFault handler returns to the `bkpt` for ever: the unit answers nothing over USB until a power cycle, and the tick no longer runs.

A preset selected about 20 s after the unit answers can take a deeper branch of the load than one selected a few minutes later: through `0x28da7090`, whose frame is 544 bytes, to a lock taken with `0x28e24a48`, where the task waits. A test build that kept a note across the reset caught it twice, with preset 002: the task's saved stack pointer was `0x14` bytes below its stack, and the scheduler had stopped at its check. A second test build moved the stack to 32 KB and measured the deepest use from the `0xffffffff` fill: 1000 bytes after start-up, 4116 bytes for preset 002 selected 21 s after the unit answered, and 3460 bytes for the same select 3 minutes later; it did not stop.

Of the 4116 bytes, 128 are the frames of three features' hooks open at the deepest point (32 bytes each): more_snapshots at `0x28df2360`, more_blocks at `0x28deb1d4`, and edit_keep at the start of `0x28e0cc80`, which was open twice. Without them the same load would use about 3988 bytes [inferred].

The fix gives the request task `STACK` bytes (8 KB) in the code cave, aligned to 8: the build puts their address in the literal and the size in the `mov.w`, and expects the stock values there. On the HX Stomp XL the creation is the same code; the literal is at `0x28d996fc` (`0x28124298`) and the size at `0x28d99668` [verified offline: tests/test_hang_guard.py].

On a unit, the all-in 1223b with only this stack added was RAM-run twice, each time selecting preset 002 over USB 21 s after it answered, the select that stopped 1223b alone. Both times every request answered, the unit stayed on USB, and a select of preset 120 15 s later answered too. The HX Stomp XL's stack was not run on a unit.
