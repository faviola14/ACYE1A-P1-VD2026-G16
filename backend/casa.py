# ============================================================
# casa.py - Programa principal de la casa inteligente
# Proyecto 1 - ACE1, USAC
#
# Python NO decide los subsistemas con módulo ARM64: solo
#   1. lee los sensores que manda el Arduino Mega,
#   2. llama a los binarios ARM64 con subprocess.run(...),
#   3. ejecuta la acción según el código de retorno,
#   4. publica por MQTT (Subsistema 11), guarda en MongoDB
#      (Subsistema 12) y actualiza la LCD (Subsistema 8, si lcd_panel.py está).
#
# Si el módulo ARM64 de un subsistema todavía no está compilado en
# backend/bin, ese subsistema simplemente no actúa; los demás siguen.
#
# El único subsistema que decide Python es el monitoreo ambiental
# (temperatura), porque el enunciado lo permite.
#
# Correr en la Pi, desde la carpeta backend:   python3 casa.py
# ============================================================

import json
import queue
import subprocess
import time
from datetime import datetime, timezone

import serial

import config
from db import BaseDatos

# El panel LCD (Subsistema 8) es opcional: si lcd_panel.py todavía no está,
# la casa funciona igual, solo que sin actualizar la pantalla.
try:
    from lcd_panel import PanelLCD
except ImportError:
    PanelLCD = None

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None


# ---- Llamada a los módulos ARM64 ------------------------------
_avisados = set()


def arm(nombre, *argumentos):
    """Ejecuta backend/bin/<nombre> y devuelve su código de salida (w0).
    Devuelve -1 si el módulo todavía no está compilado."""
    binario = config.BIN / nombre
    if not binario.exists():
        if nombre not in _avisados:
            print(f"[ARM] Falta bin/{nombre}: ese subsistema no actúa hasta compilarlo")
            _avisados.add(nombre)
        return -1
    comando = [str(binario)] + [str(a) for a in argumentos]
    if config.ARM_EMULADOR:
        comando.insert(0, config.ARM_EMULADOR)
    try:
        return subprocess.run(comando, timeout=2).returncode
    except (subprocess.TimeoutExpired, OSError) as error:
        print(f"[ARM] Error al ejecutar {nombre}: {error}")
        return -1


# Nombres de los estados según el código que devuelve cada ARM
NOMBRE_GAS = {1: "GAS_NORMAL", 2: "GAS_ADVERTENCIA", 3: "GAS_EMERGENCIA"}

# Estado -> topic donde se publica cada vez que cambia
TOPIC_ESTADO = {
    "ventilacion_estado": "casa/actuadores/ventilador",
    "luces_estado": "casa/actuadores/luces",
    "garaje_estado": "casa/actuadores/garaje",
    "alarma_estado": "casa/actuadores/alarma",
    "bomba_estado": "casa/actuadores/bomba",
    "estado_global": "casa/estado/global",
    "gas_estado": "casa/estado/gas",
    "ambiente_estado": "casa/estado/ambiente",
    "cisterna_estado": "casa/estado/cisterna",
    "tinaco_estado": "casa/estado/tinaco",
    "modo_luces": "casa/estado/modo_luces",
    "modo_ventilador": "casa/estado/modo_ventilador",
}

# Lectura -> topic de telemetría
TOPIC_SENSOR = {
    "temperatura": "casa/sensores/temperatura",
    "humedad": "casa/sensores/humedad_ambiente",
    "cisterna": "casa/sensores/nivel_cisterna",
    "tinaco": "casa/sensores/nivel_tinaco",
    "luz": "casa/sensores/luz",
    "gas": "casa/sensores/gas",
    "auto_presente": "casa/sensores/auto_presente",
}

# Estados que NO se guardan como evento (cambian muy seguido o son modos)
SIN_EVENTO = {"modo_luces", "modo_ventilador"}


def marca_tiempo():
    return datetime.now(timezone.utc).isoformat()


