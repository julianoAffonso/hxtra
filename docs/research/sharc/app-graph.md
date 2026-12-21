# The app graph: one Split, one Join, two lanes

The DSP graph the HX Stomp runs for every preset: where blocks run, where the Split and the Join (the Mixer) sit, and why a preset has one Split/Mixer pair. The graph's own parameters, Output select and the output section: [usb-routing.md](usb-routing.md). How the M4 applies a preset's split and merge: [../m4/split-routing.md](../m4/split-routing.md). Status tags as in [conventions.md](../conventions.md).

## The graph [verified offline: blob 0's root member list and blob 1's parameter map]

```mermaid
flowchart LR
  INA[Input A] --> PRE["pre.0..8"] --> SP{"Split<br>member 37"}
  SP -->|"buffers 3, 4"| UP["upper.0..8"] --> JN{"Join, the Mixer<br>member 71"}
  SP -->|"buffers 5, 6"| LO["lower.0..8"] --> JN
  INB[Input B] --> LO --> OUTB[Output B]
  JN --> POST["post.0..8"] --> OUTA[Output A]
```

- The SHARC runs blob 0's root member list (170 members, header words 10 and 11) in order, once every 16-sample block. The header's word 8 is the root's switch count (48) and word 9 its buffer count (12).
- A member runs or is skipped by one switch: its connection record holds pairs {w, 0} with w = 2 × switch + polarity, and polarity 0 runs it while the switch is 1, polarity 1 while it is 0. Blob 1's parameter map writes the switches (writers to [0] pid s). Checked against splitToLower, tunerEnable and phonesSelect.

| members | what | buffers | runs while |
|---|---|---|---|
| 26, 27 | Input A and its ramp | → 3, 4 | always |
| 28..36 | pre.0..8 | 3, 4 | disablePre.k (s3..s11) is 0 |
| 37 | the Split: `0x600001` (Y, A/B, crossover), `0x600002` (Dyn) | 3, 4 → 3, 4 and 5, 6 | splitToLower (s12) is 1 |
| 38, 39 | [hypothesis] silence into 5 and 6 | → 5, 6 | s12 is 0 |
| 40..44 | Input B added into the lower lane | 5, 6 | always |
| 45..59 | lower.0..8 (46, 48..55) and copies | 5, 6; lower.8 writes 0, 1 | disableLower.k (s13..s21) is 0 |
| 60..68 | upper.0..8 | 3, 4 | disableUpper.k (s22..s30) is 0 |
| 69, 70 | a ramp and Output B | reads 0, 1 | always |
| 71 | the Join, the Mixer `0x600003` | 3, 4 and 5, 6 → 3, 4 | joinToLower (s31) is 1 |
| 72..80 | post.0..8 | 3, 4 | disablePost.k (s32..s40) is 0 |
| 81, 82 | a ramp and Output A | reads 3, 4 | always |
| 85..135 | the output section ([usb-routing.md](usb-routing.md)) | 3..11 | |
| 144..159 | fx.0..15, the block engines (`0x600004`) | | |
| 160 | the Looper (`0x600011`) | | |

- A position is an empty member (type 0) with its region's buffers. A block runs in a position through the FX slot bound to it ([hypothesis] how the binding reaches the SHARC was not traced).
- There are two lanes. The upper lane (buffers 3, 4) is path A between the Split and the Join. The lower lane (5, 6) is path B: Input B is always added into it and Output B always reads it. The lower lane runs before the upper one.
- The Split's knobs (Balance A and B, the crossover's frequency) and the Mixer's (A and B Level and Pan, B Polarity, Level) come from their own model blobs, as any block's do. Blob 1 only switches them on (s12, s31).

## The member loop [verified offline: disassembly of the stock Entry 2, 2026-12-21; `tests/test_wrapped_entries.py`]

What a wrapper of a primitive's process code may use without saving it.

- The members run from a flat call list: `0x8cb37..0x8cb45` is a hardware loop (`LCNTR = R0`) that takes the next record's address from `DM(I7,1)` into I3, loads `B15` (the process code, word 3), `B0` (its DM state, word 4) and `B8` (its PM state, word 5), calls `(M15, I15)` and loads `B1` and `B2` (its input and output buffers, words 6 and 7) in the call's two delay slots. After each call it loads R0, I3, I15, I0 and I8 again. So across a member's call it keeps nothing in a data register, I4, I5 or M4: only I7 (with B7 and L7), M15 and the loop stack.
- Its caller `0x8cb20` is a C function. It saves the registers a C caller wants back with `0x8c6f9` before the loop (R3, R5..R7, R9..R11, R13..R15, I0..I3, I5, I6, I8..I11, I14, I15, the B, M and L registers) and restores them with `0x8c74b` after it. R0, R1, R2, R4, R8, R12, I4 and M4 are a C function's scratch. So a process function may leave any value in R0..R15, I4, I5 and M4.
- Stock process code does so: the gate core `0x8e8f2` writes all sixteen data registers and saves none; `0x8dc54` sets M4, M5, B4, B5, L4 and L5.
- Stock process code that uses I4 or I5 as a ring puts L4 and L5 back to 0 (`0x8dc7c..0x8dc7e`: `RTS (DB, LR)` with `L4 = L1` and `L5 = L1` in its delay slots, L1 0). A wrapper that sets L4 or L5 leaves it 0.
- Stock process code starts in the MODE1 it is called in and runs scalar instructions with conditional returns first (`0x8ce15..0x8ce19`, `0x8d872..0x8d875`); the ones that use SIMD set `PEYEN` themselves and put MODE1 back (`0x8d87f..0x8d888`). So a member is entered with SIMD off.
- The stock process code of `0x2aac`, `0x2390`, `0x2618`, `0x261a` and `0x2720` reads no data register, I4, I5 or M4 before it loads it, on any path: run in ssim from the stock file with different junk in all of them, each writes the same. So a wrapper that runs before the stock code may leave any value in them too.

## One Split/Mixer pair [verified offline]

- The graph has one Split member, one Join member and two lanes, with one switch each for the Split and the Join, and all 48 switches are in use. A preset's grid has one split entry (10) and one merge entry (19) ([../m4/split-routing.md](../m4/split-routing.md)).
- The limit is this graph, not the ADSP-21469: the Split copies one pair of buffers into two, the Join adds two pairs into one, and buffers 9 to 11 are free until member 93.
- [hypothesis] A second pair would need new root members (a split, a join and positions between them) and new switches, so a longer root list (never tried); a way for the M4 to find them; blob 1 writers for the new switches, which make blob 1 grow past the SHARC's cap ([usb-routing.md](usb-routing.md#blob-1s-size-is-capped-verified-on-unit-2026-12-05)); and, on the M4, a second split and merge in the preset and the UI.
