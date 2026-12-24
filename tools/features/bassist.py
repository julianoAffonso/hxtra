"""Bassist: the block in Pitch/Synth > Mono that plays a bass an octave under the guitar, and only the bass (tools/patch_bassist.py).
A checkbox in the web page's DSP features (WEB 'dsp': its kernel takes Block 3 and Entry 2 room, tools/block3.py) and HX_BASSIST
for build.py, off unless asked for. It fits beside 1 NAM slot or none, so the page leaves it unticked and lists it near the end (ORDER).
HX Stomp only.

It has no M4 code: tools/patch_bassist.py adds the model's tables and the DSP kernel. A new block starts on, as other effects do,
and a preset keeps its on/off and snapshots switch it: it has nothing to grab when it loads, unlike Hold Sustain."""
FLAG = 'HX_BASSIST'
WEB = 'dsp'
ORDER = 200
PRESET_ID = 383                     # fixed for ever: presets store it (tools/patch_bassist.py takes it from here)
