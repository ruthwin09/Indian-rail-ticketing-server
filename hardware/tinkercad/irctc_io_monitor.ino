// ============================================================================
// Tinkercad Circuits Interfacing Sketch: IRCTC Memory & DMA Hardware Monitor
// Board: Arduino Uno (ATmega328P)
// Connections:
//   Pin 2  -> Pushbutton (External Interrupt INT0: Trigger 10 AM Tatkal Surge)
//   Pin 8  -> Green LED  (L1 Cache Hit Indicator)
//   Pin 9  -> Red LED    (L1 Cache Miss Indicator)
//   Pin 10 -> Blue LED   (DMA Storage Burst Active)
//   Pins 12, 11, 5, 4, 3, 6 -> 16x2 LCD (RS, E, D4, D5, D6, D7)
// ============================================================================
#include <LiquidCrystal.h>

LiquidCrystal lcd(12, 11, 5, 4, 3, 6);

const int BTN_TATKAL_IRQ = 2;
const int LED_HIT  = 8;
const int LED_MISS = 9;
const int LED_DMA  = 10;

volatile bool tatkalSurgeActive = false;
unsigned long cacheHits = 0;
unsigned long cacheMisses = 0;
unsigned long dmaCyclesSaved = 0;

void onTatkalInterrupt() {
  tatkalSurgeActive = !tatkalSurgeActive;
}

void setup() {
  pinMode(BTN_TATKAL_IRQ, INPUT_PULLUP);
  pinMode(LED_HIT, OUTPUT);
  pinMode(LED_MISS, OUTPUT);
  pinMode(LED_DMA, OUTPUT);

  attachInterrupt(digitalPinToInterrupt(BTN_TATKAL_IRQ), onTatkalInterrupt, FALLING);

  lcd.begin(16, 2);
  lcd.print("IRCTC COA Node");
  lcd.setCursor(0, 1);
  lcd.print("Ready: Normal");
  Serial.begin(9600);
}

void loop() {
  // Simulate booking memory access (higher miss contention during Tatkal surge)
  int roll = random(0, 100);
  int hitThreshold = tatkalSurgeActive ? 74 : 91;

  if (roll < hitThreshold) {
    cacheHits++;
    digitalWrite(LED_HIT, HIGH);
    digitalWrite(LED_MISS, LOW);
  } else {
    cacheMisses++;
    digitalWrite(LED_HIT, LOW);
    digitalWrite(LED_MISS, HIGH);

    // Trigger simulated DMA burst flush on dirty eviction / PNR commit
    digitalWrite(LED_DMA, HIGH);
    dmaCyclesSaved += 940;
    delay(40);
    digitalWrite(LED_DMA, LOW);
  }

  unsigned long total = cacheHits + cacheMisses;
  int hitPct = total > 0 ? (int)((cacheHits * 100UL) / total) : 0;

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print(tatkalSurgeActive ? "TATKAL " : "NORMAL ");
  lcd.print("Hit:");
  lcd.print(hitPct);
  lcd.print("%");

  lcd.setCursor(0, 1);
  lcd.print("DMA Sav:");
  lcd.print(dmaCyclesSaved / 1000);
  lcd.print("k cyc");

  Serial.print("Mode=");
  Serial.print(tatkalSurgeActive ? "TATKAL" : "NORMAL");
  Serial.print(",Hits=");
  Serial.print(cacheHits);
  Serial.print(",Misses=");
  Serial.print(cacheMisses);
  Serial.print(",DMASaved=");
  Serial.println(dmaCyclesSaved);

  delay(250);
}
