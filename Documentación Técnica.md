# Documentación Técnica

Proyecto 1 «Casa inteligente con módulos ARM» · Arquitectura de Computadores y Ensambladores 1 · Grupo 16


## 1. Diagrama de arquitectura del sistema

La casa inteligente está basada en una arquitectura IoT que integra sensores, actuadores, sistemas embebidos y servicios de software para automatizar y supervisar diferentes funciones de una vivienda.

El Arduino Mega 2560 se encarga de adquirir las lecturas de los sensores, mientras que la Raspberry Pi procesa la información mediante un backend desarrollado en Python y módulos de decisión implementados en ensamblador ARM64.

El sistema utiliza Mosquitto como broker MQTT, MongoDB para el almacenamiento de información y un dashboard web para el monitoreo y control de los dispositivos.

<p align="center">
  <img src="img/Diagrama de arquitectura.png" width="100%" alt="Diagrama de arquitectura">
</p>

<p align="center">
  <em>Figura 1. Arquitectura general del sistema.</em>
</p>

La arquitectura se divide en las siguientes capas:

- **Adquisición:** sensores y Arduino Mega.
- **Procesamiento:** Raspberry Pi, Python y módulos ARM64.
- **Actuación:** LEDs, servomotor, ventilador, bomba y alarma.
- **Comunicación:** USB serial y MQTT.
- **Almacenamiento:** MongoDB.
- **Presentación:** dashboard web.


## 2. Diagrama de conexiones electrónicas

Las conexiones electrónicas se distribuyen entre el Arduino Mega y la Raspberry Pi. El Arduino gestiona la lectura de los sensores y el control de determinados periféricos, mientras que la Raspberry Pi controla los relés y la alarma mediante sus pines GPIO.

Ambos dispositivos se comunican mediante USB serial a 9600 baudios.

<p align="center">
  <img src="img/Diagrama de conexiones electrónicas.png" width="100%" alt="Diagrama de conexiones electrónicas">
</p>

<p align="center">
  <em>Figura 2. Conexiones electrónicas del sistema.</em>
</p>

### Conexiones del Arduino Mega

| Componente | Pines |
| --- | --- |
| Sensor MQ-2 | A0 |
| Sensor de cisterna YL-69 | A1 |
| Sensor de tinaco YL-69 | A2 |
| Sensor LDR | A3 |
| Sensor DHT11 | D6 |
| Sensor ultrasónico | TRIG D7, ECHO D8 |
| Servomotor | D9 |
| Iluminación exterior (5 LEDs) | D10 |
| RFID RC522 | RST 5, SS 53, SCK 52, MOSI 51, MISO 50 |
| Pantalla LCD I2C | SDA 20, SCL 21 |

### Conexiones de la Raspberry Pi

| Componente | GPIO BCM | Pin físico |
| --- | --- | --- |
| Buzzer | GPIO17 | 11 |
| Relé del ventilador | GPIO27 | 13 |
| Relé de la bomba | GPIO22 | 15 |
| Arduino Mega | USB serial | USB |

El diagrama representa las conexiones de señal de los componentes. La alimentación, resistencias y etapas de potencia dependen del montaje electrónico de la maqueta.


## 3. Diagrama de flujo de datos

El flujo de datos inicia con las lecturas obtenidas por los sensores. El Arduino Mega transmite esta información a la Raspberry Pi, donde el backend procesa los datos y ejecuta los módulos ARM64 correspondientes.

Los resultados determinan las acciones de los actuadores. Posteriormente, la información se publica mediante MQTT y se almacena en MongoDB para su consulta desde el dashboard.

<p align="center">
  <img src="img/Diagrama de flujo de datos.png" width="100%" alt="Diagrama de flujo de datos">
</p>

<p align="center">
  <em>Figura 3. Flujo de datos del sistema.</em>
</p>

El proceso se divide en las siguientes etapas:

1. Los sensores obtienen información del entorno.
2. El Arduino Mega transmite las lecturas mediante comunicación serial.
3. Python recibe y procesa la información.
4. Los módulos ARM64 generan códigos de retorno para las decisiones automáticas.
5. Se ejecutan las acciones correspondientes sobre los actuadores.
6. MQTT distribuye las lecturas y estados del sistema.
7. MongoDB almacena la información histórica.
8. El dashboard presenta la información y permite enviar órdenes manuales.


## 4. Documentación de los subsistemas

### 4.1. Monitoreo ambiental

Utiliza un sensor DHT11 conectado al Arduino Mega para medir la temperatura y humedad de la vivienda. Las lecturas se envían cada dos segundos a la Raspberry Pi para su procesamiento y visualización.

El sistema contempla estados normales, advertencias desde los 30 °C y emergencias desde los 35 °C.

### 4.2. Monitoreo de cisterna y tinaco

Utiliza dos sensores YL-69 conectados a los pines A1 y A2 del Arduino Mega. Estos proporcionan información sobre los niveles de agua disponibles en ambos depósitos.

Las lecturas se utilizan para determinar cuándo es necesario activar o desactivar la bomba de agua.

### 4.3. Iluminación exterior

Utiliza un sensor LDR conectado al pin A3 para medir la luminosidad ambiental y cinco LEDs para representar la iluminación exterior.

El módulo ARM64 `control_luz` compara la lectura con un umbral de 400.

- Lectura menor o igual a 400: encender luces.
- Lectura mayor a 400: apagar luces.

El firmware del Arduino controla la iluminación mediante el pin D10 y permite recibir órdenes manuales desde el backend.

### 4.4. Control del garaje

Utiliza un sensor ultrasónico para detectar vehículos u obstáculos y un servomotor conectado al pin D9 para abrir o cerrar el portón.

El módulo ARM64 `timer_garaje` evalúa el tiempo de apertura y la presencia detectada para determinar el cierre automático o generar una advertencia.

### 4.5. Ventilación

Controla un ventilador mediante un relé conectado al GPIO27 de la Raspberry Pi.

