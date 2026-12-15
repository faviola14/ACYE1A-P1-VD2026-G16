# MODULO 2: Control de Seguridad y Tiempo del Garaje

El modulo timer_garaje.s decide si el porton del garaje debe mantenerse, cerrarse automaticamente o activar una alerta por obstruccion, segun el tiempo transcurrido y la presencia de un vehiculo.

## PARAMETROS

El binario recibe 3 argumentos por linea de comandos (como cadenas ASCII, convertidas con ascii_to_int de la biblioteca comun utils.s)

| Argumento | Posicion | Significado Valores |
|----------|----------|----------------------|
| porton_abierto | primer parametro | porton 0 = cerrado, 1 = abierto
| tiempo | segundo parametro | Segundos transcurridos desde la apertura	entero
| auto_presente | tercer parametro | Presencia de vehiculo/obstruccion 0 = despejado, 1=vehiculo presente

## REGLAS DE DESICION

- Si porton_abierto == 0 se retorna 0 (no hacer nada)
- Si tiempo > 45 y auto_presente == 0 se retorna 1 (cerrar porton)
- Si tiempo > 120 y auto_presente == 1 se retorna 2 (alerta, no cerrar)
- En cualquier otro caso (espera normal y no se hace nada) se retorna 0

## SALIDA

