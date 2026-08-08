// PWM switching load for the conducted-EMI measurement.
// Drives GPIO16 at 5 kHz, 50% duty. The switching creates repeatable
// supply-current activity that appears as conducted noise on the shunt.
// (ESP32 Arduino core 3.x API)

void setup() {
  ledcAttach(16, 5000, 8);   // pin 16, 5 kHz, 8-bit resolution
  ledcWrite(16, 128);        // 128/255 = 50% duty (max switching -> measurable noise)
}

void loop() {}
