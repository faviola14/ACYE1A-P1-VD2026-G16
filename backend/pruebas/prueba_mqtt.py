# Prueba del Subsistema 11 (MQTT) sin hardware.
# Publica lecturas y estados de ejemplo cada segundo en los topics de la casa
# y muestra las órdenes que llegan del dashboard.
#
# Requisitos:  sudo apt install -y mosquitto python3-paho-mqtt
# Correr:      python3 prueba_mqtt.py
import json
import math
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

BROKER = "localhost"


def ts():
    return datetime.now(timezone.utc).isoformat()


try:
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="prueba-mqtt")
except AttributeError:   # paho-mqtt 1.x
    cliente = mqtt.Client(client_id="prueba-mqtt")


def al_conectar(c, userdata, flags, *resto):
    c.subscribe("casa/control/#")
    print("Conectado al broker. Escuchando casa/control/#")


def al_recibir(c, userdata, msg):
    print(f"ORDEN RECIBIDA  {msg.topic}  {msg.payload.decode()}")


cliente.on_connect = al_conectar
cliente.on_message = al_recibir
cliente.connect(BROKER, 1883, keepalive=30)
cliente.loop_start()

print("Publicando datos de ejemplo cada segundo (Ctrl+C para salir)")
i = 0
try:
    while True:
        gas = int(90 + 600 * max(0, math.sin(i / 10)))
        sensores = {
            "casa/sensores/temperatura": round(26 + 2 * math.sin(i / 20), 1),
            "casa/sensores/humedad_ambiente": round(57 + 3 * math.cos(i / 25), 1),
            "casa/sensores/gas": gas,
            "casa/sensores/luz": 600,
            "casa/sensores/nivel_cisterna": 820,
            "casa/sensores/nivel_tinaco": 180,
            "casa/sensores/auto_presente": 0,
        }
        for topic, valor in sensores.items():
            cliente.publish(topic, json.dumps({"valor": valor, "timestamp": ts()}))

        estado_gas = "GAS_EMERGENCIA" if gas >= 600 else "GAS_ADVERTENCIA" if gas >= 350 else "GAS_NORMAL"
        global_ = {"GAS_EMERGENCIA": "EMERGENCIA", "GAS_ADVERTENCIA": "ADVERTENCIA"}.get(estado_gas, "NORMAL")
        cliente.publish("casa/estado/global", json.dumps({"estado": global_, "timestamp": ts()}), retain=True)
        cliente.publish("casa/estado/gas", json.dumps({"estado": estado_gas, "timestamp": ts()}), retain=True)
        print(f"gas={gas:4d}  {estado_gas:16s} global={global_}")
        i += 1
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    cliente.loop_stop()
    cliente.disconnect()
