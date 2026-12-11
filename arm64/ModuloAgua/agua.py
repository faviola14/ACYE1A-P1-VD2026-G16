import serial
import subprocess
import time
from pathlib import Path
from gpiozero import OutputDevice

PUERTO = "/dev/ttyACM0"
BAUDIOS = 9600
PIN_RELE = 17
PAUSA_SEGURIDAD = 5

BINARIO = Path(__file__).resolve().parent / "control_bomba"

bomba = OutputDevice(
    PIN_RELE,
    active_high=False,
    initial_value=False
)

ultimo_apagado = time.monotonic()


def apagar_bomba():
    global ultimo_apagado

    if bomba.value:
        ultimo_apagado = time.monotonic()

    bomba.off()


try:
    with serial.Serial(PUERTO, BAUDIOS, timeout=2) as arduino:
        time.sleep(2)

        while True:
            try:
                linea = arduino.readline().decode().strip()
                partes = linea.split(",")

                if len(partes) != 3 or partes[0] != "AGUA":
                    apagar_bomba()
                    ultimo_apagado = time.monotonic()
                    print("Sin datos validos. Bomba OFF")
                    continue

                _, cisterna, tinaco = partes

                resultado = subprocess.run(
                    [str(BINARIO), cisterna, tinaco],
                    timeout=2
                )

                codigo = resultado.returncode

                if codigo == 1:
                    if time.monotonic() - ultimo_apagado >= PAUSA_SEGURIDAD:
                        bomba.on()
                else:
                    apagar_bomba()

                print("Cisterna:", cisterna)
                print("Tinaco:", tinaco)
                print("Retorno ARM64:", codigo)
                print("Bomba:", "ON" if bomba.value else "OFF")
                print("--------------------")

            except (ValueError, OSError, subprocess.TimeoutExpired) as error:
                apagar_bomba()
                ultimo_apagado = time.monotonic()
                print("Error:", error)
                print("Bomba OFF por seguridad")

except KeyboardInterrupt:
    print("Programa detenido")

except serial.SerialException as error:
    print("Error de comunicacion:", error)

finally:
    bomba.off()
    bomba.close()