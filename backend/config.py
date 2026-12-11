# Configuración de la casa inteligente (lo que se ajusta en la maqueta)
# El archivo .env va en la carpeta backend/ (junto a .env.example).
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent      # carpeta backend/
RAIZ = BASE.parent                          # carpeta del repositorio
BIN = BASE / "bin"                          # ejecutables ARM64 (los crea compilar_arm.sh)
FRONTEND = RAIZ / "frontend"

# Lee el archivo .env (MONGO_URI, etc.) si existe
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env")
except ImportError:
    pass

# ---- Comunicación con el Arduino Mega ----------------------
PUERTO_SERIAL = os.getenv("PUERTO_SERIAL", "/dev/ttyACM0")
BAUDIOS = 9600

# ---- Pines de la Raspberry Pi (numeración GPIO) ------------
PIN_BUZZER = 17       # pin físico 11
PIN_VENTILADOR = 27   # pin físico 13 -> IN1 del relé
PIN_BOMBA = 22        # pin físico 15 -> IN2 del relé
PIN_LUCES = 23        # pin físico 16 -> base del 2N2222 (con 1 kΩ)

# ---- Monitoreo ambiental (este SÍ se decide en Python) ------
TEMP_ADVERTENCIA = 30.0   # °C: desde aquí ADVERTENCIA
TEMP_EMERGENCIA = 35.0    # °C: desde aquí EMERGENCIA

# ---- Tiempos -----------------------------------------------
SEGUNDOS_CICLO = 1.0              # cada cuánto se llama a los ARM
SEGUNDOS_GUARDAR_LECTURAS = 5     # cada cuánto se guardan lecturas en Mongo
PAUSA_BOMBA = 5                   # pausa mínima entre ciclos de bombeo

# ---- MQTT ----------------------------------------------------
MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PUERTO = int(os.getenv("MQTT_PUERTO", "1883"))

# ---- MongoDB Atlas -------------------------------------------
MONGO_URI = os.getenv("MONGO_URI", "")
MONGO_DB = os.getenv("MONGO_DB", "casa_inteligente")

# ---- Solo para pruebas en una PC (no tocar en la Pi) ---------
ARM_EMULADOR = os.getenv("ARM_EMULADOR", "")   # ej. "qemu-aarch64"