Su funcionamiento depende de las condiciones ambientales y los estados de detección de gas. También admite control manual, respetando las condiciones de seguridad.

### 4.6. Llenado automático de agua

El módulo ARM64 `control_bomba` analiza las lecturas de la cisterna y el tinaco para determinar si debe activarse la bomba.

La bomba se activa cuando el nivel de la cisterna es igual o superior a 700 y el nivel del tinaco es igual o inferior a 300.

El control se realiza mediante un relé conectado al GPIO22 de la Raspberry Pi.

### 4.7. Detección de gas y humo

Utiliza un sensor MQ-2 conectado al pin A0 del Arduino Mega.

El módulo ARM64 de gas clasifica las lecturas en tres estados: normal, advertencia y emergencia. Dependiendo del resultado, el sistema puede activar la ventilación y la alarma sonora.

### 4.8. Panel de visualización local

Utiliza una pantalla LCD de 16x2 caracteres conectada al Arduino Mega mediante comunicación I2C, con dirección `0x27`.

Permite mostrar mensajes informativos, estados del garaje y resultados de acceso mediante RFID.

### 4.9. Alarma sonora

Utiliza un buzzer conectado al GPIO17 de la Raspberry Pi.

Se activa ante condiciones de emergencia por gas o temperatura, además de determinadas advertencias relacionadas con el garaje.

### 4.10. Control de acceso RFID

Utiliza un lector RFID RC522 conectado al Arduino Mega mediante comunicación SPI.

El identificador UID de cada tarjeta se transmite a la Raspberry Pi, donde se verifica si cuenta con autorización.

El sistema permite o deniega el acceso, actualiza la pantalla LCD y registra el evento en MongoDB.

### 4.11. Comunicación MQTT

Utiliza Eclipse Mosquitto como broker para intercambiar información entre el backend y el dashboard.

Permite publicar lecturas de sensores, estados de actuadores y recibir comandos de control mediante un modelo de publicación y suscripción.

### 4.12. Almacenamiento en MongoDB

Se encarga de almacenar las lecturas de los sensores, eventos, comandos, usuarios RFID, registros de acceso y estados del sistema.

La información permite consultar el historial de funcionamiento de la casa inteligente mediante el backend y la API REST.

### 4.13. Dashboard web

Es la interfaz gráfica que permite monitorear y controlar la casa inteligente.

Presenta las lecturas de los sensores, estados de los actuadores, alertas e información histórica. También permite enviar órdenes manuales a los actuadores habilitados.

La comunicación en tiempo real se realiza mediante MQTT, mientras que las consultas históricas y la gestión RFID utilizan la API REST.

### Integración de los subsistemas

Todos los subsistemas trabajan de manera coordinada mediante el backend desarrollado en Python, que integra la comunicación con el Arduino Mega, la ejecución de los módulos ARM64, el control de los actuadores y la comunicación con MQTT y MongoDB.


## 5. Comunicación MQTT: broker y tópicosTópicos MQTT

### Rol de MQTT en el sistema

MQTT es el bus central de mensajería de la casa inteligente. Todas las lecturas de sensores, los estados de actuadores, las alertas y los comandos remotos pasan por el broker Mosquitto. El dashboard no consulta directamente al script que controla el hardware: se comunica con él únicamente a través de tópicos.

| Componente | Cliente MQTT | Conexión | Qué publica | A qué se suscribe |
|---|---|---|---|---|
| Raspberry Pi (script Python) | `paho-mqtt` | `mqtt://localhost:1883` | `casa/sensores/*`, `casa/actuadores/*`, `casa/estado/*` | `casa/control/#` |
| Dashboard web | `mqtt.js` | `ws://IP_RPI:9001` | `casa/control/*` | `casa/#` |
| Backend (persistencia) | `paho-mqtt` | `mqtt://localhost:1883` | nada | `casa/#` |

### Configuración del broker

Broker **Mosquitto** ejecutándose de forma local en la Raspberry Pi. Archivo `/etc/mosquitto/conf.d/casa.conf`:

```conf
# Para Python (paho-mqtt) y para el backend
listener 1883
protocol mqtt

# Para el dashboard en el navegador (mqtt.js por WebSockets)
listener 9001
protocol websockets

# Sin usuario/contraseña: solo para la red de la maqueta
allow_anonymous true
```

| Puerto | Protocolo | Usado por |
|---|---|---|
| 1883 | MQTT sobre TCP | Script Python de la Raspberry y backend |
| 9001 | MQTT sobre WebSockets | Dashboard en el navegador (`mqtt.js`) |

Después de copiar el archivo se reinicia el servicio:

```bash
sudo systemctl restart mosquitto
sudo systemctl status mosquitto
```

### Estructura de los tópicos

Todos los tópicos siguen la jerarquía `casa/<grupo>/<nombre>`, con un tópico individual por variable:

| Grupo | Contenido | Dirección |
|---|---|---|
| `casa/sensores/` | Lecturas de sensores | Raspberry Pi → broker |
| `casa/actuadores/` | Estado actual de cada actuador | Raspberry Pi → broker |
| `casa/estado/` | Estados del sistema y de los subsistemas | Raspberry Pi → broker |
| `casa/control/` | Comandos remotos | Dashboard → broker → Raspberry Pi |

#### Convención de payloads

- **Valores simples** (lecturas y estados): texto plano, por ejemplo `24.3` o `VENTILACION_ON`.
- **Datos estructurados** (RFID, modos y comandos): JSON.
- Los niveles de los sensores analógicos (cisterna, tinaco, luz y gas) son enteros de 0 a 1023, rango del ADC de 10 bits del Arduino.

### Telemetría de sensores

Dirección: Raspberry Pi → broker → backend (MongoDB) y dashboard.

