"""Bassist: soft playing: the level stage of the Bassist block (tools/bassist/level.py), with which soft playing comes out nearly as loud.
A box of its own among the web page's DSP features, off unless asked for, and only with the Bassist's: HX_BASSIST_LEVEL=1 for
build.py beside HX_BASSIST=1. It takes no more of Block 3 than the Bassist, and more of Entry 2 (tools/block3.py).

It has no M4 code: tools/patch_bassist.py packs the kernel with the stage."""
FLAG = 'HX_BASSIST_LEVEL'
WEB = 'dsp'
ORDER = 201
