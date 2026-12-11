.global ascii_to_int
.text
ascii_to_int:
    mov x1,x0
    mov x0,#0
    mov x4,#10
    ldrb w3,[x1]
    cbz w3,bad
loop:
    ldrb w3,[x1],#1
    cbz w3,done
    sub w3,w3,#48
    cmp w3,#9
    b.hi bad
    // Prevent overflow before multiplication and addition.
    mov x5,#-1
    sub x5,x5,x3
    udiv x5,x5,x4
    cmp x0,x5
    b.hi bad
    madd x0,x0,x4,x3
    b loop
done:
    ret
bad:
    mov x0,#-1
    ret
