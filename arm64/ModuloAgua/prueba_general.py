import serial
import subprocess
import time
import math
from gpiozero import Buzzer

arduino = serial.Serial("/dev/ttyACM0", 9600, timeout=2)
buzzer = Buzzer(27)

UMBRAL_GAS = 600
DISTANCIA_AUTO = 20

alarma_gas = False
alarma_garaje = False
porton_abierto = 0

def ejecutar(programa, *datos):
    return subprocess.run(
        ["./" + programa] + [str(d) for d in datos],
        timeout=2
    ).returncode

try:
    time.sleep(3)

    # Apertura simulada para la prueba
    arduino.write(b'A')
    porton_abierto = 1
    inicio = time.monotonic()

    print("INICIANDO PRUEBA GENERAL")
    print("Porton abierto")

    while True:
        linea = arduino.readline().decode(
            errors="ignore"
        ).strip()

        # MODULO DE GAS
        if linea.startswith("GAS:"):
            gas = int(linea.split(":")[1])
            alarma_gas = gas >= UMBRAL_GAS

            print("GAS:", gas,
                  "ALERTA" if alarma_gas else "NORMAL")

        # MODULO DE AGUA
        elif linea.startswith("AGUA,"):
            _, cisterna, tinaco = linea.split(",")

            resultado = ejecutar(
                "control_bomba", cisterna, tinaco
            )

            print("CISTERNA:", cisterna)
            print("TINACO:", tinaco)
            print("BOMBA:", "ON" if resultado == 1 else "OFF")

        # MODULO DEL GARAJE
        elif linea.startswith("GARAJE:"):
            lectura = linea.split(":")[1]

            if lectura == "ERROR":
                print("GARAJE: Error de sensor")
            else:
                distancia = float(lectura)

                if math.isfinite(distancia) and distancia > 0:
                    obstruccion = int(distancia <= DISTANCIA_AUTO)
                    segundos = int(time.monotonic() - inicio)

                    resultado = ejecutar(
                        "timer_garaje",
                        porton_abierto,
                        min(segundos, 1023),
                        obstruccion
                    )

                    print("DISTANCIA:", distancia, "cm")
                    print("TIEMPO:", segundos, "s")
                    print("OBSTRUCCION:", obstruccion)
                    print("RETORNO ARM64:", resultado)

                    if resultado == 1:
                        arduino.write(b'C')
                        porton_abierto = 0
                        alarma_garaje = False
                        print("PORTON CERRADO")

                    elif resultado == 2:
                        alarma_garaje = True
                        print("ALERTA: OBSTRUCCION")

                    else:
                        print("GARAJE: ESPERA")

            print("---------------------------")

        # Buzzer compartido
        if alarma_gas or alarma_garaje:
            buzzer.on()
        else:
            buzzer.off()

except KeyboardInterrupt:
    print("Prueba finalizada")

finally:
    buzzer.off()
    buzzer.close()
    arduino.close()
