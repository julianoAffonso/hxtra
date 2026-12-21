"""DSP probe: a measuring build's readout of the audio task's real load. src/sharc/dsp_probe.asm (HX_LOAD_PROBE=1, in place of
the overload guard's DSP code) writes the audio task's block count, busy cycles, EMUCLK and the stock load word into the DSP's
frames; src/m4/dsp_probe.s keeps them and one more editor command hands them to the host (tools/hx_probe.py). Never on the web
page or in a release. HX Stomp only."""
from features import gr, usb_input

FLAG = 'HX_DSP_PROBE'
STOMP_ONLY = True
MENU = False
WEB = False
MODULE = 'src/m4/dsp_probe.s'
# The DSP side is HX_LOAD_PROBE=1 in tools/patch_overload.py, a step of build.py: build.py (patch_overload.check_build) and that
# step refuse this flag without that one, the other way round, and either without HX_OVERLOAD_GUARD=1. Not refused here: this
# is Entry 0 alone, which the tests build with every feature's flag and no step.


def apply(p):
    usb_input.expect_command_calls(p)
    m = p.module(MODULE, inc={'usb.inc': usb_input.command_inc('dsp_probe')})
    p.chain_ptr(gr.RX_CB_LIT, gr.RX_CB, before=m['probe_frame'])
    p.chain_bl(usb_input.REGISTER_ALL_CALL, usb_input.REGISTER_ALL, after=m['probe_register'])
