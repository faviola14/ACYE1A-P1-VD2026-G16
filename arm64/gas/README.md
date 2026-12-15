# Módulo 1: `evaluar_gas` (ARM64)

## 1. Descripción general

`evaluar_gas` es un módulo de decisión escrito en lenguaje ensamblador ARM64 para un proyecto de casa inteligente. Su función es recibir una lectura numérica del sensor MQ-2 y el último estado de alarma registrado, evaluar ambos datos y devolver un código que indica cómo debe responder el sistema.

El módulo clasifica la lectura en tres estados:

- **Aire limpio:** no se requiere activar el sistema de ventilación ni la alarma sonora.
- **Precaución:** se solicita encender el ventilador.
- **Peligro:** se solicita encender el ventilador y el buzzer. Según la integración descrita para el proyecto, también se bloquea el control manual.

El programa no lee directamente el sensor ni controla físicamente el ventilador o el buzzer. Recibe la lectura como argumento y devuelve un código de estado para que el programa de Python realice las acciones correspondientes.

## 2. Archivos del módulo

| Archivo | Responsabilidad |
| --- | --- |
| `evaluar_gas.s` | Contiene la lógica principal de decisión, los umbrales y los códigos de salida. |
| `utils.s` | Contiene la subrutina compartida `ascii_to_int`, que convierte cadenas de dígitos en enteros. |
| `Makefile` | Automatiza el ensamblado y el enlazado de los archivos. |
| `test_gas.sh` | Ejecuta pruebas automáticas y compara los resultados obtenidos con los esperados. |

### Relación entre los archivos

`evaluar_gas.s` utiliza la función `ascii_to_int` que se encuentra en `utils.s`. El ensamblador genera un archivo objeto para cada fuente y el enlazador combina ambos objetos para producir el ejecutable `evaluar_gas`.

`test_gas.sh` ejecuta ese programa varias veces con diferentes argumentos. Por tanto, las pruebas se realizan sobre el ejecutable ya compilado.

## 3. Entradas y forma de ejecución

El programa recibe exactamente dos argumentos, además del nombre del ejecutable:

```bash
./evaluar_gas <lectura_actual> <estado_actual_alarma>
```

Ejemplo:

```bash
./evaluar_gas 620 1
```

Los argumentos representan:

| Argumento | Significado | Ejemplo |
| --- | --- | --- |
| `argv[0]` | Nombre o ruta del ejecutable. | `./evaluar_gas` |
| `argv[1]` | Lectura actual del sensor MQ-2. | `620` |
| `argv[2]` | Último estado devuelto por el módulo. | `1` |

La lectura se documenta como un valor analógico entre 0 y 1023. El estado anterior normalmente será `1`, `2` o `3`; el programa comienza con el estado `1` (aire limpio).

**Importante:** los argumentos llegan al programa como cadenas de caracteres. Por ejemplo, `620` se recibe inicialmente como el texto `"620"`. Por eso el módulo llama a `ascii_to_int` antes de realizar las comparaciones numéricas.

## 4. Códigos de estado y umbrales

### Códigos de retorno

| Código | Nombre | Interpretación | Acción prevista en Python |
| ---: | --- | --- | --- |
| `1` | `AIRE_LIMPIO` | Aire limpio. | Apagar ventilador y buzzer. |
| `2` | `PRECAUCION` | Nivel de advertencia. | Encender solo el ventilador. |
| `3` | `PELIGRO` | Nivel peligroso. | Encender ventilador y buzzer; bloquear el control manual según la integración del proyecto. |
| `0` | `ERROR_ARGS` | Argumentos faltantes o inválidos. | Ignorar la lectura o tratar el resultado como error. |

### Constantes definidas en el código

```asm
.equ UMBRAL_ADVERTENCIA, 350
.equ UMBRAL_PELIGRO,     600
.equ UMBRAL_SALIDA,      300

.equ AIRE_LIMPIO, 1
.equ PRECAUCION,  2
.equ PELIGRO,     3
.equ ERROR_ARGS,  0

.equ SYS_EXIT, 93
```

La directiva `.equ` define constantes simbólicas. Por ejemplo, `UMBRAL_PELIGRO` representa el valor `600`. Esto hace que el código sea más fácil de leer y permite modificar un umbral desde una sola definición.

