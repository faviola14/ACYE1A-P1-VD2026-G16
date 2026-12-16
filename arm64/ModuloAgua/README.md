# Módulo 4: Control Bomba de Agua

## 1. Propósito

El módulo decide si la bomba de agua debe **encender** o **apagar** para trasvasar agua de la cisterna (depósito inferior) al tinaco (depósito superior). La decisión se toma en ensamblador ARM64 (AArch64). Python solo lee los sensores, invoca el binario con `subprocess.run(...)` y ejecuta la acción física según el código de retorno. Ninguna comparación de umbrales se hace en Python.

El módulo protege dos cosas: que el tinaco **no se desborde** y que la bomba **no trabaje en seco**.

## 2. Interfaz del módulo

**Invocación:**

```bash
./control_bomba <nivel_cisterna_abajo> <nivel_tinaco_arriba>
```

Ambos argumentos son cadenas ASCII con el valor analógico de los sensores YL-69 (enteros de 0 a 1023, rango del ADC de 10 bits del Arduino).

| Código en `w0` | Significado | Acción de Python |
|---|---|---|
| 1 | Encender bomba | Activar el relé de la bomba |
| 2 | Apagar bomba | Mantener la bomba apagada (o detenerla) |

El código se devuelve como código de salida del proceso (`exit`, syscall 93), que Python lee en `returncode`.

## 3. Algoritmo

### Umbrales (definidos con `.equ`)

| Constante | Valor | Condición |
|---|---|---|
| `UMBRAL_VACIO` | 300 | Un depósito está vacío si su nivel es `<= 300` |
| `UMBRAL_LLENO` | 700 | Un depósito está lleno si su nivel es `>= 700` |

### Regla de decisión

La bomba se enciende **únicamente** si la cisterna tiene agua suficiente **y** el tinaco está vacío. Cualquier otro caso, o un dato inválido, apaga la bomba.

| Caso del enunciado | Condición | Retorno |
|---|---|---|
| Cisterna con agua y tinaco vacío | cisterna `>= 700` y tinaco `<= 300` | **1** |
| Ambos depósitos llenos | cisterna `>= 700` y tinaco `>= 700` | 2 |
| Tinaco vacío, cisterna sin agua suficiente | tinaco `<= 300` y cisterna `< 700` | 2 |
| Tinaco lleno, cisterna vacía | tinaco `>= 700` y cisterna `<= 300` | 2 |
| Argumentos faltantes, no numéricos o fuera de 0–1023 | – | 2 (modo seguro) |

### Pseudocódigo

```text
si argc != 3                  -> retornar 2
cisterna = ascii_to_int(argv[1])
tinaco   = ascii_to_int(argv[2])
si cisterna < 0 o tinaco < 0  -> retornar 2   (lectura inválida)
si cisterna < UMBRAL_LLENO    -> retornar 2   (protege contra trabajo en seco)
si tinaco  > UMBRAL_VACIO     -> retornar 2   (el tinaco no está vacío)
retornar 1
```

La verificación `cisterna < UMBRAL_LLENO` es la que evita que la bomba trabaje en seco. La verificación `tinaco > UMBRAL_VACIO` evita que el tinaco se desborde.

## 4. Registros utilizados

### En `control_bomba.s`

| Registro | Uso |
|---|---|
| `sp` | Al iniciar `_start` apunta a `argc`; desde ahí se leen los argumentos |
| `x0` | Lectura de `argc`, argumento y resultado de `ascii_to_int` |
| `x19` | Nivel de la cisterna (convertido a entero) |
| `x20` | Nivel del tinaco (convertido a entero) |
| `w0` | Código de retorno final (1 o 2) |
| `x8` | Número de syscall (93 = `exit`) |
| `x30` (lr) | Lo sobrescribe `bl`; no se restaura porque `_start` nunca retorna |
| Flags NZCV | Resultado de cada `cmp`, que consumen `b.ne`, `b.lt` y `b.gt` |

