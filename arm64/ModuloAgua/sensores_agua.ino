const int SENSOR_CISTERNA = A0;
const int SENSOR_TINACO = A1;

void setup() {
    Serial.begin(9600);
}

void loop() {
    int cisterna = analogRead(SENSOR_CISTERNA);
    int tinaco = analogRead(SENSOR_TINACO);

    Serial.print("AGUA,");
    Serial.print(cisterna);
    Serial.print(",");
    Serial.println(tinaco);

    delay(1000);
}
