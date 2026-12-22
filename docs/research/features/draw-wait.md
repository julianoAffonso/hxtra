# Draw Wait (HX Stomp XL)

Always built on the HX Stomp XL, no setting; the HX Stomp's image is unchanged. `tools/features/draw_wait.py`, `src/m4/draw_wait.s`, `tests/test_draw_wait.py`. Fixes #385.

## The fault [verified offline: disassembly of the stock XL 3.80 image and tests/test_draw_wait.py; the cause read from one unit frame, not yet seen fixed on a unit]

- **Three buffers and a copy.** The UI task `0x28dbb0e4` waits for a repaint request, takes the view lock `0x281f5d80`, then takes the semaphore `0x281f5248` (`0x28dbb14c`). It paints the first shown view of each list into buffer `0x28d1f650 + 0x25800 * [0x281f5244]` and shows it (`0x28d9b420`). It then steps the index, starts a DMA copy of the shown buffer into the next one (`0x28da4294` at `0x28dbb1cc`) and lets the view lock go. The copy's end gives `0x281f5248` (`0x28dbb0d8`). So each paint starts from the screen as last shown. The HX Stomp's loop has the same wait at `0x28db8040` ([footswitch-view.md](footswitch-view.md)).
- **Who waits.** The screen clear `0x28dbb67c` takes the view lock, then `0x281f5248`, and starts a DMA fill of the next buffer. The buffer getter `0x28dbb600` takes only the view lock and returns the next buffer. Its callers draw into it with the CPU straight away. They are the Command Center view's show (`0x28dc10da`), the Tuner's (`0x28d942e8`, `0x28d9440a`, each after a clear) and Global EQ's (`0x28d9c972`, `0x28d9c9d4`). No paint function calls it.
- **The Command Center's background.** Its view's show (`0x28dc10d6..0x28dc1130`) draws its own background through the getter: rectangle `+0x60` (320 x 240, black, set up at `0x28dc1236`), the 237 x 1 top line `+0x7c`, the divider `+0x98` and three images. Nothing clears the screen before it ([../hx-stomp-xl-3.80.md](../hx-stomp-xl-3.80.md)).
- **The race.** When a paint ended just before the Command Center opened, its copy was still running while the show drew. Every column the copy reached after the CPU got the previous screen back. That was the Menu over Play: the preset number, name, BPM text, beat dot and snapshot camera. The Command Center's icons then paint over that with their own erase boxes. The #385 frame (2026-12-22, `Global Settings > VIEW > Menu > Command Center`) shows all of it:
  - the gray top line drawn over the 31A, dot and BPM glyphs from x 0 to about 218, and missing past that (columns the copy reached later);
  - no divider at x 240;
  - the camera at the right;
  - the icons' boxes cut into 31A and New Preset.
- **Why one open in about ten.** It takes a paint in the few ms before the open. Stock Play hardly repaints while the Menu is up. HXtra's BPM dot repaints it every half beat, and the Breathing Line animates. The reporter saw it in every footswitch mode and from Pedal Edit, opening and closing the Command Center on one preset.

## The fix

`p.chain_bl` at `0x28dbb604`, the getter's call of the view lock's take (`0x28e2af30`), with `draw_wait` after it. It takes `0x281f5248` (`0x28e2ad28`) and gives it straight back (`0x28e2ad60`). So the copy, or a clear's fill, into the buffer has ended before the caller draws. The order is the paint task's and the clear's: the view lock, then the semaphore. While the caller holds the view lock no paint can start another copy, so no other wait is needed. The build checks the getter's first bytes and its view-lock literal (`0x28dbb618`).

## Unit check

Not run yet. The check opens the Command Center by `hx_input` many times, from the Menu over Play and from Global Settings > VIEW > Menu, and reads each hx_mirror frame's top rows against a clean one.