| Tópico | Payload | Ejemplo | Descripción |
|---|---|---|---|
| `casa/sensores/temperatura` | Decimal, °C | `24.3` | Temperatura ambiental (DHT11/DHT22) |
| `casa/sensores/humedad_ambiente` | Decimal, % | `55.0` | Humedad ambiental (DHT11/DHT22) |
| `casa/sensores/nivel_cisterna` | Entero 0–1023 | `700` | Nivel de agua de la cisterna (YL-69). A mayor valor, más agua |
| `casa/sensores/nivel_tinaco` | Entero 0–1023 | `250` | Nivel de agua del tinaco (YL-69). A mayor valor, más agua |
| `casa/sensores/luz` | Entero 0–1023 | `650` | Luz ambiental (LDR) |
| `casa/sensores/gas` | Entero 0–1023 | `180` | Nivel de gas o humo (MQ-2/MQ-135) |
| `casa/sensores/auto_presente` | `0` o `1` | `1` | Presencia de vehículo en el garaje (`1` = obstrucción) |
| `casa/sensores/rfid` | JSON | ver abajo | Intento de acceso con tarjeta (se publica solo al acercar una) |

Payload de `casa/sensores/rfid`:

```json
{"uid": "A1B2C3D4", "usuario": "Tarjeta autorizada", "resultado": "ACCESO_CONCEDIDO"}
```

`resultado` toma el valor `ACCESO_CONCEDIDO` o `ACCESO_DENEGADO`.

### Estado de actuadores y subsistemas

Dirección: Raspberry Pi → broker → backend y dashboard. Estos mensajes se publican con la bandera **retain** (ver sección 7).

| Tópico | Valores posibles | Descripción |
|---|---|---|
| `casa/actuadores/ventilador` | `VENTILACION_OFF`, `VENTILACION_ON`, `VENTILACION_MANUAL`, `VENTILACION_EMERGENCIA` | Estado del ventilador |
| `casa/actuadores/luces` | `ON`, `OFF` | Iluminación exterior |
| `casa/actuadores/garaje` | `Cerrado`, `Abierto`, `ALERTA` | Portón del garaje (`ALERTA` = obstrucción prolongada) |
| `casa/actuadores/alarma` | `ALARMA_OFF`, `ALARMA_ON` | Buzzer |
| `casa/actuadores/bomba` | `ON`, `OFF` | Bomba de agua |
| `casa/estado/global` | `NORMAL`, `ADVERTENCIA`, `EMERGENCIA` | Estado global de la casa |

#### Tópicos adicionales

Además de los tópicos mínimos del enunciado, el dashboard necesita conocer el estado de algunos subsistemas que no vienen en ellos:

| Tópico | Valores posibles | Descripción |
|---|---|---|
| `casa/estado/gas` | `GAS_NORMAL`, `GAS_ADVERTENCIA`, `GAS_EMERGENCIA` | Clasificación devuelta por `evaluar_gas` |
| `casa/estado/cisterna` | `VACIO`, `LLENO`, `INTERMEDIO` | Clasificación del nivel de la cisterna |
| `casa/estado/tinaco` | `VACIO`, `LLENO`, `INTERMEDIO` | Clasificación del nivel del tinaco |
| `casa/estado/modos` | JSON | Modo actual de los subsistemas que lo permiten |

Payload de `casa/estado/modos`:

```json
{"luces": "AUTOMATICO", "ventilador": "AUTOMATICO"}
```

### Comandos de control

Dirección: dashboard → broker → Raspberry Pi. El script de la Raspberry se suscribe a `casa/control/#`, ejecuta la acción física y publica el nuevo estado en `casa/actuadores/*` y `casa/estado/modos`.

| Tópico | Payload | Descripción |
|---|---|---|
| `casa/control/manual` | `{"dispositivo": "luces", "modo": "MANUAL"}` | Cambia un subsistema entre `AUTOMATICO` y `MANUAL` |
| `casa/control/remoto` | `{"dispositivo": "ventilador", "accion": "ON"}` | Enciende (`ON`) o apaga (`OFF`) un actuador |

Valores de `dispositivo`: `luces` o `ventilador`. El garaje no tiene comandos: opera exclusivamente de forma automática.

#### Reglas de validación

El dashboard deshabilita los botones, pero la Raspberry Pi **valida de nuevo** cada comando recibido y lo ignora si no corresponde:

| Comando | Se ejecuta solo si |
|---|---|
| `remoto` sobre `luces` | El modo de las luces es `MANUAL` |
| `remoto` sobre `ventilador` | El modo del ventilador es `MANUAL` y no hay una emergencia activa (por gas o temperatura) |

### Parámetros de entrega

| Parámetro | Valor | Motivo |
|---|---|---|
| QoS | 0 (como máximo una vez) | Las lecturas se repiten periódicamente, así que perder un mensaje no afecta, y la red de la maqueta es local |
| Retain | Activo en `casa/actuadores/*` y `casa/estado/*` | El dashboard recibe el último estado apenas se conecta, sin esperar al siguiente cambio |
| Retain | Inactivo en `casa/sensores/*` y `casa/control/*` | Una lectura vieja o un comando viejo no deben reaplicarse al reconectar |
| Frecuencia de telemetría | Definida por el equipo (ej. cada 2 s) | El backend guarda cada sensor como máximo cada 5 s para no saturar la base de datos |

### Relación con MongoDB Atlas

El backend se suscribe a `casa/#` y guarda los mensajes según su tópico:

| Tópicos | Colección | Notas |
|---|---|---|
| `casa/sensores/` (temperatura, humedad, niveles, luz y gas) | `sensor_readings` | Documento con `timestamp`, `source` y `value` |
| `casa/sensores/rfid` | `rfid_access` | UID, usuario, resultado y marca de tiempo |
| `casa/actuadores/*` y `casa/estado/*` | `events` y `system_status` | Se registra un evento solo cuando el valor **cambia**; `system_status` guarda el último estado |
| `casa/control/*` | `commands` | Cada orden enviada desde el dashboard |

### Pruebas del broker

Con las herramientas de línea de comandos de Mosquitto:

