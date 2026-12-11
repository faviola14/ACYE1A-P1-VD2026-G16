# Prueba del Subsistema 12 (MongoDB Atlas) sin hardware.
# Guarda un documento de ejemplo en cada colección usando db.py
# y después cuenta cuántos hay.
#
# Requisitos:  sudo apt install -y python3-pymongo python3-dnspython python3-dotenv
#              .env con MONGO_URI en backend/ (copiar .env.example)
# Correr desde la carpeta backend:  python3 pruebas/prueba_mongo.py
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config               # noqa: E402
from db import BaseDatos    # noqa: E402

db = BaseDatos(config.MONGO_URI, config.MONGO_DB)
if db.db is None:
    raise SystemExit("Falta MONGO_URI en el archivo .env")

db.lectura("temperatura", 26.4)
db.lectura("gas", 85)
db.evento("gas_estado", "GAS_NORMAL", "prueba")
db.comando({"topic": "casa/control/remoto", "subsistema": "luces", "accion": "ON"}, "EJECUTADO")
db.acceso_rfid("A1B2C3D4", "Prueba", True, 1)
db.guardar_estado({"estado_global": "NORMAL", "ambiente_estado": "NORMAL"})

print("Guardando en segundo plano...")
time.sleep(4)   # db.py guarda con un hilo aparte

for coleccion in ("sensor_readings", "events", "commands", "rfid_access", "rfid_users", "system_status"):
    print(f"  {coleccion}: {db.db[coleccion].count_documents({})} documentos")
print("Último estado:", db.db.system_status.find_one({"_id": "casa"}, {"_id": 0}))