Se usan `x19` y `x20` porque `ascii_to_int` modifica `x0` a `x3` libremente. Los registros `x19` a `x28` son *callee-saved* en la convención AAPCS64, así que la subrutina no los toca y los valores sobreviven a las llamadas.

### En `utils.s` (`ascii_to_int`)

| Registro | Uso |
|---|---|
| `x0` | Entrada: puntero a la cadena. Salida: entero o `-1` |
| `x1` | Acumulador del número |
| `x2` | Constante 10 |
| `w3` | Byte actual y luego el dígito (`byte - 48`) |

## 5. Memoria y pila

El módulo **no declara datos** (no hay `.data` ni `.bss`), no usa heap y no hace `push` en la pila. Solo lee la pila inicial que construye el kernel al lanzar el proceso:

| Dirección | Contenido |
|---|---|
| `[sp]` | `argc` (3: nombre del programa + 2 argumentos) |
| `[sp + 8]` | `argv[0]`, puntero al nombre del programa |
| `[sp + 16]` | `argv[1]`, puntero a la cadena del nivel de la cisterna |
| `[sp + 24]` | `argv[2]`, puntero a la cadena del nivel del tinaco |
| `[sp + 32]` | `NULL` (fin de `argv`) |

Los umbrales no están en memoria: `.equ` es una constante de ensamblado, y el valor queda como operando inmediato dentro de la instrucción `cmp`.

## 6. Flujo de ejecución y saltos

| Etiqueta | Qué hace |
|---|---|
| `_start` | Punto de entrada. Verifica `argc` y convierte los argumentos |
| `encender_bomba` | Carga `w0 = 1` y salta a `finalizar` |
| `apagar_bomba` | Carga `w0 = 2` |
| `finalizar` | Ejecuta `exit` con el valor de `w0` |

| Instrucción | Salta a | Cuando |
|---|---|---|
| `b.ne apagar_bomba` | `apagar_bomba` | `argc != 3` |
| `b.lt apagar_bomba` (x2) | `apagar_bomba` | Alguna lectura es negativa (`ascii_to_int` devolvió -1) |
| `b.lt apagar_bomba` | `apagar_bomba` | Cisterna `< UMBRAL_LLENO` |
| `b.gt apagar_bomba` | `apagar_bomba` | Tinaco `> UMBRAL_VACIO` |
| `b finalizar` | `finalizar` | Después de cargar `w0 = 1` (evita caer en `apagar_bomba`) |

Se usan comparaciones **con signo** (`b.lt`, `b.gt`) porque el valor de error es `-1`, que con signo es menor que 0.

La salida usa la syscall `exit` de Linux ARM64: `mov x8, #93` y `svc #0`. El kernel toma `w0` como código de salida del proceso.

## 7. Biblioteca común `utils.s`: `ascii_to_int`

Convierte una cadena terminada en cero (`\0`) a un entero.

1. Si el primer byte es `\0` (cadena vacía), devuelve `-1`.
2. Inicializa el acumulador `x1 = 0` y `x2 = 10`.
3. Lee cada byte con `ldrb w3, [x0], #1` (carga y avanza el puntero, direccionamiento *post-index*). Si es `\0`, termina.
4. Si el byte no está entre 48 (`'0'`) y 57 (`'9'`), devuelve `-1`.
5. Calcula el dígito (`byte - 48`) y actualiza el acumulador con `madd x1, x1, x2, x3`, es decir `x1 = x1 * 10 + dígito`.
6. Si el acumulador supera 1023, devuelve `-1`, porque el ADC del Arduino solo entrega de 0 a 1023.
7. Al terminar, mueve `x1` a `x0` y retorna con `ret`.

Es una subrutina hoja (no llama a otras), por eso no necesita guardar `x30`.

Las etiquetas `finalizar` de `utils.s` y de `control_bomba.s` no chocan al enlazar: ninguna es `.global`, así que cada una es local a su archivo objeto.

## 8. Compilación y ejecución

```bash
as -g -o utils.o utils.s
as -g -o control_bomba.o control_bomba.s
ld -o control_bomba control_bomba.o utils.o

./control_bomba 800 200
echo $?      # imprime 1
```

