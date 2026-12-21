@ usb_command.inc - for a module that adds one editor command with no parameter (edit_log.s, dsp_probe.s, editor_extras.s):
@ USB_REGISTER is the body of the function that registers the handler in r0 as command CMD, and returns. The module writes
@ the label and the adr itself, so tools/m4asm.py checks the adr's reach (it cannot inside a macro):
@     .thumb_func
@     x_register:                   @ after the editor registers its commands at boot: CMD too
@         adr.w r0, x_cmd
@         USB_REGISTER
@ The feature chains x_register after the editor's own command registrations at boot. CMD, REGISTER and NO_PARAMS come from
@ the module's usb.inc (tools/features/usb_input.py command_inc); the literals go to the module's next .ltorg.
.macro USB_REGISTER
    push {r4, lr}
    sub sp, #16
    orr r0, r0, #1
    ldr r1, =NO_PARAMS
    movs r2, #0
    str r0, [sp, #4]                @ {handler, the check of a command with no parameter, 0}
    str r1, [sp, #8]
    str r2, [sp, #12]
    movs r0, #CMD
    add r1, sp, #4
    ldr r3, =REGISTER
    blx r3
    add sp, #16
    pop {r4, pc}
.endm
