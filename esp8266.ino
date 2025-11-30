// blynk and template information to connect api
#define BLYNK_TEMPLATE_ID ""
#define BLYNK_TEMPLATE_NAME ""
#define BLYNK_AUTH_TOKEN ""

#include <ESP8266WiFi.h>
#include <BlynkSimpleEsp8266.h>
#include <Wire.h>
#include <BH1750.h>
#include <DHT.h>

// sensor config
#define DHTPIN D4
#define DHTTYPE DHT11
DHT dht(DHTPIN, DHTTYPE);

BH1750 lightMeter;

// soil moisture
#define SOIL_PIN A0

// relay pin
#define RELAY_PIN D5 

BLYNK_WRITE(V4)  
{
  int state = param.asInt();   // state to trigger relay (on/off)

  if (state == 1) {
    digitalWrite(RELAY_PIN, HIGH);   // if state == 1 --> relay:on
    Serial.println("Blynk: BOM ON");
  } else {
    digitalWrite(RELAY_PIN, LOW);  // if state == 2 --> relay:off
    Serial.println("Blynk: BOM OFF");
  }
}

// wifi info
char ssid[] = "";
char pass[] = "";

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

  // adjust frequency (5000ms -> 5sec) (for testing)
  delay(5000); 
}


