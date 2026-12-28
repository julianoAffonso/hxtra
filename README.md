<p align="center"><b>English</b> &nbsp;|&nbsp; <a href="README.pt-BR.md"><b>Leia em português</b></a></p>

<p align="center"><img src="fork/banner-en.svg" alt="HXtra + HXpad. Your guitar plays the bass. With room to spare." width="100%"></p>

<p align="center">
<a href="https://julianoaffonso.github.io/hxtra/?lang=en"><img src="https://img.shields.io/badge/Build_it-in_your_browser-D0BCFF?style=for-the-badge&labelColor=1B1530" alt="Build it in your browser"></a>
<a href="https://github.com/julianoAffonso/hxpad/releases/latest"><img src="https://img.shields.io/badge/Download-HXpad-1FC16B?style=for-the-badge&labelColor=1B1530" alt="Download HXpad"></a>
<a href="https://github.com/wisemandenny/hxtra"><img src="https://img.shields.io/badge/Original-project-2F7BF5?style=for-the-badge&labelColor=1B1530" alt="Original project"></a>
</p>

**[Version 1.2](https://github.com/julianoAffonso/hxtra/releases/tag/hxpad-1.2)**, on HX Stomp firmware 3.80.0.

## Your guitar plays the bass. With room to spare.

The HX Stomp fits in a backpack. What it can do just grew.

- **No bass player?** Play your guitar, and the **Bassist** block plays a bass voice one octave below.
- **"No room for another block."** Often there is. The limit now counts what each block really uses, not what it declares.
- **No guessing.** The screen shows the load the DSP is under right now.
- **Set it up on a big screen.** With **[HXpad](https://github.com/julianoAffonso/hxpad)**, the free editor, you change it all from an Android
  phone or tablet, or a Mac, Windows or Linux computer (Windows and Linux have not been tried with a unit yet).

This is Juliano Affonso's version of **[HXtra](https://github.com/wisemandenny/hxtra)**, the custom firmware for the Line 6 HX Stomp created by
[wisemandenny](https://github.com/wisemandenny/hxtra) and its contributors. You build yours [in the browser](https://julianoaffonso.github.io/hxtra/?lang=en),
from Line 6's official file, which never leaves your device.

**New to HXtra? Start with [the original project](https://github.com/wisemandenny/hxtra)**, for the demos and the full list of its features. HXpad works with it, with this version and with Line 6's own firmware.

> [!WARNING]
> Installing firmware always carries a risk, and the unit may stop working. This version was tried on one HX Stomp, its
> maker's. It is not for the HX Stomp XL. Make a backup first. **You use it at your own risk.**
>
> This project is not affiliated with, endorsed by or supported by Line 6 or Yamaha Guitar Group.

## Only in this version

HXtra does not have these today. Where a pull request is open, it may get them one day.

### Bassist: your guitar plays the bass

A new block, under Pitch/Synth. You play the guitar and it plays a bass voice one octave below, one note at a time: it follows single notes and
mostly the root of a chord. Fast strumming can make it miss notes.

- **Voice** chooses among five characters: Precision, Jazz, Hofner, Acoustic and Moog.
- **Tone**, **Body** and **Range** shape it, and **Level** sets its volume.
- It takes about 6% of the DSP, so there is room for an amp and effects beside it.

*Offered to HXtra, waiting for an answer: [#493](https://github.com/wisemandenny/hxtra/issues/493).*

### Real costs: the DSP limit counts what a block really uses

The HX Stomp refuses a block by a figure each model declares, and many declare more than they use. Here the limit counts what
was measured on two real units, the maker's and [kazt81](https://github.com/kazt81)'s, who also shared the measurements at the ends of the knobs. Of the 823 models in the table, 389 take
less than they declare, so more of them fit in a preset. Another 343 take more and are counted as they are, which avoids dropouts. A preset that Line 6's
firmware opens still opens here.

*Being discussed at HXtra: [#464](https://github.com/wisemandenny/hxtra/issues/464).*

### Real DSP load on the screen

The number in the corner of the screen shows the load the DSP is under now, in per cent, instead of a sum of declared figures.

*Offered to HXtra, waiting for an answer: [#508](https://github.com/wisemandenny/hxtra/pull/508).*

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

### A fix in the gates

After many presets with the FX Loop gate or the Noise Gate's Input Sidechain, one side of a stereo block could run without its own
settings. It was seen in the simulator, never on a unit.

*In review at HXtra: [#507](https://github.com/wisemandenny/hxtra/pull/507).*

## Already taken by HXtra

These are in HXtra's development branch and not yet in one of its releases. You have them here today.

- **Overload Guard:** fewer dropouts when a preset goes just past 100% DSP ([#487](https://github.com/wisemandenny/hxtra/pull/487)).
- **Fewer freezes that need the power cut,** by [kazt81](https://github.com/kazt81): a preset chosen over USB soon after start-up no
  longer freezes the unit ([#510](https://github.com/wisemandenny/hxtra/pull/510)), and most faults now restart it
  ([#511](https://github.com/wisemandenny/hxtra/pull/511)).
- **Edit Keep:** added knobs keep their values when an editor writes a whole preset ([#450](https://github.com/wisemandenny/hxtra/pull/450),
  [#506](https://github.com/wisemandenny/hxtra/pull/506)).
- **FX Loop gate and Input Sidechain:** their DSP cost and knobs, measured on a unit ([#448](https://github.com/wisemandenny/hxtra/pull/448)).

### Don't want one of them? Choose HXtra's own

[The page](https://julianoaffonso.github.io/hxtra/?lang=en) lets you leave out the Bassist, the real costs, the real DSP load, the settings over USB and the
Overload Guard, which is HXtra's, with the refinement made here. For NAM A2 Lite you choose this version's, **HXtra's original** or none. The smaller
fixes, the colours and the rows from the app stay in every build. For HXtra complete and untouched, use [its own page](https://wisemandenny.github.io/hxtra/web/).

The full set was prepared for the maker's unit; the other combinations were built and checked on a computer only.

## Why this version exists

HXpad needed things from the firmware that no editor had asked for before, and some ideas, such as the Bassist, needed a place to be
tried for real. This is that place. It is not meant to compete with HXtra.

What can serve everyone goes to the original as a pull request. Four of them are already part of HXtra, and six are open. The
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

Then install it with HXpad or Line 6 Updater. With HXpad it has been done over the network and once by cable from a Mac; with the cable
in a tablet or phone, not yet. To go back, install the official file the same way.

### Building it on a computer instead

With Python 3 and clang (macOS: `xcode-select --install`):

```bash
git clone https://github.com/julianoAffonso/hxtra && cd hxtra
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python fork/run_build.py HX_Stomp_v3.80.0.hxf my-hxtra.hxf
```

Add `--six` for six snapshots, `--nam hxtra` for HXtra's own NAM, or `--without bassist costs` to leave parts out; `--help` lists them all.

## In this repository

- `main` is this version, on top of the original project. [Releases](https://github.com/julianoAffonso/hxtra/releases) mark its versions, as source only.
- The other branches are the open pull requests.
- [How the firmware works](docs/research/README.md), [contributing](CONTRIBUTING.md) and [tests on a unit](QA.md) come from the original project.

## Credits and licence

HXtra is by [wisemandenny](https://github.com/wisemandenny/hxtra) and its contributors; most of what is here is their work. Thank you to [kazt81](https://github.com/kazt81) for the tests and
measurements. Licensed under the [GPL-3.0](LICENSE); third-party material is in the [NOTICE](NOTICE). Line 6, Helix, HX Stomp and HX Edit are trademarks of
Yamaha Guitar Group, Inc. The names of the Bassist's voices describe the sound that inspired each one; their owners have no part in this project.