```bash
# Escuchar todos los tópicos de la casa
mosquitto_sub -h localhost -t "casa/#" -v

# Simular un comando del dashboard
mosquitto_pub -h localhost -t casa/control/manual -m '{"dispositivo":"luces","modo":"MANUAL"}'
mosquitto_pub -h localhost -t casa/control/remoto -m '{"dispositivo":"luces","accion":"ON"}'
```

Para validar el listener de WebSockets se usa MQTTX conectándose a `ws://IP_DE_LA_RASPBERRY:9001` y suscribiéndose a `casa/#`.

## 6. Modelo y Colecciones de MongoDB Atlas

### Rol de la base de datos

MongoDB Atlas guarda el historial de la casa inteligente para que el sistema sea trazable y auditable: lecturas de sensores, eventos, comandos remotos, accesos RFID, las tarjetas autorizadas y el último estado de cada subsistema. Además alimenta las gráficas, las tablas de historial y la carga inicial del dashboard.

| Elemento | Detalle |
|---|---|
| Servicio | MongoDB Atlas (clúster gratuito M0) |
| Driver | `pymongo`, con `tz_aware=True` |
| Conexión | Cadena en la variable de entorno `MONGO_URI` (archivo `.env`, fuera del repositorio) |
| Base de datos | Nombre en la variable `MONGO_DB` |
| Quién escribe | Script principal de la Raspberry Pi, a través de la clase `BaseDatos` (`db.py`) |
| Quién lee | Script principal (validación RFID y regla de ventilación) y el backend Flask del dashboard |

El navegador **nunca** se conecta a Atlas. El dashboard consulta únicamente al backend Flask, que es quien tiene la cadena de conexión.

### Resumen de colecciones

| Colección | Contenido | Escribe | Lee | Uso en el dashboard |
|---|---|---|---|---|
| `sensor_readings` | Lecturas numéricas de los sensores | Raspberry Pi | Flask | Gráficas históricas |
| `events` | Cambios de estado y alertas | Raspberry Pi | Flask | Tabla de eventos y alertas |
| `commands` | Órdenes recibidas desde el dashboard y su resultado | Raspberry Pi | Flask | Tabla de comandos remotos |
| `rfid_access` | Intentos de acceso con tarjeta | Raspberry Pi | Flask | Tabla de accesos RFID |
| `rfid_users` | Tarjetas autorizadas | Flask (CRUD del dashboard) | Raspberry Pi y Flask | Gestión de tarjetas |
| `system_status` | Último estado completo de la casa | Raspberry Pi | Raspberry Pi y Flask | Estado inicial al abrir o recargar |

### Campos comunes

Todo documento de las colecciones históricas incluye:

| Campo | Tipo | Descripción |
|---|---|---|
| `timestamp` | `Date` (UTC) | Fecha y hora exacta del registro. Si el documento no la trae, `BaseDatos.insertar` la agrega |
| `source` | string | Sensor, actuador o módulo que originó el registro |
| `value` o `status` | número o string | Valor medido o estado resultante |

La API convierte los `Date` a cadenas ISO 8601 al enviarlos al navegador.

### Detalle de cada colección

#### `sensor_readings`

Una lectura por sensor, guardada cada `SEGUNDOS_GUARDAR_LECTURAS` (definido en `config.py`).

| Campo | Tipo | Descripción |
|---|---|---|
| `timestamp` | Date | Momento de la lectura |
| `source` | string | `temperatura`, `humedad`, `gas`, `luz`, `cisterna` o `tinaco` |
| `value` | número | Decimal para temperatura y humedad; entero (0–1023) para los demás |

```json
{ "timestamp": "2026-12-15T18:30:00Z", "source": "gas", "value": 180 }
```

La presencia de vehículo (`auto_presente`) no se guarda aquí: viaja por MQTT y su efecto queda en `events` y `system_status`.

Los nombres de `source` difieren de los tópicos MQTT (`humedad` frente a `casa/sensores/humedad_ambiente`, `cisterna` frente a `nivel_cisterna`). La ruta `/api/readings` traduce `humedad_ambiente` a `humedad`.

#### `events`

Se registra un evento **cada vez que cambia** un estado (función `cambiar` del script principal). No se guardan los cambios de modo (`modo_luces` y `modo_ventilador`).

| Campo | Tipo | Descripción |
|---|---|---|
| `timestamp` | Date | Momento del cambio |
| `source` | string | Estado que cambió (ver tabla) |
| `status` | string | Nuevo valor del estado |
| `detalle` | string | Contexto: lectura o condición que lo provocó |

Valores de `source` y sus estados:

| `source` | Valores de `status` |
|---|---|
| `estado_global` | `NORMAL`, `ADVERTENCIA`, `EMERGENCIA` |
| `gas_estado` | `GAS_NORMAL`, `GAS_ADVERTENCIA`, `GAS_EMERGENCIA` |
| `ambiente_estado` | `NORMAL`, `ADVERTENCIA`, `EMERGENCIA` |
| `ventilacion_estado` | `VENTILACION_OFF`, `VENTILACION_ON`, `VENTILACION_MANUAL`, `VENTILACION_EMERGENCIA` |
| `luces_estado` | `ON`, `OFF` |
| `garaje_estado` | `Cerrado`, `Abierto`, `ALERTA` |
| `alarma_estado` | `ALARMA_ON`, `ALARMA_OFF` |
| `bomba_estado` | `ON`, `OFF` |
| `cisterna_estado`, `tinaco_estado` | `VACIO`, `LLENO` |

```json
{ "timestamp": "2026-12-15T18:31:10Z", "source": "gas_estado",
  "status": "GAS_EMERGENCIA", "detalle": "lectura 640" }
```

#### `commands`

Cada orden recibida por `casa/control/manual` o `casa/control/remoto`, incluso las rechazadas. La Raspberry Pi registra la orden y el resultado de su validación.

