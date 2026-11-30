#include "sensores.h"

#include <DHT.h>
#include <driver/gpio.h>

#include "config.h"

// ---------------------------------------------------------------------------
// Configuración de la sonda de suelo (revisada al compilar)
// ---------------------------------------------------------------------------
#ifndef SUELO_TIPO
#error "Falta SUELO_TIPO en config.h (RESISTIVO o CAPACITIVO). Mira config.example.h"
#endif
#ifndef SUELO_SENSOR
#error "Falta SUELO_SENSOR en config.h (ej. \"dfrobot_v2\"). Mira config.example.h"
#endif
#ifndef SUELO_T_ESTAB_MS
#define SUELO_T_ESTAB_MS 200
#endif

#if SUELO_TIPO == CAPACITIVO
#if SUELO_ALIM_GPIO >= 0
#error "Con SUELO_TIPO CAPACITIVO usa SUELO_ALIM_GPIO -1: la sonda capacitiva va siempre alimentada (pin V)"
#endif
#elif SUELO_TIPO != RESISTIVO
#error "SUELO_TIPO debe ser RESISTIVO o CAPACITIVO"
#endif

static DHT dht(PIN_DHT, DHT11);

// Margen de seguridad: si por cualquier motivo la sonda sigue encendida más
// de esto, se apaga igual (no debería pasar nunca).
static const uint32_t SUELO_ENCENDIDA_MAX_MS = SUELO_T_ESTAB_MS + 1000;

bool sueloAlimentadaPorGpio() { return SUELO_ALIM_GPIO >= 0; }

void apagarSondaSuelo() {
#if SUELO_ALIM_GPIO >= 0
  digitalWrite(SUELO_ALIM_GPIO, LOW);   // primero el nivel, después la salida: sin pulso
  pinMode(SUELO_ALIM_GPIO, OUTPUT);
  digitalWrite(SUELO_ALIM_GPIO, LOW);
  // Máxima corriente de salida (~40 mA): la sonda puede pedir más de 20 mA
  gpio_set_drive_capability((gpio_num_t)SUELO_ALIM_GPIO, GPIO_DRIVE_CAP_3);
#endif
}

void encenderSondaSuelo() {
#if SUELO_ALIM_GPIO >= 0
  digitalWrite(SUELO_ALIM_GPIO, HIGH);
#endif
}

void iniciarSensores() {
  apagarSondaSuelo();
  dht.begin();

  // Suelo: atenuación de 11 dB para medir hasta ~3,1 V
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_SUELO, ADC_11db);
}

// ---------------------------------------------------------------------------
// Aire (DHT11). La librería no vuelve a consultar el sensor antes de 2 s:
// temperatura y humedad salen de la misma medición.
// ---------------------------------------------------------------------------
LecturaAire leerAire() {
  LecturaAire r;
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (!isnan(t)) {
    r.tempValida = true;
    r.temp = t;
  }
  if (!isnan(h)) {
    r.humValida = true;
    r.hum = h;
  }
  return r;
}

// ---------------------------------------------------------------------------
// Suelo. El ADC del ESP32 no es lineal: se usa analogReadMilliVolts
// (corregido de fábrica) y un promedio. Más agua = MENOS mV en ambos tipos.
// ---------------------------------------------------------------------------

// Toma las muestras (bloque corto: muestras × 0,5 ms) con la sonda ya estable
static MedicionSuelo muestrear(int muestras) {
  MedicionSuelo m;
  if (muestras < 1) muestras = 1;
  uint32_t suma = 0;
  int minimo = INT_MAX, maximo = 0;
  for (int i = 0; i < muestras; i++) {
    int mv = (int)analogReadMilliVolts(PIN_SUELO);
    suma += mv;
    if (mv < minimo) minimo = mv;
    if (mv > maximo) maximo = mv;
    delayMicroseconds(500);
  }
  m.mv = (int)((suma + muestras / 2) / muestras);
  m.mvMin = minimo;
  m.mvMax = maximo;
  m.valida = m.mv >= SUELO_MV_MIN_VALIDO;
  return m;
}

enum class FaseSuelo { REPOSO, ESTABILIZANDO, LISTA };

static FaseSuelo fase = FaseSuelo::REPOSO;
static uint32_t encendidaEn = 0;
static int muestrasPedidas = MUESTRAS_SUELO;
static MedicionSuelo resultado;

bool pedirMedicionSuelo(int muestras) {
  if (fase == FaseSuelo::ESTABILIZANDO) return false;
  muestrasPedidas = muestras;
  encendidaEn = millis();
  fase = FaseSuelo::ESTABILIZANDO;
  encenderSondaSuelo();
  actualizarMedicionSuelo();  // con alimentación fija mide al tiro
  return true;
}

void actualizarMedicionSuelo() {
  if (fase != FaseSuelo::ESTABILIZANDO) return;
  uint32_t encendida = millis() - encendidaEn;
  if (sueloAlimentadaPorGpio() && encendida < (uint32_t)SUELO_T_ESTAB_MS) return;
  if (encendida > SUELO_ENCENDIDA_MAX_MS) {
    // El loop estuvo trancado demasiado: se mide igual, pero se avisa
    Serial.printf("[Suelo] AVISO: sonda encendida %lu ms (más de lo previsto)\n",
                  (unsigned long)encendida);
  }
  resultado = muestrear(muestrasPedidas);
  apagarSondaSuelo();
  fase = FaseSuelo::LISTA;
}

bool midiendoSuelo() { return fase == FaseSuelo::ESTABILIZANDO; }

bool tomarMedicionSuelo(MedicionSuelo &m) {
  if (fase != FaseSuelo::LISTA) return false;
  m = resultado;
  fase = FaseSuelo::REPOSO;
  return true;
}

MedicionSuelo medirSuelo(int muestras) {
  // Si había una medición en curso, se descarta y se parte de nuevo
  fase = FaseSuelo::REPOSO;
  encenderSondaSuelo();
  if (sueloAlimentadaPorGpio()) delay(SUELO_T_ESTAB_MS);
  MedicionSuelo m = muestrear(muestras);
  apagarSondaSuelo();
  return m;
}

bool sueloCalibrado() {
  return SUELO_MV_SECO >= 0 && SUELO_MV_MOJADO >= 0 && SUELO_MV_SECO > SUELO_MV_MOJADO;
}

int sueloPorcentaje(int mv) {
  if (!sueloCalibrado()) return -1;
  // Más agua = menos voltaje: seco -> 0 %, mojado -> 100 %
  long num = (long)(SUELO_MV_SECO - mv) * 100L;
  long den = (long)(SUELO_MV_SECO - SUELO_MV_MOJADO);
  long pct = (num + den / 2) / den;  // redondeo al entero más cercano
  if (num < 0) pct = 0;
  return (int)constrain(pct, 0L, 100L);
}

LecturaSuelo interpretarSuelo(const MedicionSuelo &m) {
  LecturaSuelo r;
  if (!m.valida) return r;
  r.mvValido = true;
  r.mv = m.mv;
  int pct = sueloPorcentaje(m.mv);
  if (pct >= 0) {
    r.pctValido = true;
    r.pct = pct;
  }
  return r;
}
