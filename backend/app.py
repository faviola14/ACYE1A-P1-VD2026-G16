# ============================================================
# Backend del dashboard (Subsistema 13)
#
# - Entrega la página web del grupo (frontend/index.html) en "/".
# - Lee MongoDB Atlas para el estado inicial, las gráficas históricas
#   y las tablas de historial.
# - CRUD de tarjetas RFID (bonificación).
#
# Lo que pasa EN VIVO (lecturas, estados, comandos) NO pasa por aquí:
# el navegador lo recibe y lo envía directo por MQTT (WebSockets).
#
# Correr en la Pi, desde la carpeta backend:   python3 app.py
# Abrir en el navegador:                           http://<ip-de-la-pi>:8000
# (8000 es el puerto al que apunta el proxy de frontend/vite.config.js)
# ============================================================

import os
import re
from datetime import datetime, timedelta, timezone

from flask import Flask, abort, jsonify, request, send_from_directory
from pymongo import MongoClient

import config   # lee el .env de la raíz del repositorio

app = Flask(__name__, static_folder=None)
FRONTEND = config.FRONTEND          # frontend/ del grupo (no se modifica desde aquí)
ESTATICOS = config.BASE / "static"  # backend/static/vendor: mqtt.js y Chart.js

cliente = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=4000, tz_aware=True) \
    if config.MONGO_URI else None
db = cliente[config.MONGO_DB] if cliente else None

FUENTES = {"temperatura", "humedad", "gas", "luz", "cisterna", "tinaco"}
HISTORIALES = {"events", "commands", "rfid_access"}
UID_VALIDO = re.compile(r"^[0-9A-F]{4,20}$")


def limpio(documento):
    """Convierte fechas y ObjectId para poder mandarlos como JSON."""
    salida = {}
    for clave, valor in documento.items():
        if isinstance(valor, datetime):
            salida[clave] = valor.isoformat()
        elif isinstance(valor, dict):
            salida[clave] = limpio(valor)
        elif clave == "_id":
            salida[clave] = str(valor)
        else:
            salida[clave] = valor
    return salida


def sin_base():
    return jsonify({"error": "Falta MONGO_URI en el archivo .env"}), 503


@app.get("/")
def inicio():
    """Página principal: el frontend del grupo."""
    return send_from_directory(FRONTEND, "index.html")


@app.get("/style.css")
def estilo_frontend():
    return send_from_directory(FRONTEND, "style.css")


@app.get("/vendor/<path:archivo>")
def librerias(archivo):
    """mqtt.js y Chart.js locales (no hace falta internet en la laptop)."""
    return send_from_directory(ESTATICOS / "vendor", archivo)


@app.get("/favicon.svg")
def icono():
    return send_from_directory(FRONTEND / "public", "favicon.svg")


@app.get("/api/config")
def configuracion():
    return jsonify({"mqtt_ws_puerto": int(os.getenv("MQTT_WS_PUERTO", "9001"))})


@app.get("/api/estado")
def estado():
    if db is None:
        return sin_base()
    doc = db.system_status.find_one({"_id": "casa"})
    return jsonify(limpio(doc) if doc else {})


@app.get("/api/lecturas")
def lecturas():
    if db is None:
        return sin_base()
    fuente = request.args.get("source", "")
    if fuente not in FUENTES:
        return jsonify({"error": f"source debe ser uno de {sorted(FUENTES)}"}), 400
    horas = min(max(float(request.args.get("horas", 1)), 0.1), 48)
    desde = datetime.now(timezone.utc) - timedelta(hours=horas)
    cursor = (db.sensor_readings
              .find({"source": fuente, "timestamp": {"$gte": desde}},
                    {"_id": 0, "timestamp": 1, "value": 1})
              .sort("timestamp", -1)
              .limit(720))
    puntos = [{"t": d["timestamp"].isoformat(), "v": d["value"]} for d in cursor]
    puntos.reverse()
    return jsonify(puntos)


