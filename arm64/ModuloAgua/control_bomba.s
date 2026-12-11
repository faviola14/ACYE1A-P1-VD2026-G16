.section .text
.global _start
.extern ascii_to_int

.equ UMBRAL_VACIO, 300
.equ UMBRAL_LLENO, 700

_start:
    // Verificar cantidad de argumentos
    ldr x0, [sp]
    cmp x0, #3
    b.ne apagar_bomba

    // Obtener nivel de cisterna
    ldr x0, [sp, #16]
    bl ascii_to_int
    mov x19, x0

    // Obtener nivel de tinaco
    ldr x0, [sp, #24]
    bl ascii_to_int
    mov x20, x0

    // Validar lecturas
    cmp x19, #0
    b.lt apagar_bomba

    cmp x20, #0
    b.lt apagar_bomba

    // Verificar agua en cisterna
    cmp x19, #UMBRAL_LLENO
    b.lt apagar_bomba

    // Verificar nivel del tinaco
    cmp x20, #UMBRAL_VACIO
    b.gt apagar_bomba

encender_bomba:
    mov w0, #1
    b finalizar

apagar_bomba:
    mov w0, #2

finalizar:
    mov x8, #93
    svc #0
