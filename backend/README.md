# Backend de la casa inteligente

Corre en la Raspberry Pi. Une el Arduino Mega, los módulos ARM64, MQTT, MongoDB Atlas y el dashboard.

```
Mega --USB--> casa.py --llama--> bin/ (módulos ARM64)
                 |--MQTT--> Mosquitto --WebSockets--> frontend (navegador)
                 +--------> MongoDB Atlas <---- app.py <---- frontend (gráficas, tablas)
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `casa.py` | Programa principal: lee el Mega, llama a los ARM64, mueve los actuadores, publica por MQTT y guarda en MongoDB |
| `app.py` | Servidor web (Flask, puerto 8000): entrega `frontend/index.html` y la API que lee MongoDB |
| `config.py` | Pines, umbrales de temperatura, tiempos; lee el `.env` |
| `db.py` | Guardado y consultas en MongoDB Atlas |
| `compilar_arm.sh` | Compila los módulos que ya estén en `arm64/` y los deja en `bin/` |
| `probar_mongo.py` | Prueba la conexión a Atlas y registra una tarjeta |
| `pruebas/` | `prueba_gas.py` (gas con ventilador y buzzer), `prueba_mqtt.py` (MQTT sin hardware), `prueba_mongo.py` (MongoDB sin hardware) |
| `static/vendor/` | mqtt.js y Chart.js, para que la página funcione sin internet |
| `servicios/` | Opcional: arrancar todo al encender la Pi |
| `.env.example` | Plantilla del `.env` con la cadena de MongoDB |
| `requirements.txt` | Librerías de Python |

**Si falta el módulo ARM de un subsistema**, `casa.py` avisa una vez (`[ARM] Falta bin/...`) y ese subsistema no actúa. El resto sigue funcionando. Cuando el compañero suba su módulo, basta con correr `./compilar_arm.sh` otra vez.

El panel LCD también es opcional: si `lcd_panel.py` no está en esta carpeta, la casa funciona sin actualizar la pantalla.

## Instalación en la Pi

Todo se corre **desde la carpeta `backend/`**.

```bash
cd ~/ACYE1A-P1-VD2026-G16/backend

# 1. paquetes
sudo apt install -y mosquitto mosquitto-clients python3-flask python3-pymongo \
     python3-dnspython python3-paho-mqtt python3-dotenv python3-serial python3-gpiozero

# 2. broker MQTT con WebSockets
sudo cp ../mosquitto/casa.conf /etc/mosquitto/conf.d/casa.conf
sudo systemctl restart mosquitto

# 3. MongoDB Atlas
cp .env.example .env
nano .env                    # pegar la cadena mongodb+srv://... con la contraseña real
python3 probar_mongo.py      # debe decir "Conectado a Atlas"

# 4. módulos ARM64
./compilar_arm.sh
```

## Encender

```bash
python3 casa.py      # terminal 1
python3 app.py       # terminal 2
```

En la laptop, conectada a la misma red, abre **http://IP-DE-LA-PI:8000**. La IP de la Pi se ve con `hostname -I`.

## Pruebas sin la casa completa

```bash
python3 pruebas/prueba_gas.py      # MQ-2 por el Mega, ventilador y buzzer
python3 pruebas/prueba_mqtt.py     # publica datos de ejemplo; sirve para ver el dashboard
python3 pruebas/prueba_mongo.py    # guarda un ejemplo en cada colección
```

## Pines de la Pi que usa casa.py

| Pin físico | GPIO | Para qué |
| --- | --- | --- |
| 11 | 17 | Buzzer |
| 13 | 27 | Relé IN1, ventilador |
| 15 | 22 | Relé IN2, bomba |
| 16 | 23 | Luces (a la base del 2N2222 con 1 kΩ) |

Se cambian en `config.py`.

## Lo que el Mega le debe mandar a casa.py

Una línea por dato, a 9600 baudios:

```
GAS:85
AGUA,820,180
LUZ:640
AUTO:0
TEMP:26.4
HUM:57.0
RFID:A1B2C3D4
```

Y `casa.py` le contesta: `PORTON:ABRIR`, `PORTON:CERRAR`, `RFID:OK`, `RFID:DENIED` y `LCD:linea1|linea2`.

## MQTT

| Topic | Contenido |
| --- | --- |
| `casa/sensores/<temperatura, humedad_ambiente, nivel_cisterna, nivel_tinaco, luz, gas, auto_presente>` | `{"valor": 26.4, "timestamp": "..."}` |
| `casa/sensores/rfid` | `{"uid", "usuario", "resultado"}` |
| `casa/actuadores/<ventilador, luces, garaje, alarma, bomba>` | `{"estado": "VENTILACION_ON", ...}` |
| `casa/estado/<global, gas, ambiente, cisterna, tinaco>` | `{"estado": "NORMAL", ...}` |
| `casa/estado/modos` | `{"luces": "AUTOMATICO", "ventilador": "MANUAL"}` |
| `casa/estado/subsistemas` | Todo el estado junto |
| `casa/control/manual` (lo manda el frontend) | `{"dispositivo": "luces", "modo": "MANUAL"}` |
| `casa/control/remoto` (lo manda el frontend) | `{"dispositivo": "ventilador", "accion": "ON"}` |

## API (`app.py`)

| Ruta | Devuelve |
| --- | --- |
| `GET /api/readings?source=temperatura&limit=60` | Últimas lecturas `[{timestamp, value}]` |
| `GET /api/events`, `/api/commands`, `/api/rfid` (`?limit=30`) | Historiales |
| `GET /api/estado` | Último estado de la casa |
| `GET /api/lecturas?source=gas&horas=1` | Lecturas por rango de horas |
| `GET/POST /api/tarjetas`, `PATCH/DELETE /api/tarjetas/<uid>` | Tarjetas RFID autorizadas |

## MongoDB

| Colección | Qué guarda |
| --- | --- |
| `sensor_readings` | Lecturas cada 5 s |
| `events` | Cambios de estado y alertas |
| `commands` | Órdenes del dashboard (EJECUTADO o RECHAZADO) |
| `rfid_access` | Intentos con tarjeta |
| `rfid_users` | Tarjetas autorizadas |
| `system_status` | Último estado de la casa (un documento) |

## Reglas del enunciado

- **Python no compara umbrales de los módulos ARM.** Hasta VACÍO o LLENO del agua lo decide `control_bomba`.
- **La temperatura sí se decide en Python** (`config.py`), porque está permitido.
- **El ventilador en emergencia no se puede apagar**: la orden queda RECHAZADO.
- **Si el gas ordena apagar el ventilador**, primero se consulta el último estado ambiental en `system_status`.
- **Sin internet** la casa sigue funcionando; solo deja de guardar.
