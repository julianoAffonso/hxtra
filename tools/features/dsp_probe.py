"""DSP probe: a measuring build's readout of the audio task's real load. src/sharc/load_probe.asm (HX_LOAD_PROBE=1, in place of
the overload guard's DSP code) writes the audio task's block count, busy cycles, EMUCLK and the stock load word into the DSP's
frames; src/m4/dsp_probe.s keeps them and one more editor command hands them to the host (tools/hx_probe.py). Never on the web
page or in a release. HX Stomp only."""
import usb_commands
from features import gr, usb_input

FLAG = 'HX_DSP_PROBE'
STOMP_ONLY = True
MENU = False
WEB = False
MODULE = 'src/m4/dsp_probe.s'


def probe_inc():
    names = ('REGISTER', 'NO_PARAMS', 'SEND')
    return usb_commands.inc('dsp_probe') + ''.join(f'.equ {n}, {a | 1:#x}\n' for n, a in zip(names, usb_input.STOMP.called))


def apply(p):
    for va, stock, what in usb_input.CALLED[:3]:
        p.expect(va, bytes.fromhex(stock), what)
    m = p.module(MODULE, inc={'usb.inc': probe_inc()})
    p.chain_ptr(gr.RX_CB_LIT, gr.RX_CB, before=m['probe_frame'])
    p.chain_bl(usb_input.REGISTER_ALL_CALL, usb_input.REGISTER_ALL, after=m['probe_register'])
