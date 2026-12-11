.global _start
.text

_start:
        ldr x0, [sp]
        cmp x0, #4
        b.ne no_actuar

        ldr x22, [sp, #16] //porton
        ldr x23, [sp, #24] //segundos abierto
        ldr x24, [sp, #32] //obstruccion

        //ascii a enteros
        mov x0, x22 //porton 1 abierto, 0 cerrado
        bl ascii_to_int
        mov x19, x0

        mov x0, x23 //segundos abierto
        bl ascii_to_int
        mov x20, x0

        mov x0, x24 //obstruccion 1 hay, 0 despejado
        bl ascii_to_int
        mov x21, x0

        //si porton ==0
        cmp x19, #0
        b.eq no_actuar //mantenemos estado actual

        //si tiempo> 120 && obstruccion ==1
        cmp x20, #120
        b.le cond_verdadera //<= 120
        cmp x21, #1
        b.eq alerta //se genera una alerta

cond_verdadera:
        //si tiempo >45 && obstruccion == 0
        cmp x20, #45
        b.le cond_verdadera_2 //<= 45
        cmp x21, #0
        b.eq cierre //cierra el porton

cond_verdadera_2:
        //si tiempo <= 45
        cmp x20, #45
        b.le espera
        //o si 45 < tiempo <=120 && obstruccion== 1
        cmp x20, #120
        b.gt fin
        cmp x21, #1
        b.eq espera

        b fin

no_actuar:
espera:
        mov w0, #0
        b fin

cierre:
        mov w0, #1
        b fin

alerta:
        mov w0, #2
        b fin

fin:
        mov x8, #93
        svc #0