### Evaluación normal

Cuando el estado anterior no es `3`, el programa aplica estas reglas:

| Lectura actual | Estado devuelto |
| ---: | --- |
| Menor que `350` | `1` — Aire limpio |
| Desde `350` hasta `599` | `2` — Precaución |
| Igual o mayor que `600` | `3` — Peligro |

Los límites son inclusivos donde se indica “igual o mayor”: una lectura de `350` ya es precaución y una lectura de `600` ya es peligro.

## 5. Árbol de decisión

```text
¿El estado anterior es 3 (Peligro)?
├── Sí → ¿La lectura actual es menor que 300?
│        ├── Sí → devolver 1 (Aire limpio)
│        └── No → devolver 3 (permanece en Peligro)
└── No → ¿La lectura actual es igual o mayor que 600?
         ├── Sí → devolver 3 (Peligro)
         └── No → ¿La lectura actual es igual o mayor que 350?
                  ├── Sí → devolver 2 (Precaución)
                  └── No → devolver 1 (Aire limpio)
```

El programa evalúa primero si ya se encontraba en peligro. Esta comprobación tiene prioridad sobre la evaluación normal, porque es la que permite aplicar la histéresis.

## 6. Histéresis: por qué existen dos umbrales

La histéresis utiliza un umbral para entrar en un estado y otro diferente para salir de él.

En este módulo:

- Se entra en peligro cuando la lectura es **igual o mayor que 600**.
- Una vez en peligro, se permanece en ese estado mientras la lectura sea **igual o mayor que 300**.
- Solo se sale de peligro cuando la lectura es **estrictamente menor que 300**.

Esto evita que el sistema cambie repetidamente entre estados cuando la lectura fluctúa cerca del umbral de entrada. Por ejemplo, sin histéresis, lecturas cercanas a 600 podrían hacer que la alarma se encendiera y apagara con frecuencia. Con la histéresis, después de entrar en peligro el sistema exige que la lectura baje de 300 para regresar a aire limpio.

### Ejemplos de histéresis

| Lectura actual | Estado anterior | Resultado | Motivo |
| ---: | ---: | --- | --- |
| `620` | `1` | `3` — Peligro | Supera el umbral de entrada a peligro. |
| `500` | `3` | `3` — Peligro | Ya estaba en peligro y no bajó de 300. |
| `340` | `3` | `3` — Peligro | Aunque está por debajo de 350, sigue en peligro. |
| `300` | `3` | `3` — Peligro | 300 no es menor que 300. |
| `299` | `3` | `1` — Aire limpio | Es estrictamente menor que 300. |

El estado anterior es necesario para esta lógica. Si el módulo recibiera únicamente la lectura actual, no podría saber si debe aplicar la regla de permanencia en peligro.

## 7. Funcionamiento de `evaluar_gas.s`, paso a paso

### 7.1. Directivas y punto de entrada

```asm
.global _start
.extern ascii_to_int
.text

_start:
```

- `.global _start` hace visible la etiqueta `_start` para el enlazador como punto de entrada.
- `.extern ascii_to_int` indica que esa subrutina está definida en otro archivo.
- `.text` identifica la sección que contiene las instrucciones del programa.
- `_start` marca el comienzo de la ejecución.

### 7.2. Validación de argumentos

```asm
ldr x0, [sp]
cmp x0, #3
b.ne error

add x21, sp, #8
```

Al iniciar el programa, la pila contiene la cantidad de argumentos (`argc`) y las direcciones de las cadenas de `argv`.

- `ldr x0, [sp]` carga `argc` en `x0`.
- `cmp x0, #3` compara la cantidad de argumentos con `3`.
- `b.ne error` salta a `error` si la cantidad no es igual a tres.
- `add x21, sp, #8` calcula y guarda en `x21` la dirección del arreglo de punteros `argv`.

Se esperan tres elementos contando el nombre del programa: `argv[0]`, la lectura y el estado anterior.

### 7.3. Conversión de la lectura actual

```asm
ldr x0, [x21, #8]
bl ascii_to_int
cmp x0, #0
b.lt error
mov x19, x0
```