class Casa:
    def __init__(self, ser, db, cliente_mqtt, actuadores):
        self.ser = ser
        self.db = db
        self.mqtt = cliente_mqtt
        self.buzzer, self.ventilador, self.bomba, self.luces = actuadores
        self.panel = PanelLCD(ser) if PanelLCD else None
        self.comandos = queue.Queue()   # órdenes del dashboard (llegan por MQTT)

        # Lecturas que llegan del Mega
        self.lecturas = {
            "gas": None, "cisterna": None, "tinaco": None, "luz": None,
            "temperatura": None, "humedad": None, "auto_presente": 0,
        }

        # Estado de la casa (es lo que ve el dashboard y la LCD)
        self.estado = {
            "codigo_gas": 1,                 # evaluar_gas empieza en 1
            "gas_estado": "GAS_NORMAL",
            "ambiente_estado": "NORMAL",
            "cisterna_estado": None,
            "tinaco_estado": None,
            "bomba_estado": "OFF",
            "luces_estado": "OFF",
            "modo_luces": "AUTOMATICO",
            "ventilacion_estado": "VENTILACION_OFF",
            "modo_ventilador": "AUTOMATICO",
            "garaje_estado": "Cerrado",
            "codigo_garaje": 0,
            "porton_abierto": 0,
            "alarma_estado": "ALARMA_OFF",
            "estado_global": "NORMAL",
        }

        self.luces_manual = False
        self.ventilador_manual = False
        self.bomba_encendida = False
        self.ultimo_apagado_bomba = 0.0
        self.t_apertura = 0.0
        self.ultimo_ciclo = 0.0
        self.ultimo_guardado = 0.0
        self.estado_cambio = True

    # ================================================================
    # MQTT
    # ================================================================
    def publicar(self, topic, datos, retener=False):
        if self.mqtt is None:
            return
        try:
            self.mqtt.publish(topic, json.dumps(datos), qos=0, retain=retener)
        except Exception as error:
            print(f"[MQTT] No se pudo publicar en {topic}: {error}")

    def publicar_estados(self):
        """Publica todos los estados actuales (al conectar al broker).
        Así se reemplazan los mensajes retenidos viejos de una corrida anterior."""
        for clave, topic in TOPIC_ESTADO.items():
            if self.estado.get(clave) is not None:
                self.publicar(topic, {"estado": self.estado[clave], "timestamp": marca_tiempo()},
                              retener=True)
        self.publicar_modos()

    def publicar_modos(self):
        self.publicar("casa/estado/modos", {
            "luces": self.estado["modo_luces"],
            "ventilador": self.estado["modo_ventilador"],
        }, retener=True)

    def al_recibir_mqtt(self, cliente, userdata, mensaje):
        """Hilo de MQTT: solo guarda la orden; el ciclo principal la ejecuta."""
        try:
            datos = json.loads(mensaje.payload.decode())
        except (ValueError, UnicodeDecodeError):
            print(f"[MQTT] Mensaje inválido en {mensaje.topic}")
            return
        self.comandos.put((mensaje.topic, datos))

    # ================================================================
    # Cambios de estado: publica, registra evento y marca para guardar
    # ================================================================
    def cambiar(self, clave, nuevo, detalle=""):
        if self.estado.get(clave) == nuevo:
            return
        self.estado[clave] = nuevo
        self.estado_cambio = True
        topic = TOPIC_ESTADO.get(clave)
        if topic:
            self.publicar(topic, {"estado": nuevo, "timestamp": marca_tiempo()}, retener=True)
        if clave in ("modo_luces", "modo_ventilador"):
            self.publicar_modos()
        if clave not in SIN_EVENTO:
            self.db.evento(clave, nuevo, detalle)
        print(f"[Estado] {clave} -> {nuevo} {detalle}")

    # ================================================================
    # Lo que manda el Mega
    # ================================================================
    def procesar_linea(self, linea):
        try:
            if linea.startswith("GAS:"):
                self.lecturas["gas"] = int(linea[4:])
            elif linea.startswith("AGUA,"):
                _, cisterna, tinaco = linea.split(",")
                self.lecturas["cisterna"] = int(cisterna)
                self.lecturas["tinaco"] = int(tinaco)
            elif linea.startswith("LUZ:"):
                self.lecturas["luz"] = int(linea[4:])
            elif linea.startswith("AUTO:"):
                self.lecturas["auto_presente"] = 1 if linea[5:] == "1" else 0
            elif linea.startswith("TEMP:"):
                self.lecturas["temperatura"] = float(linea[5:])
            elif linea.startswith("HUM:"):
                self.lecturas["humedad"] = float(linea[4:])
            elif linea.startswith("RFID:"):
                self.tarjeta_rfid(linea[5:].strip().upper())
        except ValueError:
            pass   # línea cortada o con basura: se ignora

    # ================================================================
    # Subsistema 10: RFID (abre el portón si la tarjeta es válida)
    # ================================================================
    def tarjeta_rfid(self, uid):
        tarjeta = self.db.buscar_tarjeta(uid)
        concedido = tarjeta is not None
        usuario = tarjeta.get("nombre", "") if tarjeta else ""

        self.ser.write(b"RFID:OK\n" if concedido else b"RFID:DENIED\n")
        if self.panel:
            self.panel.mostrar_rfid(concedido, usuario)

        if concedido and not self.estado["porton_abierto"]:
            self.ser.write(b"PORTON:ABRIR\n")
            self.estado["porton_abierto"] = 1
            self.t_apertura = time.monotonic()
            self.cambiar("garaje_estado", "Abierto", f"Apertura por RFID ({usuario})")

        resultado = "ACCESO_CONCEDIDO" if concedido else "ACCESO_DENEGADO"
        self.db.acceso_rfid(uid, usuario, concedido, self.estado["porton_abierto"])
        self.publicar("casa/sensores/rfid", {
            "uid": uid, "usuario": usuario, "resultado": resultado,
            "timestamp": marca_tiempo(),
        }, retener=True)
        print(f"[RFID] {uid} {usuario} -> {resultado}")

    # ================================================================
    # Órdenes del dashboard (casa/control/manual y casa/control/remoto)
    # ================================================================
    def hay_emergencia(self):
        return (self.estado["codigo_gas"] == 3
                or self.estado["ambiente_estado"] == "EMERGENCIA")

    def atender_comandos(self):
        while not self.comandos.empty():
            topic, datos = self.comandos.get()
            # acepta "subsistema" o "dispositivo" (así lo manda el frontend del grupo)
            subsistema = datos.get("subsistema") or datos.get("dispositivo")
            resultado = "RECHAZADO"

            if topic == "casa/control/manual":
                modo = datos.get("modo")
                if subsistema in ("luces", "ventilador") and modo in ("MANUAL", "AUTOMATICO"):
                    if subsistema == "luces":
                        self.luces_manual = self.estado["luces_estado"] == "ON"
                        self.cambiar("modo_luces", modo)
                    else:
                        self.ventilador_manual = self.ventilador.value == 1
                        self.cambiar("modo_ventilador", modo)
                    resultado = "EJECUTADO"

            elif topic == "casa/control/remoto":
                encender = datos.get("accion") == "ON"
                if subsistema == "luces" and self.estado["modo_luces"] == "MANUAL":
                    self.luces_manual = encender
                    resultado = "EJECUTADO"
                elif (subsistema == "ventilador"
                      and self.estado["modo_ventilador"] == "MANUAL"
                      and not self.hay_emergencia()):
                    self.ventilador_manual = encender
                    resultado = "EJECUTADO"

            self.db.comando({"topic": topic, **datos}, resultado)
            print(f"[Dashboard] {topic} {datos} -> {resultado}")
            self.ultimo_ciclo = 0   # aplicar la orden de inmediato

    # ================================================================
    # Ciclo de decisión (cada SEGUNDOS_CICLO)
    # ================================================================
    def ciclo(self):
        lec = self.lecturas

        # ---- Subsistema 7: gas (ARM64 evaluar_gas, con histéresis) ----
        if lec["gas"] is not None:
            codigo = arm("evaluar_gas", lec["gas"], self.estado["codigo_gas"])
            if codigo in (1, 2, 3):
                self.estado["codigo_gas"] = codigo
                self.cambiar("gas_estado", NOMBRE_GAS[codigo], f"lectura {lec['gas']}")

        # ---- Subsistema 1: monitoreo ambiental (Python, permitido) ----
        temp = lec["temperatura"]
        if temp is not None:
            if temp >= config.TEMP_EMERGENCIA:
                ambiente = "EMERGENCIA"
            elif temp >= config.TEMP_ADVERTENCIA:
                ambiente = "ADVERTENCIA"
            else:
                ambiente = "NORMAL"
            self.cambiar("ambiente_estado", ambiente, f"temperatura {temp:.1f} C")

        # ---- Subsistema 5: ventilación ---------------------------
        self.decidir_ventilacion()

        # ---- Subsistema 3: iluminación (ARM64 control_luz) --------
        if self.estado["modo_luces"] == "MANUAL":
            luces_on = self.luces_manual                  # el ARM no se usa
        elif lec["luz"] is not None:
            codigo = arm("control_luz", lec["luz"])
            luces_on = (codigo == 1) if codigo in (1, 2) else self.luces.value == 1
        else:
            luces_on = False
        self.luces.value = 1 if luces_on else 0
        self.cambiar("luces_estado", "ON" if luces_on else "OFF")

        # ---- Subsistemas 2 y 6: cisterna, tinaco y bomba (ARM64) --
        self.decidir_agua()

        # ---- Subsistema 4: garaje (ARM64 timer_garaje) ------------
        self.decidir_garaje()

        # ---- Subsistema 9: alarma --------------------------------
        alarma = (self.estado["codigo_gas"] == 3
                  or self.estado["ambiente_estado"] == "EMERGENCIA"
                  or self.estado["codigo_garaje"] == 2)
        self.buzzer.value = 1 if alarma else 0
        self.cambiar("alarma_estado", "ALARMA_ON" if alarma else "ALARMA_OFF")

        # ---- Estado global ---------------------------------------
        if self.hay_emergencia():
            global_ = "EMERGENCIA"
        elif (self.estado["codigo_gas"] == 2
              or self.estado["ambiente_estado"] == "ADVERTENCIA"
              or self.estado["codigo_garaje"] == 2):
            global_ = "ADVERTENCIA"
        else:
            global_ = "NORMAL"
        self.cambiar("estado_global", global_)

    def decidir_ventilacion(self):
        codigo_gas = self.estado["codigo_gas"]
        ambiente = self.estado["ambiente_estado"]

        if codigo_gas == 3 or ambiente == "EMERGENCIA":
            encender, nombre = True, "VENTILACION_EMERGENCIA"   # no se puede apagar
        elif self.estado["modo_ventilador"] == "MANUAL":
            encender, nombre = self.ventilador_manual, "VENTILACION_MANUAL"
        elif codigo_gas == 2 or ambiente == "ADVERTENCIA":
            encender, nombre = True, "VENTILACION_ON"
        else:
            encender, nombre = False, "VENTILACION_OFF"
            # Regla del enunciado: si el gas ordena apagar, se consulta el
            # último estado guardado en la base de datos (no umbrales).
            if self.ventilador.value == 1:
                ultimo = self.db.ultimo_estado_ambiente(ambiente)
                if ultimo in ("ADVERTENCIA", "EMERGENCIA"):
                    encender, nombre = True, "VENTILACION_ON"

        self.ventilador.value = 1 if encender else 0
        if self.estado.get("ventilador_encendido") != encender:
            self.estado["ventilador_encendido"] = encender   # para el botón del dashboard
            self.estado_cambio = True
        self.cambiar("ventilacion_estado", nombre)

    def decidir_agua(self):
        cisterna = self.lecturas["cisterna"]
        tinaco = self.lecturas["tinaco"]
        if cisterna is None or tinaco is None:
            return

        # VACIO/LLENO también lo decide el ARM (no se comparan umbrales aquí):
        #   control_bomba <cisterna> 0     -> 1 solo si la cisterna está LLENA
        #   control_bomba 1023 <tinaco>    -> 1 solo si el tinaco está VACIO
        cis = arm("control_bomba", cisterna, 0)
        tin = arm("control_bomba", 1023, tinaco)
        if cis in (1, 2):
            self.cambiar("cisterna_estado", "LLENO" if cis == 1 else "VACIO")
        if tin in (1, 2):
            self.cambiar("tinaco_estado", "VACIO" if tin == 1 else "LLENO")

        codigo = arm("control_bomba", cisterna, tinaco)
        ahora = time.monotonic()
        if codigo == 1:
            # Pausa de seguridad entre ciclos (tiempo, no umbrales de nivel)
            if not self.bomba_encendida and ahora - self.ultimo_apagado_bomba >= config.PAUSA_BOMBA:
                self.bomba_encendida = True
        else:   # 2 o error: siempre apagar
            if self.bomba_encendida:
                self.ultimo_apagado_bomba = ahora
            self.bomba_encendida = False

        self.bomba.value = 1 if self.bomba_encendida else 0
        self.cambiar("bomba_estado", "ON" if self.bomba_encendida else "OFF",
                     f"cisterna {cisterna} tinaco {tinaco}")

    def decidir_garaje(self):
        abierto = self.estado["porton_abierto"]
        segundos = int(time.monotonic() - self.t_apertura) if abierto else 0
        auto = self.lecturas["auto_presente"]

        codigo = arm("timer_garaje", abierto, segundos, auto)
        if codigo not in (0, 1, 2):
            return
        self.estado["codigo_garaje"] = codigo

        if codigo == 1 and abierto:
            self.ser.write(b"PORTON:CERRAR\n")
            self.estado["porton_abierto"] = 0
            self.cambiar("garaje_estado", "Cerrado", f"Cierre automatico a los {segundos} s")
        elif codigo == 2:
            self.cambiar("garaje_estado", "ALERTA", f"Obstruccion por {segundos} s")
        elif abierto:
            self.cambiar("garaje_estado", "Abierto")

    # ================================================================
    # Telemetría y guardado
    # ================================================================
    def datos_panel(self):
        datos = dict(self.lecturas)
        datos.update(self.estado)
        return datos

    def publicar_y_guardar(self):
        ts = marca_tiempo()
        for clave, topic in TOPIC_SENSOR.items():
            valor = self.lecturas[clave]
            if valor is not None:
                self.publicar(topic, {"valor": valor, "timestamp": ts})

        ahora = time.monotonic()
        if ahora - self.ultimo_guardado >= config.SEGUNDOS_GUARDAR_LECTURAS:
            self.ultimo_guardado = ahora
            for clave in ("temperatura", "humedad", "gas", "luz", "cisterna", "tinaco"):
                if self.lecturas[clave] is not None:
                    self.db.lectura(clave, self.lecturas[clave])
            self.estado_cambio = True   # refrescar system_status de vez en cuando

        if self.estado_cambio:
            self.estado_cambio = False
            completo = self.datos_panel()
            self.db.guardar_estado(completo)
            self.publicar("casa/estado/subsistemas", completo, retener=True)
            self.publicar_modos()

    # ================================================================
    # Bucle principal
    # ================================================================
    def paso(self):
        """Una vuelta del programa: leer, atender órdenes, decidir, mostrar."""
        linea = self.ser.readline().decode(errors="ignore").strip()
        if linea:
            self.procesar_linea(linea)

        self.atender_comandos()

        if time.monotonic() - self.ultimo_ciclo >= config.SEGUNDOS_CICLO:
            self.ultimo_ciclo = time.monotonic()
            self.ciclo()
            self.publicar_y_guardar()

        if self.panel:
            self.panel.actualizar(self.datos_panel())

    def apagar_todo(self):
        for actuador in (self.buzzer, self.ventilador, self.bomba, self.luces):
            actuador.off()
        if self.panel:
            try:
                self.panel.enviar("Casa inteligente", "Detenida")
            except Exception:
                pass


