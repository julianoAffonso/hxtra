# Editor extras (`HX_EDITOR_EXTRAS=1`, `tools/features/editor_extras.py`, `src/m4/editor_extras.s`) [verified offline: `tests/test_editor_extras.py`; not yet run on a unit; HX Stomp only; not on the setup page]

What a USB editor that speaks HX Edit's editor protocol needs of an HXtra build and the stock editor service does not give: writing HXtra's virtual settings, and reading the DSP's measured load and the input and output levels. How the editor service calls a command: [m4/usb-editor.md](../m4/usb-editor.md). Virtual settings: [m4/settings.md](../m4/settings.md). Status tags as in [conventions.md](../conventions.md).

## Set Global Setting (`0x19`) writes virtual settings

- **Stock** [verified offline, disassembly]: the stub at `0x28e1d7dc` registers `0x19` with `first` `0x28e17c98` and `then` `0x28e1b310`, their literals at `0x28e1d7fc` and `0x28e1d7f8`. `first` wants the parameter `{0x76: ID, 0x77: value}` (a map of two, either order), accepts any ID under `0x17e` (`0x28e20274`), and leaves the ID at request `+0x10` and the value as `{u8 type, u32 value}` at `+0x14` (`0x28de8ff4`: a MessagePack int is type 2 with its low 32 bits, a float 3, a bool 1, nil 0). `then` calls the stock setter `0x28e1f8f4(context, ID, &value, 5)` at `0x28e1b32e`, then replies status 0 and nil (`0x28e15b30`), or the error reply `0x28e15c54(stream, seq, error)` when the setter refused. The setter's store write refuses a virtual ID with -3 and a container (105..116) with -21, which is what a unit answered an editor app's `0x19` (2026-12, as reported with the request for this feature; the -21 also by emulation, `tests/test_virtual_settings.py`).
- **Get Global Setting (`0x18`)** needs nothing: its `then` `0x28e1c92c` reads through `GET_VALUE` (the call at `0x28e1c938`), which the settings engine owns, so it serves virtual IDs already.
- **With this feature**, in a build that has a virtual setting: the literal at `0x28e1d7f8` points at `ee_set`. An ID outside `0xcc..0xff` goes to the stock `then` by a tail call, as before. A virtual ID:
  1. the value must be a MessagePack **int** (type 2), else **-22**;
  2. the engine's limits getter (`0x28e20280`, `virt_limits`) gives the setting's min and max: **-3** for an ID no setting of this build has; a value outside min..max (signed) is refused with **-22**, where `virt_set` alone would clamp it;
  3. the value the setting already has (the limits record's value, what `0x18` returns: the default on a unit no build wrote yet) is answered at once as a success: no hook, no store, so the Globals file stays saved, and no repaint request;
  4. `virt_set(ID, value)` stores the field as a knob turn does (under the store's mutex, the unsaved flag set so the save worker writes the Globals file) and refuses a removed choice's number with **-22** (long press's Hold value 9);
  5. the repaint request `0x28db8508(1, 1)` (lists B and A: a setting may show in either, the I/O meters and More Blocks in list A's Home and Edit bottom half, the DSP meter in list B's Edit top half and model browser), then the reply `{0x66: seq, 0x67: 0, 0x68: nil}`, the stock one.
  An error goes out through the stock error reply: `{0x66: seq, 0x67: 255, 0x68: {0x6f: error}}` (`tools/hx_ctl.py` raises `HxError`). Nothing is stored on an error.
- **Values are stored numbers**, as `0x18` returns them: a setting with a removed choice keeps the numbers of the choices after it (FS1..FS5 Hold: 0 Off, 1 Tuner, 2 FS4, 3 FS5, 4..8 FS6..FS10, 10 PresetUp .. 15 GlobalEQ). A `from_default` setting (Hold Time) is written and read as its value (0 is 0.4 s .. 6 is 1.0 s), not as the field's bits.
- **A feature that acts on a change** has a line in `editor_extras.hooks`: its function runs before and after a virtual ID's store, and after a stock ID's write. Volume Off's `vo_sync` is the only one (below).
- A build with no virtual setting has no engine: `0x19` stays stock, and the reply's flag 4 is clear.

### When a write takes effect [verified offline: each feature's code read; the Volume Off line run in unicorn]

For the settings of a build with `HX_DSP_METER HX_LONG_PRESS HX_VOLUME_OFF HX_MORE_BLOCKS HX_IO_METER`:

| setting (ID) | takes effect | why |
|---|---|---|
| FS1..FS5 Hold (210..214) | at once: the next footswitch event | `action_of` in `src/m4/long_press.s` reads the setting at each event |
| FS6..FS10 Function (218..222) | at once: the next press of the virtual footswitch or its MIDI CC | `virtual_function` reads it at each use |
| Hold Time (252) | at the next footswitch press | `lp_event` reads it into `hold_us` at each press (`hold_read`), and every hold starts with its press |
| Volume Controls (244) | at once | `vo_sync` runs before the store (so it holds the value before, as after a Global Settings paint) and after it: the stock Volume Controls (`0x9c`) is set with the knob's source, and unity or the knob's last level is sent (`0x9d`), as after a knob turn. A write of the stock `0x9c` runs `vo_sync` after the stock handler too |
| More Blocks (245) | at once for the next knob turn, move or step in the Edit view (`mb_ui_on` reads it each time) | what is on screen follows at its next paint, which the write asks for |
| DSP Usage Display: Edit Blocks (227), Total (228), Model Browser (229) | at the next paint of the Edit view or the model browser, which the write asks for | both paints read the three settings (`read_settings`) |
| I/O Meters (253), I/O Number (254) | at the next paint of Home or the Edit view, which the write asks for | the paints read them into `MODE` and `NMODE` for the tick |

Open, to check on a unit:

- **Global Settings open on the setting's page**: the slot shows the old value until the page is painted again (leaving the page and coming back). The stock setter's repaint comes from a message `0x1909` its change notice `0x28e04ea8(0, ID, &value)` posts with the ID (`0x28e05574`); what its listeners do with a virtual ID was not followed, so `ee_set` does not post it. Whether the repaint request reaches the Global Settings view is not known [hypothesis: it does not].
- **I/O Number switched over USB while the Edit view shows**: the meters change between wide and narrow bars, which until this feature only happened behind Global Settings, whose way back repaints the view whole. The paint gives the old bars and number boxes back before it draws the new ones ([io-meters.md](io-meters.md), Drawing without a wipe) [verified offline, `tests/test_io_meter_m4.py`; not seen on a unit]. Home keeps the wide bars either way.
- `ee_set` runs in the editor's task, as the stock `then` does. Volume Off's `vo_sync` therefore runs on two tasks; it serialises itself with a mutex of its own ([volume-off.md](volume-off.md), One task at a time). With Volume Off it calls the stock setter from about 130 bytes deeper than the stock handler does (its own frame of 72 bytes, `vo_sync`'s 24 and its helpers'); the task has room for that [verified offline: disassembly, static call graph]. The dispatcher `0x28e16354` is the handler of a service (table `0x28001f60`), called by `0x28d9947c` on a stream task `0x28d9964c`. Three of the four places that make such a task give it 6,144 bytes (`0x28d975fe`, `0x28d98936`, `0x28d98a88`); the fourth gives 2,048 (`0x28e13f7e`), for another service [hypothesis: the editor's is not that one; its own handler for command `0x15` goes about 3,600 bytes deep, which would not fit there]. A write of `0x9c` or `0xf4` takes about 950 bytes: 544 down to the handler, `ee_set`'s and `vo_sync`'s 104, and the stock setter's 300. (Calls through pointers are not in the setter's figure; ROM calls were counted as 64 bytes.)
- The other features' settings (tuner, BPM, breathing line, tap and preset colours, USB monitoring, the Phones block, the looper, the EXP display, the GR meter, more snapshots, Auto-Gain) store and read back the same way, but what each does after a change was not read.

## The status command (`0x36`)

One more editor command, `0x36` (its line in `tools/usb_commands.py`; free in stock 3.80, which answers an unregistered command with -45, `mvn r2, #0x2c` at `0x28e16534`). No parameter. `ee_register`, chained after the boot's call of the editor's command registrations (`0x28d96adc`, shared with USB input and the screen mirror), registers it as `{ee_status, 0x28e19205, 0}`.

The reply's result is a MessagePack map of seven, always these 32 bytes' layout (version 1, until 2026-12-21, was the first six keys, 26 bytes; keys 0..5 keep their numbers, types and meanings, so a host that reads them by number and passes over keys it does not know reads both):

| key | type | value |
|---|---|---|
| 0 | positive fixint | the version of this reply, 2 (`VERSION`); a key that changes its meaning, or a new key, raises it |
| 1 | positive fixint | flags: 1 a load reading came, 2 a window of peaks came, 4 `0x19` writes virtual settings |
| 2 | uint 8 (`0xcc`) | the DSP's measured load in per cent, 0..100; 0 until flag 1 |
| 3 | float 32 (`0xca`) | the input peak, linear: 1.0 is 0 dBFS; 0.0 until flag 2 |
| 4 | float 32 (`0xca`) | the Main output peak, the same |
| 5 | uint 32 (`0xce`) | the windows of peaks the M4 has taken since boot |
| 6 | uint 32 (`0xce`) | the load readings the M4 has taken since boot; 0 until flag 1 (version 2) |

- **Load** (flag 1 only in a build with `HX_DSP_METER=1 HX_LOAD_METER=1 HX_OVERLOAD_GUARD=1`): the DSP meter's `load_now` ([dsp-meter.md](dsp-meter.md)), 100 less the idle task's share, which the DSP sends as a whole per cent every 64 blocks (21 ms). It is the number the Edit view's corner shows. Past 100% the idle task does not run; the DSP then sends 100 while Overload Guard's bucket is spent ([dsp-meter.md](dsp-meter.md), with its limits). After a DSP reset the word keeps its last value until the DSP sends again: the load has no age of its own.
- **Load readings** (key 6): `load_frame` counts every reading it takes (`load_now + 12`), 47 a second while the DSP sends them. A host that sees the count unchanged between two polls 100 ms or more apart holds a stale load and should show none. The count wraps at 2^32 (2.9 years).
- **Peaks** (flag 2 only in a build with `HX_IO_METER=1`): the I/O meters' ring of the last 8 windows ([io-meters.md](io-meters.md); `io_meter.RING`, which both modules get from their generated inc as `IO_RING_N`), which `io_frame` fills whatever I/O Meters is set to, so the on-screen meters may stay Off. Each window is 25 ms; a peak is the highest |sample| of the window as the DSP's float, input before the Input block's gain and gate, output the Main bus before Global EQ and the VOLUME knob. The reply gives the highest of the windows that came since the last reply, the ring's 8 (200 ms) at most; with no new window, the last one again. So a host polling 5 times a second or faster misses no peak. The command keeps its own count of windows read (`ee_seen`): one host at a time.
- **No window**: key 5 stops counting (a DSP reset, a preset load). A host that sees it unchanged for 250 ms should show nothing, as the on-screen meters go dark.
- The reply is built on the stack from `ee_template`; the frame handlers write a ring entry before they count it, so the read takes no lock, as the meters' own tick does.

## Building it with the I/O meters [verified offline, 2026-12-21]

`HX_NAM_SLOTS=2 HX_OVERLOAD_GUARD=1 HX_DSP_METER=1 HX_LOAD_METER=1 HX_REAL_COSTS=1 HX_MORE_BLOCKS=1 HX_FX_GATE=1 HX_GATE_SC=1 HX_REAL_NAMES=1 HX_LONG_PRESS=1 HX_VOLUME_OFF=1 HX_EDIT_KEEP=1` with and without `HX_IO_METER=1 HX_EDITOR_EXTRAS=1` (`build.py`, every checksum verified by `tools/l6ia_verify.py`):

| | without | with |
|---|---|---|
| Block 3 room beside 2 NAM slots (`tools/block3.py`) | 651 of 2528 words | 957 (the I/O meters: 306) |
| Entry 2 | 514,708 bytes | 516,024 of 524,288 (the I/O meters: 1316; 8264 left) |
| Entry 0 | 985,292 bytes | 1,001,952 (`io_meter.s` with its buffers and the K filter's switch, `numbox.s`, `editor_extras.s`) |

- **DSP time** [counted in ssim, not measured on a unit]: with I/O Number Off, the default, the I/O meters take about 270 instructions of a block (0.2% of its 150,000 cycles): the K filter runs only while a number shows, and then they take about 1,580 (1.1%) ([io-meters.md](io-meters.md)). When this build was first made (the numbers before the DSP audit of 2026-12-21: the table's rows above are after it) they took about 1,980 (1.3%) whatever the settings, which `HX_REAL_COSTS`' fixed part (19%, measured without the meters) did not count. The load this command returns is the way to measure it on a unit.
- The frame words do not meet: the I/O meters use 219..224, the load 249, Overload Guard 252 (`tools/frame_words.py`).
- The build adds I/O Meters and I/O Number to Global Settings > Displays, both Off by default.

## Tests

`tests/test_editor_extras.py`, 104 tests in unicorn. The module alone against stubs: the registration, the reply's bytes and each field, the windows since the last reply, a stock ID's tail call, a virtual ID's checks, store, repaint request and reply, the value it already has answered with no store, each refusal, the hooks' order, the count of load readings. In the build above (the stock file needed): the stock registration and the calls it rests on, the literal and the chain, a write of every value of every setting of the build changing its container's field and reading back through `GET_VALUE`, the other fields of the container kept, a removed choice, values out of range and non-ints refused, a virtual ID with no setting, stock IDs handed on, Volume Off following a write of its setting and of the stock one, and the reply after the build's own `load_frame` and `io_frame` took frames as the DSP sends them.

Not run in unicorn: the stock `first` (its MessagePack reader allocates from the heap), so the request the tests hand `ee_set` is laid out from the disassembly; the editor's dispatch; the stock sender and error reply (stubs).
