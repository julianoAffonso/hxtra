"""DSP probe: a measuring build's readout of the audio task's real load. src/sharc/dsp_probe.asm (HX_LOAD_PROBE=1, in place of
the overload guard's DSP code) writes the audio task's block count, busy cycles, EMUCLK and the stock load word into the DSP's
frames; src/m4/dsp_probe.s keeps them and one more editor command hands them to the host (tools/hx_probe.py). Never on the web
page or in a release. HX Stomp only."""
from features import Input, gr, usb_input

FLAG = 'HX_DSP_PROBE'
STOMP_ONLY = True
MENU = False
WEB = False
MODULE = 'src/m4/dsp_probe.s'
DSP_FLAG = 'HX_LOAD_PROBE'          # the DSP side: tools/patch_overload.py puts src/sharc/dsp_probe.asm in the guard's place
INPUTS = (Input(DSP_FLAG),)


def apply(p):
    if not p.input(DSP_FLAG) or 'overload_guard' not in p.values:
        raise SystemExit(f'dsp_probe: {FLAG}=1 reads what src/sharc/dsp_probe.asm writes, which the build has only with '
                         f'{DSP_FLAG}=1 and HX_OVERLOAD_GUARD=1 (the step that installs it): a probe that never reads')
    usb_input.expect_command_calls(p)
    m = p.module(MODULE, inc={'usb.inc': usb_input.command_inc('dsp_probe')})
    p.chain_ptr(gr.RX_CB_LIT, gr.RX_CB, before=m['probe_frame'])
    p.chain_bl(usb_input.REGISTER_ALL_CALL, usb_input.REGISTER_ALL, after=m['probe_register'])
