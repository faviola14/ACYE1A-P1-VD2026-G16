# Documentación Técnica

Proyecto 1 «Casa inteligente con módulos ARM» · Arquitectura de Computadores y Ensambladores 1 · Grupo 16

## 1. Diagrama de arquitectura del sistema

## 2. Diagrama de conexiones electrónicas

## 3. Diagrama de flujo de datos

## 4. Documentación de los subsistemas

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

## 8. Integración entre Python y ARM64

## 9. Instalación y ejecución del sistema