- `ldr x0, [x21, #8]` carga la dirección de `argv[1]`.
- `bl ascii_to_int` llama a la subrutina de conversión. `bl` guarda la dirección de retorno en `x30`.
- Al regresar, `x0` contiene el entero convertido o `-1` si la cadena no es válida.
- `cmp x0, #0` y `b.lt error` detectan el valor negativo de error.
- `mov x19, x0` guarda la lectura convertida en `x19`.

### 7.4. Conversión del estado anterior

```asm
ldr x0, [x21, #16]
bl ascii_to_int
cmp x0, #0
b.lt error
mov x20, x0
```

Este bloque realiza el mismo procedimiento con `argv[2]`, que contiene el estado anterior. El valor convertido se guarda en `x20`.

### 7.5. Comprobación de histéresis

```asm
cmp x20, #PELIGRO
b.ne evaluacion_normal

cmp x19, #UMBRAL_SALIDA
b.lt aire_limpio
b peligro
```

Primero se compara el estado anterior con `PELIGRO` (3).

- Si no es 3, `b.ne` salta a `evaluacion_normal`.
- Si sí es 3, compara la lectura con `UMBRAL_SALIDA` (300).
- `b.lt aire_limpio` se ejecuta cuando la lectura es menor que 300.
- Si no se cumple esa condición, `b peligro` mantiene el estado de peligro.

### 7.6. Evaluación normal

```asm
evaluacion_normal:
cmp x19, #UMBRAL_PELIGRO
b.ge peligro

cmp x19, #UMBRAL_ADVERTENCIA
b.ge precaucion
```

La lectura se compara primero con el umbral de peligro y después con el de advertencia.

El orden es importante: todo valor igual o mayor que 600 también es igual o mayor que 350. Si se comprobara primero el umbral de 350, una lectura de 700 podría clasificarse como precaución antes de llegar a la comprobación de peligro.

Si ninguna comparación provoca un salto, la ejecución continúa hacia la etiqueta `aire_limpio`, que aparece a continuación en el código.

### 7.7. Preparación del resultado y terminación

```asm
aire_limpio:
    mov w0, #AIRE_LIMPIO
    b salir

precaucion:
    mov w0, #PRECAUCION
    b salir

peligro:
    mov w0, #PELIGRO
    b salir

error:
    mov w0, #ERROR_ARGS

salir:
    mov x8, #SYS_EXIT
    svc #0
```

Cada etiqueta carga su código correspondiente en `w0`. Las etiquetas de estado saltan a `salir`; la etiqueta `error` también continúa hacia esa sección.

- `mov w0, #...` coloca el código de resultado.
- `mov x8, #SYS_EXIT` coloca `93`, el número de la llamada al sistema `exit` en Linux ARM64.
- `svc #0` solicita al sistema operativo ejecutar la llamada al sistema y terminar el proceso.

El código de salida puede ser recuperado por el programa que lanzó el ejecutable. En este proyecto, Python lo consulta mediante `returncode`.

## 8. Registros utilizados

| Registro | Uso en el módulo |
| --- | --- |
| `sp` | Puntero de pila. Al inicio permite acceder a `argc` y a los argumentos. |
| `x0` | Registro de argumento y retorno de la subrutina; también se usa para cargar valores durante el inicio. |
| `x19` | Conserva la lectura actual ya convertida. |
| `x20` | Conserva el estado anterior ya convertido. |
| `x21` | Conserva la dirección de `argv`. |
| `w0` | Contiene el código de salida que se entrega al terminar. |
| `x8` | Contiene el número de llamada al sistema; aquí, `93` para `exit`. |
| `x30` | Registro de enlace; `bl` guarda aquí la dirección de retorno. |

Se utilizan `x19`, `x20` y `x21` para conservar datos importantes entre llamadas a subrutinas. Según la convención de llamadas AArch64, los registros `x19` a `x28` deben ser preservados por la subrutina llamada. La función `ascii_to_int` trabaja con `x1` a `x4`.

## 9. Instrucciones y saltos condicionales importantes

