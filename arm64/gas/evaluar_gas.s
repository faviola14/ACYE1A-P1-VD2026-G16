// ============================================================
// evaluar_gas.s - Módulo 1: Evaluador de Gas y Humo con Histéresis
// Proyecto 1 - Casa inteligente con módulos ARM (ACE1, USAC)
//
// Invocación desde Python:
//   ./evaluar_gas <lectura_actual> <estado_actual_alarma>
//
//   lectura_actual        valor analógico del MQ-2 (0 - 1023)
//   estado_actual_alarma  último código devuelto por este módulo
//                         (1, 2 o 3; empieza en 1)
//
// Códigos de retorno (w0, se leen con returncode en Python):
//   1 = Aire limpio  -> apagar ventilador y buzzer
//   2 = Precaución   -> encender solo el ventilador
//   3 = Peligro      -> encender ventilador y buzzer
//   0 = Error        -> argumentos faltantes o inválidos
//
// Lógica:
//   Si el estado actual es 3 (Peligro), se queda en 3 hasta que
//   la lectura baje estrictamente de 300 (histéresis); entonces
//   devuelve 1.
//   Si el estado actual es 1 o 2:
//     lectura >= 600         -> 3
//     350 <= lectura < 600   -> 2
//     lectura < 350          -> 1
//
// Registros importantes:
//   x19 = lectura_actual (ya convertida a entero)
//   x20 = estado_actual_alarma (ya convertido a entero)
//   x21 = puntero a argv
//   w0  = código de salida
// ============================================================

        .equ    UMBRAL_ADVERTENCIA, 350
        .equ    UMBRAL_PELIGRO,     600
        .equ    UMBRAL_SALIDA,      300   // para salir de Peligro (histéresis)

        .equ    AIRE_LIMPIO, 1
        .equ    PRECAUCION,  2
        .equ    PELIGRO,     3
        .equ    ERROR_ARGS,  0

        .equ    SYS_EXIT, 93

        .global _start
        .extern ascii_to_int
        .text

_start:
        // ---- 1. Validar cantidad de argumentos -----------------
        // Al iniciar, [sp] = argc y [sp + 8] = argv[0], argv[1]...
        ldr     x0, [sp]                // x0 = argc
        cmp     x0, #3                  // programa + 2 argumentos
        b.ne    error                   // si no son 3 -> error

        add     x21, sp, #8             // x21 = &argv[0]

        // ---- 2. Convertir lectura_actual (argv[1]) -------------
        ldr     x0, [x21, #8]           // x0 = argv[1]
        bl      ascii_to_int            // x0 = entero
        cmp     x0, #0
        b.lt    error                   // -1 -> no era número
        mov     x19, x0                 // x19 = lectura

        // ---- 3. Convertir estado_actual_alarma (argv[2]) -------
        ldr     x0, [x21, #16]          // x0 = argv[2]
        bl      ascii_to_int
        cmp     x0, #0
        b.lt    error
        mov     x20, x0                 // x20 = estado actual

        // ---- 4. ¿Estamos en Peligro? (histéresis) --------------
        cmp     x20, #PELIGRO
        b.ne    evaluacion_normal       // estado 1 o 2 -> evaluación normal

        cmp     x19, #UMBRAL_SALIDA     // ¿lectura < 300?
        b.lt    aire_limpio             // sí -> por fin sale de Peligro
        b       peligro                 // no -> se queda bloqueado en 3

        // ---- 5. Evaluación normal (estado 1 o 2) ---------------
evaluacion_normal:
        cmp     x19, #UMBRAL_PELIGRO    // ¿lectura >= 600?
        b.ge    peligro

        cmp     x19, #UMBRAL_ADVERTENCIA // ¿lectura >= 350?
        b.ge    precaucion

        // si no entró a ninguna, es < 350 -> aire limpio

        // ---- 6. Salidas: cargar código en w0 y terminar --------
aire_limpio:
        mov     w0, #AIRE_LIMPIO
        b       salir

precaucion:
        mov     w0, #PRECAUCION
        b       salir

peligro:
        mov     w0, #PELIGRO
        b       salir

error:
        mov     w0, #ERROR_ARGS

salir:
        mov     x8, #SYS_EXIT           // syscall exit
        svc     #0                      // termina; w0 = código de retorno