La opción `-g` incluye información de depuración para GDB.

## 9. Casos de prueba

Resultados obtenidos al ejecutar el binario compilado con el código del módulo (emulación `qemu-aarch64`):

| Cisterna | Tinaco | Retorno | Qué verifica |
|---|---|---|---|
| 800 | 200 | **1** | Caso normal de encendido |
| 700 | 300 | **1** | Límites inclusivos (`>=` y `<=`) |
| 1023 | 0 | **1** | Extremos del rango |
| 800 | 700 | 2 | Ambos llenos |
| 500 | 200 | 2 | Cisterna sin agua suficiente |
| 200 | 800 | 2 | Tinaco lleno y cisterna vacía |
| 699 | 300 | 2 | Un punto por debajo de `UMBRAL_LLENO` |
| 700 | 301 | 2 | Un punto por encima de `UMBRAL_VACIO` |
| `abc` | 100 | 2 | Argumento no numérico |
| 800 | (falta) | 2 | Menos argumentos de los esperados |
| 800 | 200 + un extra | 2 | Más argumentos de los esperados |
| 1500 | 200 | 2 | Valor fuera de rango |
| 1024 | 0 | 2 | Primer valor fuera de rango |
| `""` | 100 | 2 | Cadena vacía |

## 10. Depuración con GDB

```bash
gdb ./control_bomba
(gdb) break _start
(gdb) run 800 200
(gdb) x/4gx $sp                  # argc y punteros argv
(gdb) x/s *(char **)($sp+16)     # cadena de argv[1]
(gdb) break ascii_to_int
(gdb) continue
(gdb) info registers x0 x1 x2 x3
(gdb) stepi                      # avanzar una instrucción
(gdb) break finalizar
(gdb) continue
(gdb) info registers w0 x19 x20  # decisión y lecturas convertidas
(gdb) continue                   # muestra el código de salida
```

## 11. Integración con Python

```python
import subprocess

r = subprocess.run(["./control_bomba", str(nivel_cisterna), str(nivel_tinaco)])
if r.returncode == 1:
    encender_bomba()      # relé ON, publicar MQTT, registrar evento, mostrar en LCD
else:
    apagar_bomba()        # relé OFF
```

Flujo de datos: **YL-69 → Arduino (ADC) → serial → Python → `control_bomba` (ARM64) → código de retorno → relé de la bomba → MQTT / MongoDB / LCD / dashboard**.

Python no compara los niveles contra ningún umbral; solo interpreta el código 1 o 2.

## 12. Decisiones de diseño y limitaciones

- **Modo seguro por defecto.** Ante cualquier dato inválido el módulo apaga la bomba. Una bomba apagada por error es menos grave que una que trabaja en seco o desborda el tinaco.
- **Sin histéresis.** El módulo recibe solo dos argumentos y no conoce su estado anterior, así que enciende cuando el tinaco está en `<= 300` y devuelve 2 apenas el nivel supera 300. Por eso los ciclos de bombeo son cortos, algo que el propio enunciado reconoce al decir que no es obligatorio mostrar la bomba en el dashboard. Si se quisiera llenar hasta `UMBRAL_LLENO`, haría falta un tercer argumento con el estado actual de la bomba, como hace `evaluar_gas` con la alarma, pero el enunciado fija la firma con dos argumentos.
- **Pausa de seguridad entre ciclos.** El subsistema 6 la exige. Es una espera por tiempo, no una comparación de umbrales, y la implementa Python. Conviene confirmar con el auxiliar que esto es válido.
- **Polaridad del sensor.** El módulo asume que un valor mayor significa más agua. Los YL-69 suelen dar valores menores con más humedad, así que el Arduino o Python deben convertir la lectura (por ejemplo `1023 - lectura`) antes de llamar al módulo. Si no, la lógica queda invertida.
- **Umbrales fijos.** Están en `.equ`, así que cambiarlos requiere recompilar. Deben calibrarse con los recipientes reales de la maqueta.
