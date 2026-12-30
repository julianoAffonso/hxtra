# USB Guard

Always built, no setting. HX Stomp only. `tools/features/usb_guard.py`, `tests/test_usb_guard.py`.

## The fault [verified on unit, 2026-12-29, HX Stomp, 1.3; the code: verified offline, disassembly]

The Cortex-M0 runs the USB device stack from SRAM at `0x20000000`. A control request on endpoint 0 is told to the control task by the USB interrupt: the first one by an event, one that comes while the task is busy by a flag, `0x20006988`. The interrupt tells it for as long as `ENDPTSETUPSTAT` (`0x400061ac`) shows the request, that is until the task has read it. So another USB event in that time tells the same request twice.

The reader, `0x200029a8`, copies the 8 bytes of the request and answers 8 whether or not the controller held one. The control task (`0x20001370`) looks at the flag at `0x200013d4` and `0x2000140e`, takes the second notice for a new request, answers it, and waits for the host to fetch an answer it never asked for. From then on no endpoint answers, bulk IN and OUT included.

It does not end by itself: it was still stopped after 20 s. Another control request ends it, not always the first one. An operating system sends such requests by itself (a device's status, its strings), so an editor can lose the unit without having asked anything [inferred: not caught in the act].

The fault was found, and first mended, by einkahumor ([issue 535](https://github.com/wisemandenny/hxtra/issues/535)). The code here is our own.

## The fix

40 bytes of code and 3 addresses in room the M0's image leaves empty, at `0x20005b90` (`0x20005b8c..0x20005fff` is zero and no pointer of the image goes there).

- The two looks at the flag (`mov r3, fp; ldrb r3, [r3]`) call the first stub, which takes the flag and counts it only while bit 0 of `ENDPTSETUPSTAT` is set. The flag is taken before the look at the controller, so a request that comes between the two is told again and not lost.
- The call of the reader at `0x200014d4` calls the second one, which goes to the reader when the controller holds a request and to the task's end, `0x20001404`, when it holds none.

The first stub alone was not enough on the unit: a notice can also come by an event.

## On a unit [2026-12-29, HX Stomp, RAM runs of 1.3 with only this changed]

A script read the current preset again and again while a second thread sent GET_STATUS as fast as it was answered, which is far more than any use sends.

| | Requests | Not answered | Session |
|--|--|--|--|
| 1.3 | 4,487 | 48 | kept with short tries; lost with one of 1.5 s |
| With the first stub only | 7,066 | 19 | lost |
| With both | 47,580 in 45 s | 0 | kept, the longest answer 17 ms |
| The whole build with both, 12 cold starts of 15 s | 173,718 | 1 | kept |
| The same build, 9 minutes at once | 562,534 | 2 | kept |
| The same with two openings more | 541,905 | 43 | kept |

So it is not ended, but about 2,500 times rarer: 3 in some 736,000 against 48 in 4,487. Each of the 3 was over within half a second, freed by the next request. What is left was not found. The openings (`cpsie i; isb; cpsid i` after each finished packet and before the interrupt's look for more work, as in the issue's own mend) were tried because the end of a transfer and a new request are told by one variable; they made it worse here, and are not in.

Not measured: how often it happens in ordinary use, and whether it has a part in the clicks of USB audio, which the same issue describes.
