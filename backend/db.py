# Persistencia en MongoDB Atlas (Subsistema 12)
#
# Las escrituras van a una cola y las hace un hilo aparte. Así, si el
# internet está lento o se cae, la casa sigue funcionando sin trabarse.
#
# Colecciones:
#   sensor_readings  lecturas numéricas            {timestamp, source, value}
#   events           cambios de estado y alertas    {timestamp, source, status, detalle}
#   commands         órdenes del dashboard          {timestamp, source, comando, resultado}
#   rfid_access      intentos con tarjeta           {timestamp, source, uid, usuario, status}
#   rfid_users       tarjetas autorizadas           {uid, nombre, activo}
#   system_status    último estado de la casa       {_id: "casa", ...}

import queue
import threading
import time
from datetime import datetime, timezone

try:
    from pymongo import MongoClient
except ImportError:
    MongoClient = None


def ahora():
    return datetime.now(timezone.utc)


class BaseDatos:
    def __init__(self, uri, nombre_db, cliente=None):
        self.db = None
        self.cola = queue.Queue(maxsize=2000)
        self.tarjetas_cache = {}
        self.ultimo_error = 0.0
        self.ultimo_fallo_lectura = -100.0

        if cliente is None and uri and MongoClient is not None:
            cliente = MongoClient(
                uri,
                serverSelectionTimeoutMS=3000,
                connectTimeoutMS=3000,
                socketTimeoutMS=5000,
                tz_aware=True,
            )
        if cliente is None:
            print("[Mongo] Sin MONGO_URI: no se guardará nada (la casa funciona igual)")
            return

        self.db = cliente[nombre_db]
        threading.Thread(target=self._trabajador, daemon=True).start()
        self.recargar_tarjetas()

    # ---- escritura en segundo plano ---------------------------
    def _encolar(self, operacion):
        if self.db is None:
            return
        try:
            self.cola.put_nowait(operacion)
        except queue.Full:
            pass   # si se acumulan 2000 sin internet, se descartan

    def _trabajador(self):
        while True:
            tipo, coleccion, a, b = self.cola.get()
            try:
                if tipo == "insertar":
                    self.db[coleccion].insert_one(a)
                else:
                    self.db[coleccion].update_one(a, {"$set": b}, upsert=True)
            except Exception as error:
                if time.monotonic() - self.ultimo_error > 30:
                    print(f"[Mongo] No se pudo guardar: {error}")
                    self.ultimo_error = time.monotonic()

    def insertar(self, coleccion, documento):
        documento = dict(documento)
        documento.setdefault("timestamp", ahora())
        self._encolar(("insertar", coleccion, documento, None))

    def lectura(self, source, value):
        self.insertar("sensor_readings", {"source": source, "value": value})

    def evento(self, source, status, detalle=""):
        self.insertar("events", {"source": source, "status": status, "detalle": detalle})

    def comando(self, comando, resultado):
        self.insertar("commands", {"source": "dashboard", "comando": comando,
                                   "resultado": resultado})

    def acceso_rfid(self, uid, usuario, concedido, porton_abierto):
        self.insertar("rfid_access", {
            "source": "rfid",
            "uid": uid,
            "usuario": usuario,
            "status": "ACCESO_CONCEDIDO" if concedido else "ACCESO_DENEGADO",
            "porton_abierto": porton_abierto,
        })

    def guardar_estado(self, estado):
        datos = dict(estado)
        datos["timestamp"] = ahora()
        self._encolar(("actualizar", "system_status", {"_id": "casa"}, datos))

    # ---- lecturas (con respaldo si no hay internet) -----------
    def recargar_tarjetas(self):
        if self.db is None:
            return
        try:
            self.tarjetas_cache = {
                t["uid"]: t for t in self.db.rfid_users.find({}, {"_id": 0})
            }
        except Exception as error:
            print(f"[Mongo] No se pudieron leer las tarjetas: {error}")

    def buscar_tarjeta(self, uid):
        """Devuelve el usuario si la tarjeta existe y está activa, si no None."""
        tarjeta = None
        if self.db is not None:
            try:
                tarjeta = self.db.rfid_users.find_one({"uid": uid}, {"_id": 0})
                if tarjeta:
                    self.tarjetas_cache[uid] = tarjeta
            except Exception:
                tarjeta = self.tarjetas_cache.get(uid)   # sin internet: usa la copia
        if tarjeta and tarjeta.get("activo", True):
            return tarjeta
        return None

    def ultimo_estado_ambiente(self, respaldo):
        """Último estado ambiental guardado (regla de ventilación del enunciado)."""
        if self.db is None or time.monotonic() - self.ultimo_fallo_lectura < 30:
            return respaldo   # sin base de datos (o falló hace poco): usa el de memoria
        try:
            doc = self.db.system_status.find_one({"_id": "casa"}, {"ambiente_estado": 1})
            if doc and doc.get("ambiente_estado"):
                return doc["ambiente_estado"]
        except Exception:
            self.ultimo_fallo_lectura = time.monotonic()
        return respaldo
