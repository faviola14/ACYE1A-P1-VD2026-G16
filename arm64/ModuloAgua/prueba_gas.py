import serial
from gpiozero import Buzzer

arduino = serial.Serial("/dev/ttyACM0", 9600, timeout=2)
buzzer = Buzzer(27)

UMBRAL_GAS = 600

try:
    while True:
        linea = arduino.readline().decode(errors="ignore").strip()

        if linea.startswith("GAS:"):
            try:
                gas = int(linea.split(":")[1])
            except ValueError:
                continue

            print("Nivel de gas:", gas)

            if gas >= UMBRAL_GAS:
                buzzer.on()
                print("ALERTA: GAS DETECTADO")
            else:
                buzzer.off()
                print("Estado: NORMAL")

except KeyboardInterrupt:
    print("Programa detenido")

finally:
    buzzer.off()
    buzzer.close()
    arduino.close()
