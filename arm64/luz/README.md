# Módulo 3 — Iluminación exterior
Umbral provisional 400. ARM64 retorna 1 (ON), 2 (OFF), 0 (entrada inválida). Coordinar utils.s con el grupo.

## Ubuntu
`sudo apt install make binutils-aarch64-linux-gnu qemu-user gdb-multiarch mosquitto mosquitto-clients python3-venv`
`make clean && make && make test` (15 pruebas).
`qemu-aarch64 ./control_luz 400; echo $?`

## GDB en Ubuntu (dos terminales)
Terminal 1: `qemu-aarch64 -g 1234 ./control_luz 400`
Terminal 2: `gdb-multiarch ./control_luz`, luego `target remote localhost:1234`, `break salir`, `continue`, `info registers x19 x0 x8`, `stepi`, `info registers x8`, `continue`. Repetir con 401 reiniciando QEMU y GDB. x0 contiene el retorno; x8 será 93 después de stepi.
En Pi ARM64: `make clean && make && make test`; usar `gdb ./control_luz`, `break salir`, `run 400`.

## Python
`python3 -m venv .venv`; `source .venv/bin/activate`; `pip install -r requirements.txt`; `cp .env.example .env`; `sudo systemctl start mosquitto`; `python iluminacion.py`.
SIMULACION=1 genera lecturas sin hardware. MONGO_URI vacío omite persistencia; configurar URI y acceso Atlas para entrega. No compartir .env.

## MQTT (contrato propuesto, acordar con equipo)
`mosquitto_sub -t 'casa/#' -v`
`mosquitto_pub -t casa/control/manual -m '{"subsistema":"luces","modo":"MANUAL"}'`
`mosquitto_pub -t casa/control/remoto -m '{"subsistema":"luces","estado":"ON"}'`
`mosquitto_pub -t casa/control/manual -m '{"subsistema":"luces","modo":"AUTOMATICO"}'`

## Arduino Uno
LDR entre 5V y A0; resistencia 10k entre A0 y GND. D7 -> resistencia 330 ohm -> ánodo LED; cátodo a GND. USB a Pi. Cargar sketch, cerrar monitor serial, configurar SERIAL_PORT y SIMULACION=0. No conectar 5V a GPIO de Pi. Ajustar umbral en ARM64 según lecturas.

## Integración grupal pendiente
El sketch y Python son una demostración autónoma del módulo, no sustituyen el firmware ni el proceso central compartido. Integrar lectura LDR y comandos LED en el firmware común; un solo dueño del puerto serial. Acordar JSON, colecciones, LCD y dashboard con equipo. Si el backend ya persiste MQTT, evitar duplicados. Broker local de prueba sin autenticación: no exponer a Internet. No se ha validado hardware ni Atlas.