El codigo de retorno se carga en w0 y se finaliza con la syscall exit (mov x8, #93; svc #0).

## REGISTROS USADOS

| Registro | Uso |
|----------|-----|
| x0 | Puntero a cadena ASCII / valor de retorno de ascii_to_int / codigo de retorno final (w0) |
| x1 | Acumulador del entero en ascii_to_int |
| x2 | Constante 10 para multiplicar en ascii_to_int |
| x3 | Caracter leido (byte) y su valor numerico |
| x4 | Temporal en madd |
| x19 | porton_abierto convertido (registro no volatil) |
| x20 | tiempo convertido (registro no volatil) |
| x21 | obstruccion convertida (registro no volatil) |
| x22 | Puntero original a argv[1] |
| x23 | Puntero original a argv[2] |
| x24 | Puntero original a argv[3] |
| x8 | Numero de syscall (93 = exit) |
| sp | Puntero de pila para leer argv |

Se uso x19-x24: son registros no volatiles (callee-saved). Al llamar a ascii_to_int (que usa x0-x3), los valores importantes se conservan en x19-x24 sin riesgo de perderse.


## 3. MEMORIA

| Elemento | Descripcion |
|---|---|
| Pila (stack) | parametros en sp, parametro 1 en [sp,#16], parametro 2 en [sp,#24] y parametro 3 en [sp,#32] |
| .text | Seccion de codigo ejecutable |
| Memoria dinamica | No se usa (sin malloc, sin variables globales) |
| Registros | Toda la logica se maneja en registros |

El programa no reserva memoria dinamica; solo lee la pila y opera en registros.

## FLUJO GENERAL
### Verificacion de argumentos

```

_start:
    ldr x0, [sp] 
    cmp x0, #4  
    b.ne no_actuar  

```

Lee el numero de argumentos de la pila (argc). El programa espera exactamente 4: el nombre del binario + porton_abierto + tiempo + obstruccion. Si no son 4, salta a no_actuar (retorna 0 de forma segura).

Evita que el programa intente leer argumentos que no existen y provoque un error de segmentacion.


### Lectura de punteros a los argumentos

```

    ldr x22, [sp, #16]  // porton
    ldr x23, [sp, #24]  // segundos abierto
    ldr x24, [sp, #32]  // obstruccion
```

 Carga en x22, x23 y x24 los punteros a las cadenas ASCII de cada argumento. En ARM64 Linux, [sp] es argc, [sp,#8] es argv[0] (nombre del programa), [sp,#16] es argv[1], etc.

Por que se usan x22-x24: Son registros no volatiles (callee-saved). Se conservan aunque se llamen subrutinas como ascii_to_int.


### Conversion de ASCII a entero

```

    mov x0, x22 // porton
    bl ascii_to_int
    mov x19, x0

    mov x0, x23 // tiempo
    bl ascii_to_int
    mov x20, x0

    mov x0, x24  // obstruccion
    bl ascii_to_int
    mov x21, x0
```

Llama tres veces a ascii_to_int (definida en utils.s), pasando el puntero en x0. El resultado (entero) se guarda en x19, x20 y x21 (registros no volatiles).

Los argumentos llegan como texto ("50"), no como numero. ascii_to_int recorre los caracteres y acumula resultado = resultado * 10 + digito.

Se usa x19-x21 para conservar los valores convertidos a lo largo de las comparaciones posteriores, sin que se pierdan.


### Regla 1: Porton cerrado

```

    cmp x19, #0
    b.eq no_actuar // mantener estado actual
```

Compara porton_abierto con 0. Si es igual (porton cerrado), salta a no_actuar, que retorna 0.

Si el porton ya esta cerrado, no hay nada que hacer por lo que no se llama a ni cerrar, ni alertar.

### Regla 2: Alerta por obstruccion prolongada

```
    //si tiempo> 120 && obstruccion ==1
	cmp x20, #120
	b.le cond_verdadera //<= 120
	cmp x21, #1
	b.eq alerta //se genera una alerta

```

Primero verifica si tiempo > 120 (si <= 120, salta a la siguiente condicion). Si supera 120, verifica si hay obstruccion (x21 == 1). Si ambas se cumplen, salta a alerta (retorna 2).

Es la condicion mas critica. Si el porton lleva mas de 120 segundos abierto y hay un vehiculo, no se debe cerrar (para no dañarlo) y se activa la alarma.

### Regla 3: Cierre automatico

```
cond_verdadera:
	//si tiempo >45 && obstruccion == 0
	cmp x20, #45
	b.le cond_verdadera_2 //<= 45
	cmp x21, #0
	b.eq cierre //cierra el porton
```

Si el tiempo supera 45 segundos y el acceso esta despejado (x21 == 0), salta a cierre (retorna 1).

Es el cierre automatico normal: el vehiculo ya paso y no hay obstruccion.

### Regla 4: Espera normal

```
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
```

Cubre los casos restantes:

- Si tiempo <= 45 debe esperar (retorna 0).
- Si tiempo > 120 llama a fin (retorna 0, aunque no deberia llegar aqui porque el bloque 5 ya lo atrapo).
- Si esta entre 46 y 120 con vehiculo (x21 == 1) debe esperar (retorna 0).

Son los casos de "mantener el porton abierto sin hacer nada" mientras el vehiculo esta pasando o aun no se cumple el tiempo.


### Etiquetas de retorno

```
no_actuar:
espera:
    mov w0, #0 // retorna 0
    b fin

cierre:
    mov w0, #1 // retorna 1
    b fin

alerta:
    mov w0, #2 // retorna 2
    b fin

fin:
    mov x8, #93
    svc #0
```

Cada etiqueta carga el codigo de retorno en w0 y salta a fin, donde se ejecuta la syscall exit (93). no_actuar y espera comparten el mismo retorno (0), por eso estan juntas.

Se puso b fin en cada etiqueta para evitar que el programa "caiga" de una etiqueta a la siguiente y sobrescriba w0 con otro valor.

### CONDICIONALES USADAS

| Instruccion | Significado | Uso |
|---|---|---|
| b.eq | Branch if equal | porton==0, obstruccion==0, obstruccion==1 |
| b.le | Branch if less or equal | tiempo<=120, tiempo<=45 |
| b.gt | Branch if greater | tiempo>120, tiempo>45 |
| b.ne | Branch if not equal | argc != 4 |
| b | Branch incondicional | Saltos a etiquetas de retorno |
| bl | Branch with link | Llamada a ascii_to_int |
| ret | Retorno de subrutina | Fin de ascii_to_int |
| cbz | Compare and branch if zero | Fin de cadena en ascii_to_int |



### SOBRE utils.s
ascii_to_int convierte una cadena ASCII a entero de 64 bits
- Ignora el terminador \0 (cbz)
- Valida que cada caracter este entre '0' (48) y '9' (57)
- Acumula con madd x1, x1, x2, x3 (x1 = x1*10 + digito)
- Limita el rango a <= 1023 (si excede, retorna -1)
- Retorna el entero en x0.

## INTEGRACION CON PYTHON

El modulo es llamado desde el backend en **casa.py** utilizando subprocess:
```
def decidir_garaje(self):
        abierto = self.estado["porton_abierto"]
        segundos = int(time.monotonic() - self.t_apertura) if abierto else 0
        auto = self.lecturas["auto_presente"]

        codigo = arm("timer_garaje", abierto, segundos, auto)
```

Segun lo que retorne el modulo, se haran diferentes acciones

```
 if codigo not in (0, 1, 2):
            return
        self.estado["codigo_garaje"] = codigo

        if codigo == 1:  //si devuelve 1 el porton se va a cerrar
            self.ser.write(b"PORTON:CERRAR\n")
            self.estado["porton_abierto"] = 0
            self.cambiar("garaje_estado", "Cerrado", f"Cierre automatico a los {segundos} s")
        elif codigo == 2:  //si devuelve dos el estado ALERTA encendera el buzzer y mantendra el porton abierto
            self.cambiar("garaje_estado", "ALERTA", f"Obstruccion por {segundos} s")
        elif abierto:
            self.cambiar("garaje_estado", "Abierto")
```

## EVIDENCIAS GBD

### Enlazamiento

![Enlazamiento](../evidencias/modulos/gdb_garaje_1.png)

### Pruebas
En la terminal 1 se arranca el hilo de qemu, y en una segunda terminal llamamos a gdb para evaluar el hilo actualmente corriendo.


#### ./timer_garaje 1 45 0

![imagen](../evidencias/modulos/gdb_garaje_2.png)

![imagen](../evidencias/modulos/gdb_garaje_3.png)


#### ./timer_garaje 1 50 0

![imagen](../evidencias/modulos/gdb_garaje_4.png)

![imagen](../evidencias/modulos/gdb_garaje_5.png)


#### ./timer_garaje 1 130 1

![imagen](../evidencias/modulos/gdb_garaje_6.png)

![imagen](../evidencias/modulos/gdb_garaje_7.png)