| Instrucción | Significado | Uso en este módulo |
| --- | --- | --- |
| `ldr` | Carga un dato desde memoria. | Lee `argc` y los punteros de `argv`. |
| `add` | Suma valores. | Calcula la dirección de `argv`. |
| `mov` | Copia o carga un valor en un registro. | Guarda lecturas, constantes y códigos. |
| `cmp` | Compara dos valores actualizando las banderas. | Compara argumentos y umbrales. |
| `b` | Salto incondicional. | Va a una etiqueta sin evaluar condiciones. |
| `b.ne` | Salta si no son iguales. | Valida `argc` y el estado anterior. |
| `b.lt` | Salta si el primer valor es menor, con signo. | Detecta el error `-1` y la salida de peligro. |
| `b.ge` | Salta si el primer valor es mayor o igual, con signo. | Comprueba los umbrales 600 y 350. |
| `b.hi` | Salta si es mayor, comparación sin signo. | Rechaza caracteres no numéricos en `ascii_to_int`. |
| `bl` | Llama a una subrutina y guarda la dirección de retorno. | Llama a `ascii_to_int`. |
| `ret` | Regresa a la dirección de retorno. | Finaliza `ascii_to_int`. |
| `ldrb` | Carga un byte y lo extiende con ceros. | Lee caracteres de la cadena. |
| `cbz` | Salta si un registro es cero. | Detecta el final de la cadena o una cadena vacía. |
| `sub` | Resta. | Convierte un carácter ASCII a su valor numérico. |
| `mul` | Multiplica. | Actualiza el acumulador decimal. |
| `svc` | Solicita una llamada al sistema. | Termina el proceso mediante `exit`. |

### ¿Qué hace `cmp`?

`cmp a, b` realiza conceptualmente la resta `a - b`, pero no almacena el resultado. En cambio, actualiza las banderas del procesador, entre ellas:

- `N`: indica si el resultado es negativo.
- `Z`: indica si el resultado es cero.
- `C`: indica la condición de acarreo, utilizada también para comparaciones sin signo.
- `V`: indica desbordamiento en operaciones con signo.

El salto condicional que aparece después de `cmp` consulta esas banderas para decidir si debe continuar o saltar.

Por ejemplo, al ejecutar `cmp x19, #600` con `x19 = 620`, la resta conceptual es `620 - 600 = 20`. Para esta comparación, `N = 0`, `Z = 0`, `C = 1` y `V = 0`; por ello, `b.ge` se cumple.

## 10. La subrutina `ascii_to_int` de `utils.s`

### Propósito

`ascii_to_int` convierte una cadena ASCII terminada en byte cero (`\0`) en un entero sin signo. Recibe la dirección de la cadena en `x0` y devuelve el número en `x0`. Si la cadena está vacía o contiene un carácter que no es un dígito decimal, devuelve `-1`.

Ejemplos:

| Cadena recibida | Resultado |
| --- | ---: |
| `"620"` | `620` |
| `"0"` | `0` |
| `"349"` | `349` |
| `""` | `-1` |
| `"6a0"` | `-1` |

### Registros utilizados

| Registro | Función |
| --- | --- |
| `x0` | Dirección de entrada y registro de retorno. |
| `x1` | Puntero que recorre la cadena. |
| `x2` | Acumulador del número. |
| `w3` | Carácter leído y dígito convertido. |
| `x4` | Constante decimal `10`. |

### Algoritmo de conversión

La conversión se realiza carácter por carácter mediante la fórmula:

```text
resultado = resultado * 10 + dígito
```

Para convertir `"620"`:

| Paso | Carácter | Operación | Acumulador |
| ---: | --- | --- | ---: |
| 1 | `'6'` | `0 * 10 + 6` | `6` |
| 2 | `'2'` | `6 * 10 + 2` | `62` |
| 3 | `'0'` | `62 * 10 + 0` | `620` |
| 4 | `'\0'` | Se detecta el final de la cadena. | `620` |

### Instrucciones relevantes

