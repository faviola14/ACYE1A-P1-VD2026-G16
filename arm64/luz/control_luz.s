.global _start
.extern ascii_to_int
.equ UMBRAL_NOCHE,400
.text
_start:
    ldr x0,[sp]
    cmp x0,#2
    b.ne error
    ldr x0,[sp,#16]
    bl ascii_to_int
    cmp x0,#1023
    b.hi error
    mov x19,x0
    cmp x19,#UMBRAL_NOCHE
    b.ls encender
apagar:
    mov w0,#2
    b salir
encender:
    mov w0,#1
    b salir
error:
    mov w0,#0
salir:
    mov x8,#93
    svc #0
