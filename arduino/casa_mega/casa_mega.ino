// ============================================================
// casa_mega.ino - Arduino Mega de la casa inteligente (Grupo 16)
//
// El Mega LEE los sensores y CONTROLA la LCD, el servo del portón,
// las luces y el lector RFID. No decide nada: las decisiones las
// toma la Raspberry Pi con los módulos ARM64.
//
// ENVÍA a la Raspberry Pi:
//   GAS:<0-1023>               MQ-2          A0
//   AGUA,<cisterna>,<tinaco>   2 YL-69       A1, A2
//   LUZ:<0-1023>               LDR           A3
//   GARAJE:<cm> o GARAJE:ERROR ultrasónico   TRIG 7, ECHO 8
//   AUTO:<0|1>                 1 = algo a menos de DISTANCIA_AUTO cm
//   TEMP:<°C>  HUM:<%>         DHT11         pin 6
//   RFID:<UID>                 RC522         SDA 53, SCK 52, MOSI 51, MISO 50, RST 5
//
// RECIBE de la Raspberry Pi:
//   PORTON:ABRIR / PORTON:CERRAR   (o A / C)   servo en el pin 9
//   LUZ:ON / LUZ:OFF                           LEDs en el pin 10
//   LCD:<linea 1>|<linea 2>                    LCD 16x2 I2C (SDA 20, SCL 21)
//   RFID:OK / RFID:DENIED                      mensaje en la LCD
//
// Librerías: DHT sensor library (Adafruit), LiquidCrystal I2C
// (Frank de Brabander) y MFRC522 (GithubCommunity).
// ============================================================

#include <SPI.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <Servo.h>
#include <DHT.h>
#include <MFRC522.h>

// ==============================
// PINES DE LOS SENSORES
// ==============================

const int SENSOR_GAS = A0;
const int SENSOR_CISTERNA = A1;
const int SENSOR_TINACO = A2;
const int SENSOR_LUZ = A3;

const int TRIG = 7;
const int ECHO = 8;
const int PIN_SERVO = 9;
const int PIN_LEDS = 10;

const int PIN_RFID_RST = 5;    // pin DIGITAL 5
const int PIN_RFID_SS = 53;    // SDA del RC522

// Distancia (cm) para decir que hay un auto u obstrucción.
// El Mega solo lo informa con AUTO:0/1; la decisión de cerrar es del ARM.
const int DISTANCIA_AUTO = 20;

// ==============================
// SENSOR DHT11
// ==============================

#define DHTPIN 6
#define DHTTYPE DHT11

DHT dht(DHTPIN, DHTTYPE);

// ==============================
// SERVO, PANTALLA LCD Y RFID
// ==============================

Servo porton;
LiquidCrystal_I2C lcd(0x27, 16, 2);
MFRC522 rfid(PIN_RFID_SS, PIN_RFID_RST);

const int PORTON_CERRADO = 0;
const int PORTON_ABIERTO = 90;

// ==============================
// VARIABLES GENERALES
// ==============================

unsigned long ultimaLectura = 0;
unsigned long ultimaLecturaDHT = 0;
unsigned long ultimaRevisionRfid = 0;

const unsigned long INTERVALO = 1000;
const unsigned long INTERVALO_DHT = 2000;

String comando = "";
bool abierto = false;

// ==============================
// PANTALLA LCD
// ==============================

void mostrarLCD(String linea1, String linea2) {
  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print(linea1.substring(0, 16));

  lcd.setCursor(0, 1);
  lcd.print(linea2.substring(0, 16));
}

// ==============================
// CONTROL DEL PORTON
// ==============================

void abrirPorton() {
  porton.write(PORTON_ABIERTO);
  abierto = true;
  mostrarLCD("GARAJE", "Porton abierto");
}

void cerrarPorton() {
  porton.write(PORTON_CERRADO);
  abierto = false;
  mostrarLCD("GARAJE", "Porton cerrado");
}

// ==============================
// SENSOR ULTRASONICO
// ==============================

float medirDistancia() {
  digitalWrite(TRIG, LOW);
  delayMicroseconds(2);

  digitalWrite(TRIG, HIGH);
  delayMicroseconds(10);

  digitalWrite(TRIG, LOW);

  unsigned long duracion = pulseIn(
    ECHO, HIGH, 30000UL
  );

  if (duracion == 0) {
    return -1;
  }

  return duracion * 0.0343 / 2.0;
}

// ==============================
// CONTROL DE ILUMINACION
// ==============================

void encenderLuces() {
  digitalWrite(PIN_LEDS, HIGH);
}

void apagarLuces() {
  digitalWrite(PIN_LEDS, LOW);
}

// ==============================
// RFID
// ==============================

// ¿El lector responde? 0x00 o 0xFF = no hay comunicación
bool rfidResponde() {
  byte version = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  return version != 0x00 && version != 0xFF;
}

// Arranca el lector con un reinicio "a mano"; reintenta hasta 5 veces
void iniciarRfid() {
  for (int intento = 0; intento < 5; intento++) {
    digitalWrite(PIN_RFID_SS, HIGH);
    digitalWrite(PIN_RFID_RST, LOW);
    delay(50);
    digitalWrite(PIN_RFID_RST, HIGH);
    delay(50);
    rfid.PCD_Init();
    delay(50);
    rfid.PCD_SetAntennaGain(rfid.RxGain_max);
    if (rfidResponde()) {
      break;
    }
    delay(200);
  }
  rfid.PCD_DumpVersionToSerial();   // 0x92 = lector bien conectado
}