- `mov x1, x0`: copia en `x1` la dirección de la cadena.
- `mov x2, #0`: inicializa el acumulador.
- `mov x4, #10`: establece la base decimal.
- `ldrb w3, [x1], #1`: lee un byte y avanza el puntero una posición.
- `cbz w3, ati_fin`: termina cuando encuentra el byte nulo.
- `sub w3, w3, #'0'`: transforma el código ASCII del carácter en su valor numérico. Por ejemplo, `'6'` pasa a `6`.
- `cmp w3, #9` y `b.hi ati_error`: detectan valores superiores a 9 después de la conversión; los caracteres que no representan dígitos producen un valor fuera del intervalo válido.
- `mul x2, x2, x4`: multiplica el acumulador por diez.
- `add x2, x2, x3`: suma el nuevo dígito.
- `mov x0, x2`: coloca el resultado en el registro de retorno.
- `ret`: regresa al punto desde el que se llamó la subrutina.

## 11. Pruebas automáticas con `test_gas.sh`

El script contiene 14 pruebas organizadas en tres grupos:

1. Evaluación normal: verifica los umbrales de aire limpio, precaución y peligro.
2. Histéresis: comprueba que el estado de peligro se mantenga hasta que la lectura sea menor que 300.
3. Errores de argumentos: comprueba que una lectura no numérica o vacía produzca el código de error.

### Casos incluidos

| Lectura | Estado anterior | Esperado | Qué comprueba |
| ---: | ---: | ---: | --- |
| `100` | `1` | `1` | Lectura normal de aire limpio. |
| `349` | `1` | `1` | Valor justo debajo de precaución. |
| `350` | `1` | `2` | Límite exacto de precaución. |
| `599` | `2` | `2` | Valor justo debajo de peligro. |
| `600` | `1` | `3` | Límite exacto de peligro. |
| `900` | `2` | `3` | Lectura alta. |
| `320` | `2` | `1` | Regreso de precaución a aire limpio. |
| `500` | `3` | `3` | Permanece en peligro por histéresis. |
| `340` | `3` | `3` | La histéresis prevalece sobre el umbral normal de advertencia. |
| `300` | `3` | `3` | El límite de salida es estricto. |
| `299` | `3` | `1` | Sale de peligro. |
| `700` | `3` | `3` | Permanece en peligro. |
| `12a` | `1` | `0` | Rechaza una cadena no numérica. |
| Cadena vacía | `1` | `0` | Rechaza una entrada vacía. |

La función `probar` ejecuta el binario con los argumentos indicados, captura el código de salida mediante `$?` y lo compara con el valor esperado. Al final, el script muestra cuántas pruebas pasaron y cuántas fallaron.

### Interpretación de los resultados

- `OK`: el resultado real coincide con el esperado.
- `FALLO`: el resultado real es diferente del esperado.
- `Pasaron`: cantidad de pruebas correctas.
- `Fallaron`: cantidad de pruebas incorrectas.

## 12. Compilación y ejecución

En el entorno de desarrollo donde estén disponibles las herramientas GNU para ARM64:

```bash
make
```

El proceso general es:

1. `as` ensambla `evaluar_gas.s` y genera `evaluar_gas.o`.
2. `as` ensambla `utils.s` y genera `utils.o`.
3. `ld` enlaza ambos archivos objeto.
4. Se genera el ejecutable `evaluar_gas`.

Para ejecutar las pruebas:

```bash
make test
```

Para ejecutar ejemplos individuales y consultar el código de salida:

```bash
./evaluar_gas 620 1
echo $?

./evaluar_gas 450 3
echo $?

./evaluar_gas 299 3
echo $?
```

`echo $?` muestra el código de salida del último comando ejecutado. Los resultados esperados son `3`, `3` y `1`, respectivamente.

## 13. Integración con Python

El módulo puede ser llamado desde Python utilizando `subprocess`:

```python
import subprocess

estado_gas = 1  # El sistema comienza en aire limpio

def evaluar_gas(lectura):
    global estado_gas

    r = subprocess.run([
        "./evaluar_gas",
        str(lectura),
        str(estado_gas)
    ])

    if r.returncode in (1, 2, 3):
        estado_gas = r.returncode

    return r.returncode
```

### Flujo de integración

