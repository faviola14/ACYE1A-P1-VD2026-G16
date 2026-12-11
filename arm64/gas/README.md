# Módulo 1: evaluar_gas (ARM64)

Evaluador de gas y humo con histéresis para la casa inteligente.

## Archivos

| Archivo | Qué es |
| --- | --- |
| `evaluar_gas.s` | El módulo de decisión |
| `utils.s` | Biblioteca común con `ascii_to_int` (la misma de los 4 módulos) |
| `Makefile` | Compila con `as` y `ld` |
| `test_gas.sh` | 14 pruebas automáticas |

## Compilar y probar en la Raspberry Pi

```bash
make          # compila
make test     # corre las pruebas
./evaluar_gas 620 1; echo $?    # debe imprimir 3 (peligro)
./evaluar_gas 450 3; echo $?    # debe imprimir 3 (histéresis)
./evaluar_gas 299 3; echo $?    # debe imprimir 1 (sale de peligro)
```

## Qué hace

Recibe la lectura del sensor MQ-2 y el último código que devolvió este mismo módulo, y decide qué hacer con el ventilador y el buzzer.

```bash
./evaluar_gas <lectura_actual> <estado_actual_alarma>
```

| Código | Estado | Qué hace Python |
| --- | --- | --- |
| 1 | Aire limpio (GAS_NORMAL) | Apaga ventilador y buzzer |
| 2 | Precaución (GAS_ADVERTENCIA) | Enciende solo el ventilador |
| 3 | Peligro (GAS_EMERGENCIA) | Enciende ventilador y buzzer, bloquea el control manual |
| 0 | Error de argumentos | Ignora la lectura |

### El árbol de decisión

```
¿el estado actual es 3 (Peligro)?
├── sí → ¿lectura < 300?
│        ├── sí → 1 (sale a aire limpio)
│        └── no → 3 (se queda en peligro)
└── no → ¿lectura >= 600?
         ├── sí → 3 (peligro)
         └── no → ¿lectura >= 350?
                  ├── sí → 2 (precaución)
                  └── no → 1 (aire limpio)
```

### Qué es la histéresis

Usar un umbral para **entrar** a Peligro (600) y otro distinto para **salir** (300). Sin esto, si la lectura oscila entre 595 y 605, el buzzer se prendería y apagaría cada segundo. Con la histéresis, una vez en Peligro se queda ahí aunque baje a 500 o 400, hasta que de verdad se limpie el aire (menos de 300).

## Cómo funciona, paso a paso

1. **Validar argumentos (líneas 52–56).** `[sp]` = argc. Debe ser 3 (el programa + 2 datos). Si no, salta a `error`. Guarda en x21 la dirección de argv.
2. **Convertir la lectura (líneas 59–63).** Carga argv[1] (`[x21, #8]`), llama a `ascii_to_int` con `bl`. Si devuelve -1 (`b.lt`), salta a `error`. Guarda en x19.
3. **Convertir el estado (líneas 66–70).** Igual, con argv[2] (`[x21, #16]`). Guarda en x20.
4. **Histéresis (líneas 73–78).** Si el estado no es 3 (`b.ne`), salta a la evaluación normal. Si es 3: con lectura menor que 300 (`b.lt`) salta a `aire_limpio`; si no, salta a `peligro`.
5. **Evaluación normal (líneas 81–86).** Compara primero con 600 (`b.ge peligro`) y luego con 350 (`b.ge precaucion`). Si no salta en ninguna, sigue de largo a `aire_limpio`, que está justo debajo.
6. **Salidas (líneas 91–108).** Cada etiqueta carga su código en w0 y va a `salir`, que hace exit (`mov x8, #93` y `svc #0`).

**El orden importa:** se compara 600 antes que 350, porque todo valor ≥ 600 también es ≥ 350. Si fuera al revés, 700 saldría como Precaución.

### Registros

| Registro | Qué guarda |
| --- | --- |
| `sp` | Al arrancar apunta a argc |
| `x0` | argc, luego la dirección de cada argumento, luego cada número convertido |
| `x19` | La lectura del MQ-2 (ej. 620) |
| `x20` | El estado actual (1, 2 o 3) |
| `x21` | Dirección de argv |
| `w0` | Código de salida (mitad baja de x0) |
| `x8` | 93 (exit) |
| `x30` | Dirección de regreso que guarda `bl` |

Se usan x19, x20 y x21 porque son registros que las subrutinas deben respetar. `ascii_to_int` usa x1 a x4 y los borraría.

### Saltos

| Salto | Significa | Se cumple cuando | Dónde |
| --- | --- | --- | --- |
| `b.ne` | No igual | Z = 0 | argc ≠ 3, estado ≠ 3 |
| `b.lt` | Menor, con signo | N ≠ V | -1 de error, lectura < 300 |
| `b.ge` | Mayor o igual, con signo | N = V | lectura ≥ 600, lectura ≥ 350 |
| `b` | Siempre | — | Ir a `salir`, ir a `peligro` |
| `bl` / `ret` | Llamar y volver | — | `ascii_to_int` |

`cmp a, b` resta `a − b` sin guardar el resultado; solo cambia las banderas N (negativo), Z (cero), C (carry) y V (overflow). El salto siguiente lee esas banderas.

## utils.s: ascii_to_int

Convierte el texto "620" en el número 620. Recorre la cadena carácter por carácter:

```
resultado = resultado × 10 + dígito
```