@app.get("/api/historial/<coleccion>")
def historial(coleccion):
    if db is None:
        return sin_base()
    if coleccion not in HISTORIALES:
        return jsonify({"error": "colección no permitida"}), 404
    cursor = db[coleccion].find({}).sort("timestamp", -1).limit(50)
    return jsonify([limpio(d) for d in cursor])


# ---- Rutas que usa el frontend del grupo ------------------------
FUENTE_FRONTEND = {"humedad_ambiente": "humedad"}   # nombre en el frontend -> en Mongo


def limite():
    return min(max(int(request.args.get("limit", 30)), 1), 500)


@app.get("/api/readings")
def readings():
    if db is None:
        return sin_base()
    fuente = request.args.get("source", "")
    fuente = FUENTE_FRONTEND.get(fuente, fuente)
    if fuente not in FUENTES:
        return jsonify({"error": f"source no válido: {fuente}"}), 400
    cursor = (db.sensor_readings.find({"source": fuente}, {"_id": 0, "timestamp": 1, "value": 1})
              .sort("timestamp", -1).limit(limite()))
    filas = [limpio(d) for d in cursor]
    filas.reverse()   # de la más vieja a la más nueva, para la gráfica
    return jsonify(filas)


@app.get("/api/events")
def events():
    if db is None:
        return sin_base()
    return jsonify([limpio(d) for d in db.events.find({}).sort("timestamp", -1).limit(limite())])


@app.get("/api/commands")
def commands():
    if db is None:
        return sin_base()
    filas = []
    for d in db.commands.find({}).sort("timestamp", -1).limit(limite()):
        d = limpio(d)
        c = d.get("comando") or {}
        d["source"] = f"{c.get('subsistema') or c.get('dispositivo', '')}: {c.get('modo') or c.get('accion', '')}"
        d["status"] = d.get("resultado", "")
        filas.append(d)
    return jsonify(filas)


@app.get("/api/rfid")
def rfid():
    if db is None:
        return sin_base()
    filas = []
    for d in db.rfid_access.find({}).sort("timestamp", -1).limit(limite()):
        d = limpio(d)
        d["resultado"] = d.get("status", "")
        filas.append(d)
    return jsonify(filas)


# ---- Tarjetas RFID (rfid_users) ---------------------------------
@app.get("/api/tarjetas")
def tarjetas():
    if db is None:
        return sin_base()
    return jsonify([limpio(d) for d in db.rfid_users.find({}, {"_id": 0}).sort("nombre", 1)])


@app.post("/api/tarjetas")
def agregar_tarjeta():
    if db is None:
        return sin_base()
    datos = request.get_json(silent=True) or {}
    uid = str(datos.get("uid", "")).strip().upper().replace(" ", "")
    nombre = str(datos.get("nombre", "")).strip()[:40]
    if not UID_VALIDO.match(uid) or not nombre:
        return jsonify({"error": "Escribe el UID en hexadecimal (ej. A1B2C3D4) y un nombre"}), 400
    db.rfid_users.update_one({"uid": uid},
                             {"$set": {"uid": uid, "nombre": nombre, "activo": True}},
                             upsert=True)
    return jsonify({"ok": True})


@app.patch("/api/tarjetas/<uid>")
def cambiar_tarjeta(uid):
    if db is None:
        return sin_base()
    datos = request.get_json(silent=True) or {}
    resultado = db.rfid_users.update_one({"uid": uid.upper()},
                                         {"$set": {"activo": bool(datos.get("activo"))}})
    if resultado.matched_count == 0:
        return jsonify({"error": "No existe esa tarjeta"}), 404
    return jsonify({"ok": True})


@app.delete("/api/tarjetas/<uid>")
def borrar_tarjeta(uid):
    if db is None:
        return sin_base()
    db.rfid_users.delete_one({"uid": uid.upper()})
    return jsonify({"ok": True})


if __name__ == "__main__":
    puerto = int(os.getenv("DASHBOARD_PUERTO", "8000"))
    print(f"Dashboard en http://0.0.0.0:{puerto}  (Ctrl+C para detener)")
    if db is None:
        print("Aviso: falta MONGO_URI en .env; las gráficas y tablas no tendrán datos")
    app.run(host="0.0.0.0", port=puerto)