1. Python obtiene la lectura del sensor MQ-2.
2. Convierte la lectura y el estado anterior a cadenas mediante `str`.
3. Ejecuta `evaluar_gas` con esos dos argumentos.
4. El programa ARM64 devuelve un código de salida.
5. Python lee ese código en `r.returncode`.
6. Si el código es `1`, `2` o `3`, Python actualiza `estado_gas`.
7. Python utiliza el resultado para decidir qué actuadores activar.

Ejemplo de interpretación:

```python
codigo = evaluar_gas(lectura_mq2)

if codigo == 1:
    pass  # Apagar ventilador y buzzer
elif codigo == 2:
    pass  # Encender solo el ventilador
elif codigo == 3:
    pass  # Encender ventilador y buzzer
```

El estado anterior se conserva entre llamadas para que la histéresis funcione. Si Python no actualizara `estado_gas`, el módulo podría no recibir la información necesaria para saber que ya estaba en peligro.

## 14. Depuración con GDB

GDB permite detener la ejecución en puntos específicos y observar los registros para comprobar cómo trabaja el programa.

Ejemplo de sesión:

```bash
gdb -q ./evaluar_gas
set debuginfod enabled off
break _start
run 620 1
```

Algunos comandos útiles:

| Comando | Utilidad |
| --- | --- |
| `break _start` | Detiene el programa al inicio. |
| `run 620 1` | Ejecuta el programa con una lectura de 620 y estado 1. |
| `x/4gx $sp` | Examina cuatro valores de memoria desde la pila. |
| `info registers x19 x20` | Muestra la lectura y el estado almacenados. |
| `break evaluacion_normal` | Coloca un punto de interrupción en la evaluación normal. |
| `stepi` | Ejecuta una instrucción de máquina. |
| `info registers` | Muestra los registros. |
| `continue` | Continúa la ejecución hasta el siguiente punto de interrupción. |

Para observar la histéresis, también conviene probar:

```gdb
run 299 3
run 500 3
```

El primer caso debe terminar con el código `1`, mientras que el segundo debe terminar con `3`.

## 15. Preguntas frecuentes para la revisión o exposición

**¿Cuál es la responsabilidad de `evaluar_gas.s`?**

Recibir la lectura y el estado anterior, aplicar los umbrales y la histéresis, y devolver un código que representa el estado del sistema.

**¿El módulo lee directamente el sensor MQ-2?**

No. Recibe la lectura como argumento. La obtención de la lectura corresponde a la parte del proyecto que interactúa con el sensor.

**¿Por qué los argumentos deben convertirse a enteros?**

Porque los argumentos de línea de comandos llegan como cadenas. La conversión permite compararlos numéricamente con los umbrales.

**¿Por qué se utiliza `ascii_to_int`?**

Es una subrutina reutilizable que convierte cadenas de dígitos a números y permite detectar entradas no numéricas.

**¿Qué hace `bl`?**

Llama a una subrutina y guarda la dirección de retorno en `x30`.

**¿Cómo regresa `ret`?**

Utiliza la dirección de retorno guardada en `x30`.

**¿Por qué se usan `x19` y `x20` para guardar los datos?**

Porque son registros que deben conservar su valor a través de llamadas a subrutinas, de acuerdo con la convención de llamadas AArch64.

**¿Qué es la histéresis?**

Es la utilización de umbrales diferentes para entrar y salir de un estado. En este módulo se entra en peligro con una lectura de 600 o más y solo se sale cuando la lectura es menor que 300.

**¿Qué ocurre con una lectura de 300 si el estado anterior es 3?**

Permanece en peligro, porque la condición de salida exige un valor estrictamente menor que 300.

**¿Por qué se comprueba primero el umbral de 600?**

Porque cualquier valor igual o mayor que 600 también es igual o mayor que 350. Comprobar primero el umbral superior evita clasificar una lectura peligrosa como precaución.

**¿Qué hace `cmp`?**

Compara dos valores actualizando las banderas del procesador. El resultado de la resta no se guarda.

**¿Cómo termina el programa?**

Coloca el código de salida en `w0`, el número de la llamada `exit` en `x8` y ejecuta `svc #0`.

**¿Cómo recibe Python el resultado?**

Mediante la propiedad `returncode` del objeto que devuelve `subprocess.run`.

**¿Python decide los umbrales?**

