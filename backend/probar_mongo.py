# Prueba la conexión a MongoDB Atlas y registra la primera tarjeta (opcional)
# Uso (desde la carpeta backend):
#       python3 probar_mongo.py
#       python3 probar_mongo.py A1B2C3D4 Dalio     <- agrega esa tarjeta
import sys

from pymongo import MongoClient

import config

if not config.MONGO_URI:
    sys.exit("Falta MONGO_URI en el archivo .env")

cliente = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=6000)
try:
    cliente.admin.command("ping")
except Exception as error:
    sys.exit(f"No se pudo conectar a Atlas: {error}\n"
             "Revisa la contraseña, Network Access (0.0.0.0/0) y que la red no bloquee el puerto 27017.")

db = cliente[config.MONGO_DB]
print(f"Conectado a Atlas. Base de datos: {config.MONGO_DB}")

if len(sys.argv) == 3:
    uid, nombre = sys.argv[1].upper(), sys.argv[2]
    db.rfid_users.update_one({"uid": uid}, {"$set": {"uid": uid, "nombre": nombre, "activo": True}},
                             upsert=True)
    print(f"Tarjeta {uid} de {nombre} registrada")

for coleccion in ("sensor_readings", "events", "commands", "rfid_access", "rfid_users", "system_status"):
    print(f"  {coleccion}: {db[coleccion].count_documents({})} documentos")
