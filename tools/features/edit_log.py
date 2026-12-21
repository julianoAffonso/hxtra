"""Edit log: a test build's count of the editor commands the host sends, read and cleared by one more editor command
(tools/hx_editlog.py). It tells what HX Edit sends on a given action: HX Edit holds the editor stream while it runs, so the
counts are read once it is closed. Never on the web page or in a release. HX Stomp only."""
import usb_commands
from features import usb_input

FLAG = 'HX_EDIT_LOG'
STOMP_ONLY = True
MENU = False
WEB = False
MODULE = 'src/m4/edit_log.s'

DISPATCH, DISPATCH_STOCK = 0x28e16354, bytes.fromhex('2de9f043')       # (stream, bytes, count, state); push.w {r4-r9, lr}


def log_inc():
    names = ('REGISTER', 'NO_PARAMS', 'SEND')
    return usb_commands.inc('edit_log') + ''.join(f'.equ {n}, {a | 1:#x}\n' for n, a in zip(names, usb_input.STOMP.called))


def apply(p):
    for va, stock, what in usb_input.CALLED[:3]:
        p.expect(va, bytes.fromhex(stock), what)
    m = p.module(MODULE, inc={'usb.inc': log_inc()})
    p.chain_entry(DISPATCH, DISPATCH_STOCK, before=m['log_request'])
    p.chain_bl(usb_input.REGISTER_ALL_CALL, usb_input.REGISTER_ALL, after=m['log_register'])
