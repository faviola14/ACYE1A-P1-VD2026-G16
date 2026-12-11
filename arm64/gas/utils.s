// ============================================================
// utils.s - Biblioteca común de los módulos ARM64
// Proyecto 1 - Casa inteligente con módulos ARM (ACE1, USAC)
//
// Subrutina: ascii_to_int
//   Convierte una cadena ASCII terminada en 0 (como las de argv)
//   en un número entero sin signo.
//
//   Entrada:  x0 = dirección de la cadena (ej. "620\0")
//   Salida:   x0 = valor entero (ej. 620)
//             x0 = -1 si la cadena está vacía o trae algo que
//                  no es un dígito (ej. "6a0")
//
//   Registros usados (todos temporales, no hay que guardarlos):
//     x1 = puntero que recorre la cadena
//     x2 = acumulador del resultado
//     w3 = carácter actual
//     x4 = constante 10
// ============================================================

        .global ascii_to_int
        .text

ascii_to_int:
        mov     x1, x0              // x1 apunta al primer carácter
        mov     x2, #0              // acumulador = 0
        mov     x4, #10             // base decimal

        ldrb    w3, [x1]            // primer carácter
        cbz     w3, ati_error       // cadena vacía -> error

ati_ciclo:
        ldrb    w3, [x1], #1        // lee carácter y avanza el puntero
        cbz     w3, ati_fin         // llegó al '\0' -> terminó

        sub     w3, w3, #'0'        // convierte '0'..'9' en 0..9
        cmp     w3, #9
        b.hi    ati_error           // si no era dígito (sin signo > 9) -> error

        mul     x2, x2, x4          // acumulador = acumulador * 10
        add     x2, x2, x3          // acumulador = acumulador + dígito
        b       ati_ciclo

ati_fin:
        mov     x0, x2              // devuelve el número en x0
        ret

ati_error:
        mov     x0, #-1             // devuelve -1 si la entrada es inválida
        ret
