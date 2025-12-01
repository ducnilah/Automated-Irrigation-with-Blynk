// blynk and template information to connect api
#define BLYNK_TEMPLATE_ID ""
#define BLYNK_TEMPLATE_NAME ""
#define BLYNK_AUTH_TOKEN ""

#include <ESP8266WiFi.h>
#include <BlynkSimpleEsp8266.h>
#include <Wire.h>
#include <BH1750.h>
#include <DHT.h>
#include <time.h>

// sensor config
#define DHTPIN D4
#define DHTTYPE DHT11
DHT dht(DHTPIN, DHTTYPE);

BH1750 lightMeter;

// soil moisture
#define SOIL_PIN A0

// relay pin
#define RELAY_PIN D5

// timezone (UTC+7)
const long gmtOffsetSeconds = 7 * 3600;
const int daylightOffsetSeconds = 0;

// hẹn giờ tưới tự động
int lastWaterDay = -1;                // đánh dấu ngày đó đã tưới hay chưa
bool wateringActive = false;
unsigned long wateringUntilMillis = 0;
const unsigned long WATER_DURATION_MS = 10UL * 1000UL; // 10 giây

// gửi sensor mỗi 5s
const unsigned long SENSOR_INTERVAL = 5000UL;
unsigned long lastSensorMillis = 0;

BLYNK_WRITE(V4)  
{
  int state = param.asInt();   // state to trigger relay (on/off)

  if (state == 1) {
    digitalWrite(RELAY_PIN, HIGH);   // if state == 1 --> relay:on
    Serial.println("Blynk: SYSTEM ON");
  } else {
    digitalWrite(RELAY_PIN, LOW);  // if state == 2 --> relay:off
    Serial.println("Blynk: SYSTEM OFF");
  }
}

// wifi info
char ssid[] = "";
char pass[] = "";

void startWatering(unsigned long durationMs) {
  if (!wateringActive) {
    digitalWrite(RELAY_PIN, HIGH); // bật relay
    wateringUntilMillis = millis() + durationMs;
    wateringActive = true;
    Serial.println("Auto watering START");
    Blynk.virtualWrite(V4, 1);
  }
}

void stopWatering() {
  if (wateringActive) {
    digitalWrite(RELAY_PIN, LOW); // tắt relay
    wateringActive = false;
    Serial.println("Auto watering STOP");
    Blynk.virtualWrite(V4, 0);
  }
}

void setup()
{
  Serial.begin(115200);

  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);

  // initialize sensors
  dht.begin();
  Wire.begin();
  lightMeter.begin();

  // connect blynk
  Blynk.begin(BLYNK_AUTH_TOKEN, ssid, pass);

  Serial.println("ESP initialized");
}

void loop()
{
  Blynk.run();

  // kiểm tra và tắt tưới nếu đã hết thời gian
  if (wateringActive && millis() > wateringUntilMillis) {
    stopWatering();
  }

  // đồng bộ thời gian từ NTP và kiểm tra giờ tự động tưới
  struct tm timeinfo;
  if (getLocalTime(&timeinfo)) {
    // 6h00 mỗi ngày
    if (timeinfo.tm_hour == 6 && timeinfo.tm_min == 0 && lastWaterDay != timeinfo.tm_yday) {
      startWatering(WATER_DURATION_MS);
      lastWaterDay = timeinfo.tm_yday; // đánh dấu đã tưới trong ngày này
      Serial.printf("Auto watering triggered at %02d:%02d:%02d, yday=%d\n", timeinfo.tm_hour, timeinfo.tm_min, timeinfo.tm_sec, timeinfo.tm_yday);
    }
  } else {
    Serial.println("No NTP time yet");
  }

  // đọc cảm biến và gửi lên Blynk
  if (millis() - lastSensorMillis >= SENSOR_INTERVAL) {
    lastSensorMillis = millis();

  // get values from sensors
  float h = dht.readHumidity();
  float t = dht.readTemperature();
  float lux = lightMeter.readLightLevel();
  int soilRaw = analogRead(SOIL_PIN);
  int soil = map(soilRaw, 1023, 0, 0, 100); // map value so the scale would be 0 -> 100

  // log value (for testing)
  Serial.print("Temp: ");
  Serial.print(t);
  Serial.print("  Hum: ");
  Serial.print(h);
  Serial.print("  Soil: ");
  Serial.print(soil);
  Serial.print("%  Light: ");
  Serial.println(lux);

  Blynk.virtualWrite(V0, t);
  Blynk.virtualWrite(V1, h);
  Blynk.virtualWrite(V2, soil);
  Blynk.virtualWrite(V3, lux);

  // adjust frequency
  delay(5000); 
}