| Campo | Tipo | Descripción |
|---|---|---|
| `timestamp` | Date | Momento de recepción |
| `source` | string | Siempre `dashboard` |
| `comando` | objeto | Tópico recibido y su contenido (`topic`, `dispositivo` o `subsistema`, `modo` o `accion`) |
| `resultado` | string | `EJECUTADO` o `RECHAZADO` |

```json
{ "timestamp": "2026-12-15T18:35:02Z", "source": "dashboard",
  "comando": { "topic": "casa/control/remoto", "dispositivo": "ventilador", "accion": "ON" },
  "resultado": "RECHAZADO" }
```

Un comando se rechaza si el modo del subsistema no es `MANUAL`, o si se intenta controlar el ventilador durante una emergencia. En `commands` el dato y el estado están en `comando` y `resultado`; la ruta `/api/commands` los presenta al dashboard como `source` y `status`.

#### `rfid_access`

Un documento por cada tarjeta acercada al lector, autorizada o no.

| Campo | Tipo | Descripción |
|---|---|---|
| `timestamp` | Date | Momento del intento |
| `source` | string | Siempre `rfid` |
| `uid` | string | Identificador de la tarjeta, en hexadecimal mayúsculas |
| `usuario` | string | Nombre asociado en `rfid_users`; vacío si la tarjeta no existe |
| `status` | string | `ACCESO_CONCEDIDO` o `ACCESO_DENEGADO` |
| `porton_abierto` | 0 o 1 | Estado del portón después de procesar el intento |

```json
{ "timestamp": "2026-12-15T18:40:00Z", "source": "rfid", "uid": "A1B2C3D4",
  "usuario": "Tarjeta autorizada", "status": "ACCESO_CONCEDIDO", "porton_abierto": 1 }
```

#### `rfid_users`

Lista de tarjetas con permiso. Se administra desde el dashboard (funcionalidad opcional de gestión RFID) con las rutas `/api/tarjetas`.

| Campo | Tipo | Descripción |
|---|---|---|
| `uid` | string | Hexadecimal en mayúsculas, de 4 a 20 caracteres (se valida con una expresión regular) |
| `nombre` | string | Nombre del usuario, máximo 40 caracteres |
| `activo` | boolean | `false` revoca la tarjeta sin borrarla |

```json
{ "uid": "A1B2C3D4", "nombre": "Tarjeta autorizada", "activo": true }
```

Una tarjeta concede acceso solo si existe en esta colección y `activo` es verdadero. Si no hay conexión con Atlas, la Raspberry usa una copia local de las tarjetas cargada al iniciar (`tarjetas_cache`), para que el portón siga funcionando.

#### `system_status`

Contiene **un único documento** con `_id: "casa"`, que se actualiza (`upsert`) cada vez que cambia algún estado y de forma periódica con cada guardado de lecturas.

| Grupo | Campos |
|---|---|
| Lecturas | `gas`, `cisterna`, `tinaco`, `luz`, `temperatura`, `humedad`, `auto_presente` |
| Estados de subsistemas | `estado_global`, `gas_estado`, `ambiente_estado`, `cisterna_estado`, `tinaco_estado`, `bomba_estado`, `luces_estado`, `ventilacion_estado`, `garaje_estado`, `alarma_estado` |
| Modos | `modo_luces`, `modo_ventilador` |
| Datos auxiliares | `codigo_gas`, `codigo_garaje`, `porton_abierto`, `ventilador_encendido` |
| Control | `timestamp` |

```json
{ "_id": "casa", "estado_global": "NORMAL", "gas_estado": "GAS_NORMAL",
  "ambiente_estado": "NORMAL", "temperatura": 24.3, "gas": 180,
  "modo_luces": "AUTOMATICO", "garaje_estado": "Cerrado",
  "timestamp": "2026-12-15T18:45:00Z" }
```

Esta colección cumple dos funciones:

1. **Estado inicial del dashboard.** Al abrir o recargar la página, la ruta `/api/estado` devuelve este documento y la interfaz se pinta sin esperar los mensajes MQTT.
2. **Regla de ventilación.** El enunciado exige que la decisión de apagar el ventilador, cuando la temperatura sigue alta, se base en el último estado guardado y no en umbrales. El script consulta `ambiente_estado` de este documento (`ultimo_estado_ambiente`).

### Flujo de escritura y lectura

```text
Sensores → Arduino → serie → script Python → decisión ARM64 → actuadores
                                   │
                                   ├─ MQTT (tiempo real hacia el dashboard)
                                   └─ cola en memoria → hilo de escritura → MongoDB Atlas
                                                                              │
                          Dashboard (navegador) ← API Flask (solo lectura) ←──┘
```

- **Escritura asíncrona.** `BaseDatos` guarda cada operación en una cola (`queue.Queue`, máximo 2000) y un hilo en segundo plano las envía a Atlas. Así, una conexión lenta o caída no detiene el ciclo de control, que depende de la lectura serial y de los binarios ARM64.
- **Pérdida controlada.** Si la cola se llena (sin internet por mucho tiempo), los registros nuevos se descartan. Los errores de guardado se imprimen como máximo cada 30 segundos.
- **Lecturas síncronas con respaldo.** La validación RFID y la consulta de `ambiente_estado` leen directamente de Atlas. Si falla, usan la copia local de tarjetas o el estado en memoria.
- **Sin base de datos.** Si falta `MONGO_URI`, el sistema funciona igual, pero no guarda historial y rechaza todas las tarjetas RFID (no hay a quién consultar).

### Rutas del backend que consultan MongoDB

| Ruta | Colección | Descripción |
|---|---|---|
| `GET /api/estado` | `system_status` | Estado inicial del dashboard |
| `GET /api/readings?source=&limit=` | `sensor_readings` | Últimas lecturas de un sensor, de la más antigua a la más nueva |
| `GET /api/lecturas?source=&horas=` | `sensor_readings` | Lecturas de las últimas horas (máximo 48 h y 720 puntos) |
| `GET /api/events?limit=` | `events` | Eventos más recientes |
| `GET /api/commands?limit=` | `commands` | Comandos más recientes |
| `GET /api/rfid?limit=` | `rfid_access` | Accesos más recientes |
| `GET /api/historial/<colección>` | `events`, `commands` o `rfid_access` | Últimos 50 registros |
| `GET`, `POST`, `PATCH`, `DELETE /api/tarjetas` | `rfid_users` | Gestión de tarjetas |