void revisarRfid() {
  if (!rfid.PICC_IsNewCardPresent() ||
      !rfid.PICC_ReadCardSerial()) {
    return;
  }

  Serial.print("RFID:");
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) {
      Serial.print("0");
    }
    Serial.print(rfid.uid.uidByte[i], HEX);
  }
  Serial.println();

  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();
}

// ==============================
// COMANDOS DE RASPBERRY PI
// ==============================

void procesarComando(String mensaje) {

  mensaje.trim();

  if (mensaje == "A" ||
      mensaje == "PORTON:ABRIR") {

    abrirPorton();

  } else if (mensaje == "C" ||
             mensaje == "PORTON:CERRAR") {

    // La obstrucción ya la evaluó el módulo ARM timer_garaje con AUTO:0/1
    cerrarPorton();

  } else if (mensaje == "LUZ:ON") {

    encenderLuces();

  } else if (mensaje == "LUZ:OFF") {

    apagarLuces();

  } else if (mensaje.startsWith("LCD:")) {

    String texto = mensaje.substring(4);
    int separador = texto.indexOf('|');

    if (separador >= 0) {
      mostrarLCD(
        texto.substring(0, separador),
        texto.substring(separador + 1)
      );
    } else {
      mostrarLCD(texto, "");
    }

  } else if (mensaje == "RFID:OK") {

    mostrarLCD("ACCESO", "Permitido");

  } else if (mensaje == "RFID:DENIED") {

    mostrarLCD("ACCESO", "Denegado");
  }
}

// ==============================
// RECEPCION SERIAL
// ==============================

void recibirComandos() {

  while (Serial.available() > 0) {

    char c = Serial.read();

    if (comando.length() == 0 &&
        (c == 'A' || c == 'C')) {

      procesarComando(String(c));

    } else if (c == '\n') {

      procesarComando(comando);
      comando = "";

    } else if (c != '\r') {

      if (comando.length() < 100) {
        comando += c;
      } else {
        comando = "";
      }
    }
  }
}

// ==============================
// LECTURA DE SENSORES
// ==============================

void enviarLecturas() {

  int gas = analogRead(SENSOR_GAS);

  int cisterna =
    1023 - analogRead(SENSOR_CISTERNA);

  int tinaco =
    1023 - analogRead(SENSOR_TINACO);

  int luz =
    1023 - analogRead(SENSOR_LUZ);

  float distancia = medirDistancia();

  // Sensor de gas
  Serial.print("GAS:");
  Serial.println(gas);

  // Sensores de agua
  Serial.print("AGUA,");
  Serial.print(cisterna);
  Serial.print(",");
  Serial.println(tinaco);

  // Sensor de luz
  Serial.print("LUZ:");
  Serial.println(luz);

  // Sensor ultrasonico
  Serial.print("GARAJE:");

  if (distancia > 0 && distancia <= 400) {
    Serial.println(distancia, 2);
  } else {
    Serial.println("ERROR");
  }

  // Presencia de auto u obstrucción (lo usa el módulo ARM del garaje)
  Serial.print("AUTO:");
  if (distancia > 0 && distancia <= DISTANCIA_AUTO) {
    Serial.println(1);
  } else {
    Serial.println(0);
  }
}

// ==============================
// TEMPERATURA Y HUMEDAD
// ==============================

void enviarDHT() {

  float humedad = dht.readHumidity();
  float temperatura = dht.readTemperature();

  if (!isnan(humedad) &&
      !isnan(temperatura)) {

    Serial.print("TEMP:");
    Serial.println(temperatura, 2);

    Serial.print("HUM:");
    Serial.println(humedad, 2);

  } else {

    Serial.println("ERROR: Sensor DHT");
  }
}

// ==============================
// CONFIGURACION INICIAL
// ==============================

void setup() {

  Serial.begin(9600);

  dht.begin();

  pinMode(SENSOR_GAS, INPUT);
  pinMode(SENSOR_CISTERNA, INPUT);
  pinMode(SENSOR_TINACO, INPUT);
  pinMode(SENSOR_LUZ, INPUT);

  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);

  pinMode(PIN_LEDS, OUTPUT);

  digitalWrite(TRIG, LOW);
  digitalWrite(PIN_LEDS, LOW);

  // RFID
  pinMode(PIN_RFID_SS, OUTPUT);
  pinMode(PIN_RFID_RST, OUTPUT);
  SPI.begin();
  delay(100);
  iniciarRfid();

  porton.attach(PIN_SERVO);
  porton.write(PORTON_CERRADO);

  Wire.begin();
  Wire.setWireTimeout(3000, true);   // si la LCD no responde, no se traba
  lcd.init();
  lcd.backlight();

  mostrarLCD("Casa Inteligente", "Grupo 16");

  delay(1500);
}

// ==============================
// CICLO PRINCIPAL
// ==============================

void loop() {

  recibirComandos();
  revisarRfid();

  unsigned long ahora = millis();

  if (ahora - ultimaLectura >= INTERVALO) {

    ultimaLectura = ahora;
    enviarLecturas();
  }

  if (ahora - ultimaLecturaDHT >= INTERVALO_DHT) {

    ultimaLecturaDHT = ahora;
    enviarDHT();
  }

  // Cada 5 s: si el lector RFID dejó de responder, se vuelve a arrancar
  if (ahora - ultimaRevisionRfid >= 5000) {

    ultimaRevisionRfid = ahora;
    if (!rfidResponde()) {
      iniciarRfid();
    }
  }
}
