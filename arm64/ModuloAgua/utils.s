.section .text
.global ascii_to_int

ascii_to_int:
    ldrb w3, [x0]
    cbz w3, invalido

    mov x1, #0
    mov x2, #10

convertir:
    ldrb w3, [x0], #1
    cbz w3, finalizar

    cmp w3, #48
    b.lt invalido

    cmp w3, #57
    b.gt invalido

    sub w3, w3, #48
    madd x1, x1, x2, x3

    cmp x1, #1023
    b.gt invalido

    b convertir

finalizar:
    mov x0, x1
    ret

invalido:
    mov x0, #-1
    ret