Todas las consultas ordenan por `timestamp` descendente y limitan la cantidad de resultados. Los parámetros se validan (fuentes permitidas, colecciones permitidas, límites mínimos y máximos).

## 7. Justificación de las decisiones de diseño

### Módulo de Gas

- El programa valida la cantidad de argumentos y que ambos puedan convertirse a números enteros.
- La función `ascii_to_int` acepta dígitos decimales; no contempla signos, espacios ni otros formatos.
- La implementación mostrada no valida que la lectura esté dentro del intervalo `0–1023`; ese intervalo aparece como rango esperado de la lectura del MQ-2, pero no se comprueba explícitamente en el código.
- La implementación mostrada tampoco valida que el estado anterior sea únicamente `1`, `2` o `3`. Cualquier estado distinto de `3` sigue la evaluación normal, salvo que se agregue la validación opcional descrita anteriormente.
- La conversión no incluye una comprobación explícita de desbordamiento si se recibe una cadena numérica extremadamente larga.
- El módulo decide y devuelve un estado; la activación física de los actuadores depende de la integración con Python y el hardware.
- Los umbrales son valores definidos por el proyecto. No deben interpretarse por sí solos como límites certificados de seguridad para instalaciones reales.

### Módulo de Garage

- **El módulo es una función pura.** No guarda estado entre ejecuciones: todo lo que necesita (si está abierto, el tiempo y la presencia) llega por argumentos. Es Python quien lleva la cuenta de los segundos.
- **Estado seguro por defecto.** Ante `argc` incorrecto o portón cerrado devuelve 0, que no mueve el servomotor ni activa el buzzer. Con una obstrucción posible, nunca se ordena cerrar por un error.
- **La alarma tiene prioridad sobre el cierre.** Se evalúa primero para que un vehículo presente nunca provoque un cierre.
- **Alerta reversible.** Cuando el vehículo se retira, el mismo módulo devuelve 1, lo que cierra el portón y desactiva la alarma sin intervención manual.

### Módulo de Iluminación

- **Entrada inválida conserva el estado.** Ante datos corruptos el módulo devuelve 0 («sin decisión») y Python mantiene las luces como estaban. Es distinto del módulo de la bomba, donde un dato inválido apaga el actuador por seguridad. Aquí encender o apagar por un dato corrupto produciría parpadeos sin ningún beneficio.
- **Un código extra fuera del enunciado.** El enunciado define solo los códigos 1 y 2. El 0 es una adición para los errores, y el código de integración lo trata de forma segura.
- **Sin histéresis.** El módulo tiene un único argumento y no conoce el estado anterior, así que con un nivel de luz que oscile alrededor de 400 las luces pueden parpadear.
- **Polaridad del sensor.** El módulo asume que un valor menor significa menos luz. Según cómo se conecte el divisor de voltaje del LDR, la lectura puede salir al revés; en ese caso hay que invertir el cálculo en el Arduino antes de enviarla (por ejemplo `1023 - lectura`). Si no, la lógica queda invertida.
- **Umbral fijo.** `UMBRAL_NOCHE` está en `.equ`, así que cambiarlo requiere recompilar. Debe calibrarse con la iluminación real donde esté la maqueta.

### Módulo de Bomba de Agua

**Modo seguro por defecto.** Ante cualquier dato inválido el módulo apaga la bomba. Una bomba apagada por error es menos grave que una que trabaja en seco o desborda el tinaco.
- **Sin histéresis.** El módulo recibe solo dos argumentos y no conoce su estado anterior, así que enciende cuando el tinaco está en `<= 300` y devuelve 2 apenas el nivel supera 300. Por eso los ciclos de bombeo son cortos, algo que el propio enunciado reconoce al decir que no es obligatorio mostrar la bomba en el dashboard. Si se quisiera llenar hasta `UMBRAL_LLENO`, haría falta un tercer argumento con el estado actual de la bomba, como hace `evaluar_gas` con la alarma, pero el enunciado fija la firma con dos argumentos.
- **Pausa de seguridad entre ciclos.** El subsistema 6 la exige. Es una espera por tiempo, no una comparación de umbrales, y la implementa Python. Conviene confirmar con el auxiliar que esto es válido.
- **Polaridad del sensor.** El módulo asume que un valor mayor significa más agua. Los YL-69 suelen dar valores menores con más humedad, así que el Arduino o Python deben convertir la lectura (por ejemplo `1023 - lectura`) antes de llamar al módulo. Si no, la lógica queda invertida.
- **Umbrales fijos.** Están en `.equ`, así que cambiarlos requiere recompilar. Deben calibrarse con los recipientes reales de la maqueta.

### MongoDB

- **Un documento por evento o lectura.** Facilita filtrar por `source` y por rango de tiempo, y ordenar por `timestamp`.
- **Un solo documento de estado.** Con `_id` fijo y `upsert`, `system_status` no crece con el tiempo y se lee en una consulta.
- **Registrar solo cambios en `events`.** Evita llenar la colección con el mismo estado repetido en cada ciclo.
- **Fechas como `Date`.** Permite filtrar y ordenar por rango de tiempo directamente en MongoDB.
- **Cadena de conexión en `.env`.** La clave no queda en el repositorio ni llega al navegador.
- **Registro de comandos en la Raspberry.** Es quien valida y ejecuta cada orden, así que el resultado (`EJECUTADO` o `RECHAZADO`) queda guardado junto con ella.

### MQTT