No. La comparación de los umbrales está implementada en el módulo ARM64. Python recibe el código y lo utiliza para coordinar las acciones del sistema.

## 16. Posibles modificaciones

Antes de realizar cambios, se puede crear una copia de seguridad:

```bash
cp evaluar_gas.s evaluar_gas.bak
```

Después de modificar el código, se debe volver a compilar y ejecutar las pruebas.

| Modificación solicitada | Cambio propuesto | Prueba | Resultado esperado |
| --- | --- | --- | --- |
| Entrar en peligro desde 650 | Cambiar `UMBRAL_PELIGRO` a `650`. | `620 1` y `650 1` | `2` y `3`. |
| Entrar en precaución desde 400 | Cambiar `UMBRAL_ADVERTENCIA` a `400`. | `380 1` y `400 1` | `1` y `2`. |
| Que 600 exacto no sea peligro | Cambiar `b.ge peligro` por `b.gt peligro`. | `600 1` y `601 1` | `2` y `3`. |
| Salir de peligro por debajo de 250 | Cambiar `UMBRAL_SALIDA` a `250`. | `299 3` y `249 3` | `3` y `1`. |
| Permitir salir con 300 exacto | Cambiar `b.lt aire_limpio` por `b.le aire_limpio`. | `300 3` | `1`. |
| Cambiar el código de error a 9 | Cambiar `ERROR_ARGS` a `9`. | `abc 1` | `9`. |

### Rechazar estados anteriores mayores que 3

La versión actual convierte el estado anterior, pero no valida que esté dentro del intervalo `1` a `3`. Si se desea rechazar valores superiores a 3, se puede agregar después de `mov x20, x0`:

```asm
cmp x20, #3
b.hi error
```

### Agregar un nivel crítico desde 900

Se pueden definir dos constantes:

```asm
.equ UMBRAL_CRITICO, 900
.equ CRITICO, 4
```

Al comienzo de `evaluacion_normal`, antes de comparar con el umbral de peligro, se puede agregar:

```asm
cmp x19, #UMBRAL_CRITICO
b.ge critico
```

Y agregar una etiqueta de salida:

```asm
critico:
    mov w0, #CRITICO
    b salir
```

Si se implementa este nivel, también debe actualizarse la lógica de Python para reconocer el código `4` y actuar en consecuencia.

## 17. Consideraciones y límites de la implementación

- El programa valida la cantidad de argumentos y que ambos puedan convertirse a números enteros.
- La función `ascii_to_int` acepta dígitos decimales; no contempla signos, espacios ni otros formatos.
- La implementación mostrada no valida que la lectura esté dentro del intervalo `0–1023`; ese intervalo aparece como rango esperado de la lectura del MQ-2, pero no se comprueba explícitamente en el código.
- La implementación mostrada tampoco valida que el estado anterior sea únicamente `1`, `2` o `3`. Cualquier estado distinto de `3` sigue la evaluación normal, salvo que se agregue la validación opcional descrita anteriormente.
- La conversión no incluye una comprobación explícita de desbordamiento si se recibe una cadena numérica extremadamente larga.
- El módulo decide y devuelve un estado; la activación física de los actuadores depende de la integración con Python y el hardware.
- Los umbrales son valores definidos por el proyecto. No deben interpretarse por sí solos como límites certificados de seguridad para instalaciones reales.

## 18. Resumen del funcionamiento

El módulo sigue este recorrido:

1. Recibe la lectura actual y el estado anterior como argumentos.
2. Comprueba que se hayan proporcionado los dos datos.
3. Convierte ambas cadenas a números enteros mediante `ascii_to_int`.
4. Comprueba si el estado anterior era peligro para aplicar la histéresis.
5. Si no estaba en peligro, compara la lectura con los umbrales de 600 y 350.
6. Coloca el código correspondiente en `w0`.
7. Termina mediante la llamada al sistema `exit`.
8. Python recibe el código y actualiza el estado y los actuadores correspondientes.

En conclusión, `evaluar_gas.s` concentra la lógica de clasificación del nivel de gas, mientras que `utils.s` proporciona la conversión de texto a número, `Makefile` automatiza la compilación y `test_gas.sh` permite comprobar los casos previstos.