def conectar_mqtt(casa):
    if mqtt is None:
        print("[MQTT] Falta paho-mqtt: sudo apt install python3-paho-mqtt")
        return None
    try:
        cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="casa-pi")
    except AttributeError:   # paho-mqtt 1.x
        cliente = mqtt.Client(client_id="casa-pi")

    def al_conectar(c, userdata, flags, *resto):
        c.subscribe("casa/control/#")
        casa.publicar_estados()
        print("[MQTT] Conectado al broker")

    cliente.on_connect = al_conectar
    cliente.on_message = casa.al_recibir_mqtt
    cliente.reconnect_delay_set(1, 10)
    cliente.connect_async(config.MQTT_HOST, config.MQTT_PUERTO, keepalive=30)
    cliente.loop_start()   # se reconecta solo si el broker se cae
    return cliente


def main():
    from gpiozero import Buzzer, OutputDevice

    actuadores = (
        Buzzer(config.PIN_BUZZER),
        OutputDevice(config.PIN_VENTILADOR, active_high=False, initial_value=False),
        OutputDevice(config.PIN_BOMBA, active_high=False, initial_value=False),
        OutputDevice(config.PIN_LUCES, initial_value=False),
    )
    ser = serial.Serial(config.PUERTO_SERIAL, config.BAUDIOS, timeout=0.1)
    time.sleep(2)   # el Mega se reinicia al abrir el puerto
    db = BaseDatos(config.MONGO_URI, config.MONGO_DB)

    casa = Casa(ser, db, None, actuadores)
    casa.mqtt = conectar_mqtt(casa)
    print("Casa inteligente funcionando (Ctrl+C para detener)")

    try:
        while True:
            casa.paso()
    except KeyboardInterrupt:
        pass
    finally:
        casa.apagar_todo()
        time.sleep(0.3)
        ser.close()
        if casa.mqtt is not None:
            casa.mqtt.loop_stop()
        print("Casa detenida")


if __name__ == "__main__":
    main()