- **Un tópico por variable.** Cada sensor y actuador tiene su propio tópico, lo que permite suscribirse solo a lo necesario y que el dashboard actualice cada indicador de forma independiente.
- **Dos listeners.** Python y el backend usan MQTT sobre TCP (1883), mientras que los navegadores solo pueden usar WebSockets (9001).
- **Mensajes retenidos en los estados.** Así el dashboard muestra la situación real de la casa desde el primer instante.
- **Validación doble de los comandos.** El dashboard bloquea los controles y la Raspberry Pi vuelve a validar, de modo que un cliente MQTT cualquiera no puede saltarse el bloqueo por emergencia.
- **Sin autenticación.** `allow_anonymous true` es aceptable porque el broker solo se usa en la red local de la maqueta, y el control desde fuera de la red está fuera del alcance del proyecto. Los puertos 1883 y 9001 no deben exponerse a internet. Como mejora opcional se pueden agregar usuario y contraseña con `password_file`.

## 8. Integración entre Python y ARM64

Las decisiones de los subsistemas de gas, iluminación, garaje y agua las toman 4 programas en ensamblador ARM64. Python (`backend/casa.py`) solo lee los sensores, ejecuta el módulo, lee su código de retorno y aplica la acción.

### Flujo de cada decisión

1. El Arduino Mega lee los sensores y manda una línea por dato a la Raspberry Pi por USB (9600 baudios), por ejemplo `GAS:373` o `AGUA,820,180`.
2. `casa.py` guarda la última lectura de cada sensor.
3. Cada segundo, `casa.py` ejecuta el binario ARM64 del subsistema con las lecturas como argumentos de texto.
4. El módulo ARM64 compara con sus umbrales y termina con un código de salida (registro `w0`).
5. `casa.py` lee ese código y enciende o apaga el actuador correspondiente.
6. Si el estado cambió, `casa.py` lo publica por MQTT y lo guarda en MongoDB Atlas.

### La llamada desde Python

Toda la comunicación pasa por la función `arm()` de `casa.py`:

```python
def arm(nombre, *argumentos):
    """Ejecuta backend/bin/<nombre> y devuelve su código de salida (w0).
    Devuelve -1 si el módulo todavía no está compilado."""
    binario = config.BIN / nombre
    if not binario.exists():
        return -1
    comando = [str(binario)] + [str(a) for a in argumentos]
    return subprocess.run(comando, timeout=2).returncode
```

- `subprocess.run` ejecuta el binario como un programa aparte y espera a que termine.
- Los argumentos viajan como texto (`"373"`); el módulo los convierte a entero con la subrutina `ascii_to_int` de `utils.s`.
- `.returncode` es el valor que el módulo dejó en `w0` antes de la llamada al sistema `exit` (`mov x8, #93` y `svc #0`).
- El `timeout=2` evita que un módulo trabado detenga toda la casa. Si el binario no existe, `arm()` devuelve -1 y ese subsistema no actúa.

### Contrato de cada módulo

| Módulo | Invocación | Códigos de retorno | Acción en Python |
|---|---|---|---|
| `evaluar_gas` | `evaluar_gas <lectura> <estado_anterior>` | 1 aire limpio, 2 precaución, 3 peligro, 0 error | 1: ventilador y buzzer apagados; 2: ventilador encendido; 3: ventilador y buzzer encendidos |
| `control_luz` | `control_luz <nivel_ldr>` | 1 encender, 2 apagar, 0 error | Luces encendidas o apagadas (GPIO23 de la Pi y `LUZ:ON`/`LUZ:OFF` al pin 10 del Mega) |
| `timer_garaje` | `timer_garaje <porton> <segundos> <auto>` | 0 esperar, 1 cerrar, 2 alerta | 1: manda `PORTON:CERRAR` al Mega; 2: estado ALERTA y alarma |
| `control_bomba` | `control_bomba <cisterna> <tinaco>` | 1 encender, 2 apagar | 1: bomba encendida, respetando la pausa de seguridad; cualquier otro: bomba apagada |

Un código fuera de lo esperado (error o -1) nunca enciende nada: `casa.py` deja el actuador como estaba o lo apaga, según el caso.

### Ejemplo completo: gas con histéresis

```python
codigo = arm("evaluar_gas", lecturas["gas"], estado["codigo_gas"])
if codigo in (1, 2, 3):
    estado["codigo_gas"] = codigo      # se guarda para la siguiente llamada
```

El segundo argumento es el estado anterior. Así el módulo aplica la histéresis: una vez en peligro (3), solo vuelve a aire limpio cuando la lectura baja del umbral de salida. Python no guarda umbrales; solo guarda el último código que devolvió el ARM.

### Estados de cisterna y tinaco sin comparar en Python

Para mostrar VACÍO o LLENO sin comparar umbrales en Python, `casa.py` reutiliza `control_bomba` con un valor fijo en el otro argumento:

| Llamada | Devuelve 1 cuando | Estado mostrado |
|---|---|---|
| `control_bomba <cisterna> 0` | la cisterna está llena | Cisterna LLENO, si no VACIO |
| `control_bomba 1023 <tinaco>` | el tinaco está vacío | Tinaco VACIO, si no LLENO |

### Lo que sí decide Python

- **Monitoreo ambiental:** los umbrales de temperatura (`TEMP_ADVERTENCIA` y `TEMP_EMERGENCIA` en `config.py`), porque el enunciado lo permite para este subsistema.
- **Tiempos:** la pausa de seguridad de la bomba y cuánto lleva abierto el portón, que se pasa como argumento a `timer_garaje`.
- **Reglas de prioridad:** en emergencia de gas o temperatura, el ventilador no se puede apagar desde el dashboard.

El Arduino Mega tampoco decide: solo lee los sensores y obedece las órdenes. Por ejemplo, manda `AUTO:1` cuando hay algo a menos de 20 cm del ultrasónico, pero quien decide si el portón cierra es `timer_garaje`.

### Compilación

