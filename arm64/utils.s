.global ascii_to_int
.text

ascii_to_int:
    mov x1, x0
    mov x0, #0
    mov x2, #1

//convertimos digitos
loop_digits:
    ldrb w3, [x1]
    cmp w3, #0x30
    blt result
    cmp w3, #0x39
    bgt result

    sub w3, w3, #0x30 // ASCII a numero
    uxtw x3, w3  // extender w3

    mov x4, #10
    mul x0, x0, x4
    add x0, x0, x3

    add x1, x1, #1
    b loop_digits //bucle

result:
    ret