| Vuelta | Carácter | Cálculo |
| --- | --- | --- |
| 1 | '6' | 0 × 10 + 6 = 6 |
| 2 | '2' | 6 × 10 + 2 = 62 |
| 3 | '0' | 62 × 10 + 0 = 620 |
| 4 | '\0' | Termina |

- `ldrb w3, [x1], #1`: lee un carácter y avanza el puntero.
- `sub w3, w3, #'0'`: '6' (54 en ASCII) se vuelve 6.
- `cmp w3, #9` + `b.hi`: si no es dígito, devuelve -1.

## Evidencia con GDB

```bash
gdb -q ./evaluar_gas
set debuginfod enabled off
break _start
run 620 1
x/4gx $sp                         # argc = 3 y direcciones de argv
x/s *(char**)($sp+16)             # "620"
break ati_ciclo
continue
info registers x2                 # repetir: 0, 6, 62, 620
delete 2
break evaluacion_normal
continue
info registers x19 x20            # 620 y 1
stepi
info registers cpsr               # bandera C
stepi                             # salta a peligro
break salir
continue
info registers w0                 # 3
```

Repetir con `run 299 3` (w0 = 1) y `run 500 3` (w0 = 3) para mostrar la histéresis.

## Preguntas que le pueden hacer

**¿Dónde están los argumentos cuando arranca?**
En la pila: `[sp]` = argc, `[sp+16]` = dirección de "620", `[sp+24]` = dirección de "1".

**¿Por qué hace falta ascii_to_int?**
Porque los argumentos llegan como texto y para compararlos con 600 hace falta el número.

**¿Por qué guarda en x19 y no en x1?**
Porque `ascii_to_int` usa x1 a x4. x19 a x28 las subrutinas los respetan.

**¿Qué hace `bl` y cómo sabe `ret` a dónde volver?**
`bl` salta y guarda la dirección de regreso en x30. `ret` salta a x30.

**Después de `cmp x19, #600` con 620, ¿cómo quedan las banderas?**
620 − 600 = 20: N = 0, Z = 0, C = 1, V = 0. `b.ge` salta porque N = V.

**¿Qué devuelve con 450 2? ¿Y con 450 3?**
Con 450 2 devuelve 2 (precaución). Con 450 3 devuelve 3, porque está en Peligro y 450 no es menor que 300.

**¿Qué pasa con 300 exacto y estado 3?**
Se queda en 3, porque la regla es "estrictamente menor que 300" (`b.lt`).

**¿Qué pasa si la lectura es menor que 350 en la evaluación normal?**
Ningún `b.ge` se cumple y la ejecución cae a `aire_limpio`, que está justo debajo.

**¿Cómo devuelve el resultado a Python?**
Carga el código en w0, pone 93 en x8 y hace `svc #0`. El kernel entrega w0 como código de salida; Python lo lee en `returncode`.

**¿Por qué Python le pasa el estado anterior?**
Para que el módulo sepa si ya está en Peligro. Sin eso, la histéresis no funciona.

**¿Python compara algún umbral?**
No. Si lo hiciera, el módulo vale 0.

## Cambios que le pueden pedir

Antes de cada cambio: `cp evaluar_gas.s evaluar_gas.bak`. Después: `make` y probar con `./evaluar_gas <lectura> <estado>; echo $?`.

| Le piden | Qué cambiar | Prueba | Resultado |
| --- | --- | --- | --- |
| Peligro desde 650 | `.equ UMBRAL_PELIGRO, 650` | `620 1` y `650 1` | 2 y 3 |
| Precaución desde 400 | `.equ UMBRAL_ADVERTENCIA, 400` | `380 1` y `400 1` | 1 y 2 |
| 600 exacto ya no es Peligro | Línea 83: `b.ge peligro` → `b.gt peligro` | `600 1` y `601 1` | 2 y 3 |
| Salir de Peligro con menos de 250 | `.equ UMBRAL_SALIDA, 250` | `299 3` y `249 3` | 3 y 1 |
| 300 exacto ya sale de Peligro | Línea 77: `b.lt aire_limpio` → `b.le aire_limpio` | `300 3` | 1 |
| Error devuelve 9 | `.equ ERROR_ARGS, 9` | `abc 1` | 9 |
| Rechazar un estado mayor que 3 | Ver abajo | `500 7` | 0 |
| Nivel 4 (Crítico) desde 900 | Ver abajo | `950 1` y `800 1` | 4 y 3 |

**Rechazar estado mayor que 3:** después de `mov x20, x0` (línea 70):

```asm
        cmp     x20, #3
        b.hi    error
```

**Nivel 4:** agregar `.equ UMBRAL_CRITICO, 900` y `.equ CRITICO, 4`. Al inicio de `evaluacion_normal`, antes de comparar con 600:

```asm
        cmp     x19, #UMBRAL_CRITICO
        b.ge    critico
```

Y junto a las otras salidas:

```asm
critico:
        mov     w0, #CRITICO
        b       salir
```

## Llamada desde Python

```python
import subprocess

estado_gas = 1  # empieza en aire limpio

def evaluar_gas(lectura):
    global estado_gas
    r = subprocess.run(["./evaluar_gas", str(lectura), str(estado_gas)])
    if r.returncode in (1, 2, 3):
        estado_gas = r.returncode   # se guarda para la próxima llamada
    return r.returncode

codigo = evaluar_gas(lectura_mq2)
if codigo == 1:
    pass  # apagar ventilador y buzzer
elif codigo == 2:
    pass  # encender solo el ventilador
elif codigo == 3:
    pass  # encender ventilador y buzzer, bloquear control manual
```
