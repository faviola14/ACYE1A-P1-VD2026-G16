# Prueba del subsistema de gas: Mega (MQ-2) -> ARM64 -> ventilador y buzzer
# Correr desde la carpeta backend (después de ./compilar_arm.sh):  python3 pruebas/prueba_gas.py
import serial
import subprocess
import time
from pathlib import Path
from gpiozero import Buzzer, OutputDevice

BINARIO = Path(__file__).resolve().parent.parent / "bin" / "evaluar_gas"

buzzer = Buzzer(17)                                                   # pin 11
ventilador = OutputDevice(27, active_high=False, initial_value=False)  # pin 13 (IN1)

estado = 1
nombres = {1: "AIRE LIMPIO", 2: "PRECAUCION", 3: "PELIGRO"}

ser = serial.Serial("/dev/ttyACM0", 9600, timeout=2)
time.sleep(2)
print("Leyendo MQ-2... (Ctrl+C para salir)")

try:
    while True:
        linea = ser.readline().decode(errors="ignore").strip()
        if not linea.startswith("GAS:"):
            continue
        try:
            lectura = int(linea[4:])
        except ValueError:
            continue

        codigo = subprocess.run([str(BINARIO), str(lectura), str(estado)]).returncode

        if codigo in (1, 2, 3):
            estado = codigo
            if estado == 1:
                ventilador.off()
                buzzer.off()
            elif estado == 2:
                ventilador.on()
                buzzer.off()
            else:
                ventilador.on()
                buzzer.on()
            print(f"Lectura {lectura} -> {nombres[estado]}")
        else:
            print(f"Lectura {lectura} -> error en ARM")
except KeyboardInterrupt:
    pass
finally:
    ventilador.off()
    buzzer.off()
    ser.close()
    print("Apagado")
