<p align="center"><b>English</b> &nbsp;|&nbsp; <a href="README.pt-BR.md"><b>Leia em português</b></a></p>

<p align="center"><img src="fork/banner-en.svg" alt="HXtra + HXpad. More effects in the same preset." width="100%"></p>

<p align="center">
<a href="https://julianoaffonso.github.io/hxtra/?lang=en"><img src="https://img.shields.io/badge/Build_it-in_your_browser-D0BCFF?style=for-the-badge&labelColor=1B1530" alt="Build it in your browser"></a>
<a href="https://github.com/julianoAffonso/hxpad/releases/latest"><img src="https://img.shields.io/badge/Download-HXpad-1FC16B?style=for-the-badge&labelColor=1B1530" alt="Download HXpad"></a>
<a href="https://github.com/wisemandenny/hxtra"><img src="https://img.shields.io/badge/Original-project-2F7BF5?style=for-the-badge&labelColor=1B1530" alt="Original project"></a>
</p>

**[Version 1.7](https://github.com/julianoAffonso/hxtra/releases/tag/hxpad-1.7)**, on HX Stomp firmware 3.80.0.

## New in 1.7

The DSP count, corrected by what HXtra + HXpad 1.6 read on an HX Stomp. It matters with Real costs, and most in a very full preset,
which could pass the limit by a little.

- **An empty preset counts as 20% of the DSP** instead of 18%: it read 19%, and 20% with the I/O number on. There is 2% less room for blocks.
- **The Bassist counts as 8%** instead of 6.9%: that is what it read while its Tone knob moved (about 7% with the knobs still).
- **Your stored presets open as before, with all their blocks.** One that now counts over the limit takes no new or heavier block
  until there is room; moving a block, changing it for a lighter one and saving work as before.
- Without Real costs nothing changes.

The maker's own build of 1.7, with three snapshots, ran on the maker's HX Stomp from memory: the 126 presets opened with all their blocks,
and 12 cold starts went well. The other combinations were built and checked on a computer only.

## New in 1.6

Defects corrected:

- **FX Loop gate:** a Decay value outside its knob's range no longer leaves the gate stuck until the unit is restarted.
- **I/O number:** a broken sample (not a number, or infinite) no longer keeps it from measuring again.
- **Six snapshots:** a name or colour sent by an app stays on the snapshot asked for, even if the bank changes at that moment.
- **Load number:** past 100% it says 100, not the last load it had measured.
- **Bassist:** knob values outside their ranges are held to them. It now declares 6.9% of the DSP, as read on the unit, instead of 5.9%: there is 1% less room beside it.
- **`tools/hx_ctl.py`:** "verified" now covers the whole preset, and a late reply is no longer taken for the next one.

## New in 1.5

- **The whole Bassist fits beside either NAM.** With HXtra's original NAM, 1.4 left out the part that brings soft playing up.
- **The Bassist takes less room in the firmware**, about 5,700 words instead of 6,100, so there is space for what comes next. Its sound and its DSP use are the same:
  on the maker's HX Stomp, the five voices stayed within 1 dB of 1.4's level 95% of the time, and with one Bassist alone the load meter still reads about 26%, about 19% of it the empty preset's.
- The 1.5 build with every box ticked ran on the maker's HX Stomp from memory: 12 cold starts with NAM and the Bassist put in and taken out in the
  first minute, and every preset selected once over the twelve, with no error. It was then installed by HXpad with the cable in a tablet, and the
  presets, IRs and settings were the same before and after.

## New in 1.4

- **The unit's USB hardly ever stops answering** when two things reach it at once. On an HX Stomp, run from memory: 3 control requests in about
  736,000 went unanswered, each for half a second, against 48 in 4,487 before. einkahumor found the fault and mended it first.
- **A new Bassist.** On the four stringed voices a new note comes on its fret and stays there, and the block learns your guitar's tuning. On
  Precision and Jazz the highs fade as a string's do. Soft playing is brought up, soft strumming is no longer taken for noise, mains hum plays no
  note, and notes above the Bassist's range are silent instead of wrong. The five voices have new tone settings and are equally loud.
  The maker listened to it on an HX Stomp. Measured there, 1.3 against 1.4 with the same passages:
  - Playing 18 dB softer, the bass fell 16 to 23 dB before and falls 2 to 5 dB now.
  - Pitch between semitones, on one passage with our own pitch tracker (a rough figure): Precision 7.2% before and 3.2% now, Jazz 7.3 and 2.2,
    Hofner 6.1 and 2.1, Acoustic 6.6 and 2.8, Moog 7.2 and 6.9.
  - With hum or hiss at −60 dB, it is silent about 1 s after the last strum.
- **Footswitch lights stay right**, with kazt81's fix, on by default.
- After power-up, the first preset with the Bassist takes about 0.4 s to start sounding (1.3: about 0.34 s), as counted in a simulator.
- The 1.4 build with every box ticked ran on the maker's HX Stomp from memory: 12 cold starts with every preset selected in the first minute,
  and about 180,000 status requests, with no error. It is now installed there, and the presets, IRs and settings stayed the same.
- For those who script: `build.py` warns when Distortion Mix is built without Real costs, and `hx_ctl` and `hx_devtest` have small fixes.

## More effects in the same preset

HXtra is a firmware made by its community for the Line 6 HX Stomp: it adds features the unit does not come with. This is the version made
to go with **[HXpad](https://github.com/julianoAffonso/hxpad)**, the free editor for Android phones and tablets and for computers.

What it adds to HXtra:

- **More room for effects.** The unit often says there is no room while there still is. Here the limit counts what each block was
  measured to use, so more presets fit what you want in them.
- **You see how full it is.** A number on the screen shows how hard the processor is working right now.
- **Everything from the app.** HXtra's own settings, which could only be changed on the unit, can be changed in HXpad too.
- **A bass sound from your guitar.** The **Bassist** block turns what you play into a bass, one octave down: good for recording a bass
  line, or practising one, without owning a bass.

You build your firmware [in the browser](https://julianoaffonso.github.io/hxtra/?lang=en), in a few minutes, from Line 6's official file. The
file never leaves your device. To go back to Line 6's firmware, install that same file.

HXtra was created by [wisemandenny](https://github.com/wisemandenny/hxtra) and its contributors; this version is Juliano Affonso's.
**New to HXtra? See [the original project](https://github.com/wisemandenny/hxtra)** for the demos and the full list of its features. HXpad works
with it, with this version and with Line 6's own firmware. On Windows and Linux, HXpad has not been tried with a unit yet.

> [!WARNING]
> Installing firmware always carries a risk, and the unit may stop working. This version was tried on one HX Stomp, its
> maker's. It is not for the HX Stomp XL. Make a backup first. **You use it at your own risk.**
>
> This project is not affiliated with, endorsed by or supported by Line 6 or Yamaha Guitar Group.

## Only in this version

HXtra does not have these today. Where a pull request is open, it may get them one day.

### Real costs: the DSP limit counts what a block really uses

The HX Stomp refuses a block by a figure each model declares, and many declare more than they use. Here the limit counts what
was measured on two real units, the maker's and [kazt81](https://github.com/kazt81)'s, who also shared the measurements at the ends of the knobs. Of the 823 models in the table, 389 take
less than they declare, so more of them fit in a preset. Another 343 take more and are counted as they are, which avoids dropouts. A preset that Line 6's
firmware opens still opens here.

*Being discussed at HXtra: [#464](https://github.com/wisemandenny/hxtra/issues/464).*

### Real DSP load on the screen

The number in the corner of the screen shows the load the DSP is under now, in per cent, instead of a sum of declared figures.

*Offered to HXtra, waiting for an answer: [#508](https://github.com/wisemandenny/hxtra/pull/508).*

### Bassist: a bass sound from your guitar

How it was made, with every recording it was measured against: [`fork/bassist-study`](fork/bassist-study).

A new block, under Pitch/Synth. You play the guitar and it plays a bass voice one octave below, one note at a time: it follows single notes and
mostly the root of a chord. Fast strumming can make it miss notes.

- **Voice** chooses among five characters: Precision, Jazz, Hofner, Acoustic and Moog.
- It plays up to about the 3rd fret of the G string. Above that it is silent.
- **Tone**, **Body** and **Range** shape it, and **Level** sets its volume.
- It takes about 7% of the DSP, so there is room for an amp and effects beside it.
- **Soft playing** comes out nearly as loud as hard playing.
- **A guitar that hums or hisses loudly:** hiss can bring up a note under very soft playing. Turn on the gate of the **Input** block and raise
  its threshold until the noise stops.

*Offered to HXtra, waiting for an answer: [#493](https://github.com/wisemandenny/hxtra/issues/493).*

### Footswitch lights that stay right

After a preset change the unit can lose the colour of a footswitch's light, which then stays wrong until it changes again. Here the colour is sent
again. The fault was found and fixed by [kazt81](https://github.com/kazt81). On the maker's unit, with losses forced and counted by a test build,
5 of 34 checks left a light wrong without the fix, and 0 of 30 with it. With 1.4 itself, the maker pressed FS1 to FS3, changed presets and watched
the lights: all right.

*Being discussed at HXtra: [#514](https://github.com/wisemandenny/hxtra/pull/514).*

### HXtra's settings changed from the app

HXtra adds its own Global Settings, which can only be changed on the unit. Here an editor can change them over USB, and read the
real DSP load and the input and output levels. It is what makes these pages of HXpad work.

*In review at HXtra: [#500](https://github.com/wisemandenny/hxtra/pull/500).*

### Colours for snapshots 4 to 6

With six snapshots on, an editor can read and choose the LED colour of the last three as well.

*In review at HXtra: [#499](https://github.com/wisemandenny/hxtra/pull/499).*

### Rows in series and in parallel from the app

With More Blocks, HXtra refuses a whole preset written by an editor when it has two blocks in one column. Here it takes the ones that carry the second
row, so HXpad can switch the rows between parallel and series.

*In review at HXtra: [#505](https://github.com/wisemandenny/hxtra/pull/505).*

### A lighter NAM

NAM A2 Lite is HXtra's. Here it uses a little less DSP, with the same sound.

*In review at HXtra: [#501](https://github.com/wisemandenny/hxtra/pull/501).*

### No more restart while storing an IR

An IR stored in the first minute after start-up could stop the unit, because another message to the audio processor landed in the
middle of the IR's data. Line 6's firmware has the same code, with no restart to bring it back. Now each message goes
out whole. Without the fix, about one start in three failed that test on the maker's unit; with it, none of 14 did.

*In review at HXtra: [#531](https://github.com/wisemandenny/hxtra/pull/531).*

### A fix in the gates

After many presets with the FX Loop gate or the Noise Gate's Input Sidechain, one side of a stereo block could run without its own
settings. It was seen in the simulator, never on a unit.

*In review at HXtra: [#507](https://github.com/wisemandenny/hxtra/pull/507).*

## Already taken by HXtra

These are in HXtra's development branch and not yet in one of its releases. You have them here today.

- **Overload Guard:** fewer dropouts when a preset goes just past 100% DSP ([#487](https://github.com/wisemandenny/hxtra/pull/487)).
- **Fewer freezes that need the power cut,** by [kazt81](https://github.com/kazt81): a preset chosen over USB soon after start-up no
  longer freezes the unit ([#510](https://github.com/wisemandenny/hxtra/pull/510)), and most faults now restart it
  ([#511](https://github.com/wisemandenny/hxtra/pull/511)). And with no room left for a USB notice, the unit keeps the event
  for later instead of failing: a fix by HXtra's author, not in the development branch yet
  ([#530](https://github.com/wisemandenny/hxtra/pull/530)).
- **Edit Keep:** added knobs keep their values when an editor writes a whole preset ([#450](https://github.com/wisemandenny/hxtra/pull/450),
  [#506](https://github.com/wisemandenny/hxtra/pull/506)).
- **FX Loop gate and Input Sidechain:** their DSP cost and knobs, measured on a unit ([#448](https://github.com/wisemandenny/hxtra/pull/448)).

### Don't want one of them? Choose HXtra's own

[The page](https://julianoaffonso.github.io/hxtra/?lang=en) lets you leave out the Bassist, the footswitch light fix, the real costs, the real DSP load, the settings over USB and the
Overload Guard, which is HXtra's, with the refinement made here. For NAM A2 Lite you choose this version's, **HXtra's original** or none; the Bassist fits beside either. The smaller
fixes, the colours and the rows from the app stay in every build. For HXtra complete and untouched, use [its own page](https://wisemandenny.github.io/hxtra/web/).

The full set is the one on the maker's unit, and the same with HXtra's original NAM ran on it from memory before 1.5's last space saving, without being installed; the other combinations were built and checked on a computer only.

## Why this version exists

HXpad needed things from the firmware that no editor had asked for before, and some ideas, such as the Bassist, needed a place to be
tried for real. This is that place. It is not meant to compete with HXtra.

What can serve everyone goes to the original as a pull request. Four of them are already part of HXtra, and seven are open. The
Bassist was offered in [#493](https://github.com/wisemandenny/hxtra/issues/493), and the real costs are being discussed in
[#464](https://github.com/wisemandenny/hxtra/issues/464).

**If one day HXtra has all of it, this repository will no longer be needed, and it will be closed.** That would be the best ending for it.

## With HXpad

<table>
<tr><td width="50%"><img src="https://raw.githubusercontent.com/julianoAffonso/hxpad/main/docs/help/img/phone_bassist.jpg" alt="The Bassist block in HXpad"><br><b>The Bassist's five knobs</b></td>
<td width="50%"><img src="https://raw.githubusercontent.com/julianoAffonso/hxpad/main/docs/help/img/phone_more_blocks.jpg" alt="More Blocks in HXpad"><br><b>More Blocks, up to 16 in a preset</b></td></tr>
</table>

The firmware tells HXpad what it was built with, and the app shows only what is there.

**[Download HXpad](https://github.com/julianoAffonso/hxpad/releases/latest)** · [Help](https://hxpad.app.br/help/) · [hxpad.app.br](https://hxpad.app.br)

## Get it

**[Build it in your browser](https://julianoaffonso.github.io/hxtra/?lang=en).** Choose the official HX Stomp 3.80.0 file, wait a minute or two and save the result. Your file does not leave your device.

There is no finished firmware to download, and there will not be: it would contain Line 6's firmware, which only Line 6 may
distribute. Please do not share the file you build, here or anywhere.

Then install it with HXpad or Line 6 Updater. With HXpad it has been done over the network, once by cable from a Mac and once with the
cable in an Android tablet, which is how this version went in; with a phone, not yet. To go back, install the official file the same way.

> [!IMPORTANT]
> **Before you go back to Line 6's firmware**, know what it does with presets made here:
>
> - A preset made with Real costs whose blocks declare more than 7500, the official firmware's limit, **opens empty** there.
> - With six snapshots, the official firmware opens snapshots 1 to 3, and **drops 4 to 6 if it saves** the preset.

### Building it on a computer instead

With Python 3 and clang (macOS: `xcode-select --install`):

```bash
git clone https://github.com/julianoAffonso/hxtra && cd hxtra
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python fork/run_build.py HX_Stomp_v3.80.0.hxf my-hxtra.hxf
```

That builds the same file as the page. Add `--six` for six snapshots, `--nam hxtra` for HXtra's own NAM, or `--without bassist level costs` to leave parts out; `--help` lists them all.

## In this repository

- `main` is this version, on top of the original project. [Releases](https://github.com/julianoAffonso/hxtra/releases) mark its versions, as source only.
- The other branches are the open pull requests.
- [How the firmware works](docs/research/README.md), [contributing](CONTRIBUTING.md) and [tests on a unit](QA.md) come from the original project.

## Credits and licence

This version stands on the work of other people. Thank you to all of them.

- **The recordings the Bassist's voices were fitted to** (no voice is a sample, and no audio is in this repository): an old Fender Precision Bass
  by **tim.kahn**, freesound.org packs [2774](https://freesound.org/people/tim.kahn/packs/2774/) and
  [9130](https://freesound.org/people/tim.kahn/packs/9130/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); **[Karoryfer](https://github.com/sfzinstruments)**'s
  Growlybass, Meatbass and Swagbass (CC0); the **[University of Iowa Musical Instrument Samples](https://theremin.music.uiowa.edu/MIS.html)**, free
  for any use; and Minimoog recordings by **Garzul** (freesound.org sounds 213656, 213655 and 213900, CC0). Finding notes was measured on
  **[GuitarSet](https://zenodo.org/records/3371780)**, by Xi, Bittner, Pauwels, Ye and Bello (CC BY 4.0).

- **[Denny Wiseman (wisemandenny)](https://github.com/wisemandenny)**, who makes [HXtra](https://github.com/wisemandenny/hxtra). Most of what is here is that project's work.
- **[Derek Bui (nocaseguy)](https://github.com/nocaseguy)**, for [hx-stomp-nam-lite](https://github.com/nocaseguy/hx-stomp-nam-lite), which HXtra is built on: the NAM A2 Lite block, the assembler and
  simulator, the RAM loader and the setup page.
- **[Kazuki Terada (kazt81)](https://github.com/kazt81)**, for the features and fixes brought to HXtra, the footswitch light fix among them, and for the tests and measurements on a real unit that this version relies on.
- **[einkahumor](https://github.com/einkahumor)**, for finding why the unit's USB stopped answering and how to mend it.
- **HXtra's other contributors:** [Shawn Cothran](https://github.com/shawncothran), [muetze](https://github.com/muetze-online), [NorthernAudio](https://github.com/NorthernAudio), [rockycpa](https://github.com/rockycpa), [Jerry Chuang](https://github.com/jerry20091103),
  [Victor Louvisse Lamanna](https://github.com/victorlouvisse), [Suddl3](https://github.com/Suddl3), [Sthub](https://github.com/sthubb) and [Alo81](https://github.com/Alo81).
- **[scottlynn73](https://github.com/scottlynn73)**, for [HX Effects NAM Lite](https://github.com/scottlynn73/hx-effects-nam-lite), which the HX Effects support builds on.
- **[Neural Amp Modeler](https://github.com/sdatkinson/neural-amp-modeler)**, by Steven Atkinson, and **[TONE3000](https://www.tone3000.com)**, its team and the musicians who share their captures there.
- **[ghidra-sharc](https://github.com/roblg/ghidra-sharc)**, whose SHARC opcode tables the assembler adapts, and **[HelixHelp](https://helixhelp.com/)**, by Jason Shimmy, for the
  real gear behind each model.

Licensed under the [GPL-3.0](LICENSE); third-party material is in the [NOTICE](NOTICE). Line 6, Helix, HX Stomp and HX Edit are trademarks of
Yamaha Guitar Group, Inc. The names of the Bassist's voices describe the sound that inspired each one; their owners have no part in this project.