Cada módulo vive en su carpeta de `arm64/` con su propio `utils.s`. El script `backend/compilar_arm.sh` ensambla con `as`, enlaza con `ld` y deja los ejecutables en `backend/bin/`, que es donde los busca `casa.py`. Si un módulo todavía no está, el script lo salta y `casa.py` avisa una sola vez con `[ARM] Falta bin/<nombre>`.

```bash
cd backend
./compilar_arm.sh
```

Como `casa.py` ejecuta el binario en cada ciclo, al reemplazar un ejecutable en `backend/bin/` el cambio se aplica sin reiniciar `casa.py`.

## 9. Instalación y ejecución del sistema

El sistema corre en una Raspberry Pi 4 con Raspberry Pi OS y un Arduino Mega conectado por USB. Todos los comandos de la Pi se ejecutan desde la carpeta `backend/` del repositorio.

### Requisitos

| Componente | Qué se necesita |
|---|---|
| Raspberry Pi 4 | Raspberry Pi OS, cargador de 5V y 3A, conexión a internet |
| Arduino Mega 2560 | Cable USB a la Pi y Arduino IDE en una laptop para subir el código |
| MongoDB Atlas | Un clúster gratis M0 |
| Laptop | En la misma red que la Pi, para abrir el dashboard |

### 1. Clonar el repositorio

```bash
cd ~
git clone https://github.com/faviola14/ACYE1A-P1-VD2026-G16.git
cd ACYE1A-P1-VD2026-G16/backend
```

### 2. Instalar los paquetes

```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients python3-flask python3-pymongo \
     python3-dnspython python3-paho-mqtt python3-dotenv python3-serial python3-gpiozero
```

### 3. Configurar el broker MQTT

Mosquitto escucha en el puerto 1883 para Python y en el 9001 (WebSockets) para el dashboard del navegador.

```bash
sudo cp ../mosquitto/casa.conf /etc/mosquitto/conf.d/casa.conf
sudo systemctl restart mosquitto
sudo systemctl enable mosquitto
```

### 4. Configurar MongoDB Atlas

1. En cloud.mongodb.com, crear un clúster M0.
2. En **Database Access**, crear un usuario con contraseña.
3. En **Network Access**, agregar `0.0.0.0/0`.
4. En **Database → Connect → Drivers → Python**, copiar la cadena `mongodb+srv://...`.
5. En la Pi, crear el archivo `.env` con esa cadena y probar la conexión:

```bash
cp .env.example .env
nano .env
python3 probar_mongo.py
```

Debe responder `Conectado a Atlas`. El `.env` contiene la contraseña y está en `.gitignore`, así que no se sube al repositorio. Algunas redes, como la de la universidad, bloquean el puerto 27017; en ese caso se usa el hotspot de un teléfono.

### 5. Compilar los módulos ARM64

```bash
./compilar_arm.sh
```

Cada módulo debe aparecer como `OK`. Los ejecutables quedan en `backend/bin/`.

### 6. Subir el código al Arduino Mega

1. En el Arduino IDE de la laptop, instalar las librerías **DHT sensor library** (Adafruit), **LiquidCrystal I2C** (Frank de Brabander) y **MFRC522** (GithubCommunity).
2. Abrir `arduino/casa_mega/casa_mega.ino`, elegir la placa **Arduino Mega or Mega 2560** y el puerto, y subirlo.
3. En el Monitor Serie (9600 baudios) deben aparecer `Firmware Version: 0x92` (lector RFID) y las lecturas cada segundo (`GAS:`, `AGUA,`, `LUZ:`, `GARAJE:`, `AUTO:`, `TEMP:`, `HUM:`).
4. Cerrar el Monitor Serie y conectar el USB del Mega a la Pi. La Pi lo ve como `/dev/ttyACM0`.

### 7. Registrar las tarjetas autorizadas

El UID de cada tarjeta aparece en el Monitor Serie como `RFID:4B64FF03`. Para autorizarla:

```bash
python3 probar_mongo.py 4B64FF03 Nombre
```

Las tarjetas que no están registradas se rechazan automáticamente.

### 8. Ejecutar el sistema

En dos terminales de la Pi:

```bash
python3 casa.py     # terminal 1: la casa
python3 app.py      # terminal 2: el dashboard
```

En la laptop, abrir `http://IP-DE-LA-PI:8000`. La IP se consulta con `hostname -I`.

### 9. Verificar que todo funciona

| Qué revisar | Resultado esperado |
|---|---|
| Terminal de `casa.py` | `Casa inteligente funcionando` y `[MQTT] Conectado al broker` |
| Módulos ARM64 | Ningún aviso `[ARM] Falta bin/...` |
| Dashboard | Indicador **En vivo** y lecturas actualizándose |
| Tarjeta autorizada | `[RFID] ... -> ACCESO_CONCEDIDO` y el portón se abre |
| MongoDB | `python3 probar_mongo.py` muestra documentos en las colecciones |

### Arranque automático (opcional)

Para que la casa y el dashboard arranquen solos al encender la Pi:

```bash
sudo cp servicios/casa.service servicios/dashboard.service /etc/systemd/system/
sudo systemctl enable --now casa dashboard
```

### Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| Dashboard dice "Sin conexión con el broker" | Mosquitto no tiene WebSockets | Revisar `/etc/mosquitto/conf.d/casa.conf` y `sudo systemctl status mosquitto` |
| Gráficas y tablas vacías | No hay conexión a Atlas | Revisar `.env` y correr `probar_mongo.py` |
| `could not open port /dev/ttyACM0` | Otro programa usa el puerto | Cerrar el Monitor Serie o los scripts de prueba |
| `[ARM] Falta bin/...` | El módulo no está compilado | Correr `./compilar_arm.sh` |
| `Firmware Version: 0x0` o `0xFF` | Falso contacto del RC522 | Revisar 3.3V, GND y los pines 50 a 53 |
| Todas las tarjetas salen denegadas | La tarjeta no está en `rfid_users` | Registrarla con `probar_mongo.py <UID> <nombre>` |
