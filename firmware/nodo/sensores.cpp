#include "sensores.h"

#include <DHT.h>
#include <Wire.h>
#include <driver/gpio.h>
#if LUZ_SENSOR == LUZ_BH1750
#include <BH1750.h>
#endif

#include "ajustes.h"

static DHT dht(PIN_DHT, DHT11);
static uint32_t sensoresIniciadosEn = 0;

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

static void iniciarLuz();

// Requiere el bus I2C ya iniciado (iniciarPantalla hace Wire.begin(21, 22))
void iniciarSensores() {
  apagarSondaSuelo();
  dht.begin();

  // Suelo (y luz KY-018): atenuación de 11 dB para medir hasta ~3,1 V
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_SUELO, ADC_11db);
#if LUZ_SENSOR == LUZ_KY018
  analogSetPinAttenuation(PIN_LUZ, ADC_11db);
#endif
  sensoresIniciadosEn = millis();
  iniciarLuz();
}

bool sueloArrancando() {
#if SUELO_TIPO == CAPACITIVO
  return millis() - sensoresIniciadosEn < (uint32_t)SUELO_T_ARRANQUE_MS;
#else
  return false;
#endif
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
// Muestreo analógico. El ADC del ESP32 no es lineal: se usa
// analogReadMilliVolts (corregido de fábrica) y un promedio.
// ---------------------------------------------------------------------------

// Bloque corto y acotado: muestras × 0,5 ms (10 muestras = 5 ms)
MedicionAnalogica muestrearPin(uint8_t pin, int muestras) {
  MedicionAnalogica m;
  if (muestras < 1) muestras = 1;
  uint32_t suma = 0;
  int minimo = INT_MAX, maximo = 0;
  for (int i = 0; i < muestras; i++) {
    int mv = (int)analogReadMilliVolts(pin);
    suma += mv;
    if (mv < minimo) minimo = mv;
    if (mv > maximo) maximo = mv;
    delayMicroseconds(500);
  }
  m.mv = (int)((suma + muestras / 2) / muestras);
  m.mvMin = minimo;
  m.mvMax = maximo;
  return m;
}

// % lineal entre dos puntos calibrados (cero = 0 %, cien = 100 %), acotado a
// 0–100. Sirve en los dos sentidos (más agua o más luz = más o menos mV):
// el sentido lo dan los propios puntos, no se supone.
static int porcentajeDosPuntos(int mv, int cero, int cien) {
  float pct = (float)(mv - cero) * 100.0f / (float)(cien - cero);
  long redondeado = lroundf(pct);
  return (int)constrain(redondeado, 0L, 100L);
}

static bool puntosValidos(int a, int b) {
  return a >= 0 && b >= 0 && abs(a - b) >= CALIBRACION_DIFERENCIA_MIN_MV;
}

// ---------------------------------------------------------------------------
// Suelo
// ---------------------------------------------------------------------------

static MedicionSuelo muestrear(int muestras) {
  // Capacitiva recién encendida: se espera a que su salida se asiente (1–2 s)
  while (sueloArrancando()) delay(10);
  MedicionSuelo m = muestrearPin(PIN_SUELO, muestras);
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

bool sueloCalibrado() { return puntosValidos(SUELO_MV_SECO, SUELO_MV_MOJADO); }

bool sueloMasAguaMasMv() { return SUELO_MV_MOJADO > SUELO_MV_SECO; }

int sueloPorcentaje(int mv) {
  if (!sueloCalibrado()) return -1;
  return porcentajeDosPuntos(mv, SUELO_MV_SECO, SUELO_MV_MOJADO);  // seco 0 %, mojado 100 %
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

// ---------------------------------------------------------------------------
// I2C: la OLED (0x3C) y el BH1750 (0x23) comparten SDA 21 / SCL 22
// ---------------------------------------------------------------------------

int escanearI2C(uint8_t *direcciones, int max) {
  int n = 0;
  for (uint8_t dir = 1; dir < 127; dir++) {
    Wire.beginTransmission(dir);
    if (Wire.endTransmission() == 0) {
      if (n < max) direcciones[n] = dir;
      n++;
    }
  }
  return n;
}

static const char *nombreI2C(uint8_t dir) {
  if (dir == DIRECCION_OLED) return "OLED";
#if LUZ_SENSOR == LUZ_BH1750
  if (dir == BH1750_DIRECCION) return "BH1750";
#endif
  return "?";
}

void imprimirEscaneoI2C(const char *prefijo) {
  uint8_t dirs[16];
  int n = escanearI2C(dirs, 16);
  Serial.printf("%s I2C (SDA %d, SCL %d):", prefijo, PIN_SDA, PIN_SCL);
  if (n == 0) Serial.print(F(" ningún dispositivo"));
  for (int i = 0; i < n && i < 16; i++) Serial.printf(" 0x%02X (%s)", dirs[i], nombreI2C(dirs[i]));
  Serial.println();
}

// ---------------------------------------------------------------------------
// Luz
// ---------------------------------------------------------------------------

const char *nombreSensorLuz() {
#if LUZ_SENSOR == LUZ_BH1750
  return "BH1750 (lux)";
#elif LUZ_SENSOR == LUZ_KY018
  return "KY-018 (luz relativa)";
#else
  return "sin sensor";
#endif
}

#if LUZ_SENSOR == LUZ_BH1750
// BH1750 en modo continuo de alta resolución (1 lx por cuenta con MTreg 69).
// Con MTreg 31 cada cuenta vale 69/31/1,2 ≈ 1,85 lx y el tope (65535 cuentas)
// sube a ~121 557 lux: el sol directo (hasta ~110 000 lux) no lo satura.
static BH1750 bh1750(BH1750_DIRECCION);
static bool bhListo = false;
static uint32_t bhUltimoIntento = 0;
static const uint32_t BH_REINTENTO_MS = 30000;
static const float LUX_TOPE = 65535.0f / 1.2f * 69.0f / (float)BH1750_MTREG;

static bool iniciarBh1750() {
  bhUltimoIntento = millis();
  bhListo = bh1750.begin(BH1750::CONTINUOUS_HIGH_RES_MODE, BH1750_DIRECCION, &Wire) &&
            bh1750.setMTreg(BH1750_MTREG);
  return bhListo;
}

static void iniciarLuz() {
  if (iniciarBh1750()) {
    Serial.printf("[Luz] BH1750 en 0x%02X · MTreg %d (tope ~%.0f lux) · factor ventana %.2f\n",
                  BH1750_DIRECCION, BH1750_MTREG, LUX_TOPE, (float)LUZ_FACTOR_VENTANA);
  } else {
    Serial.printf("[Luz] AVISO: el BH1750 no responde en 0x%02X: lux = null. Revisa SDA, SCL, "
                  "VCC y GND (se reintenta cada 30 s)\n", BH1750_DIRECCION);
  }
}

bool luzBh1750Lista() { return bhListo; }

bool leerLuxCrudo(float &lux) {
  if (!bhListo) {
    if (millis() - bhUltimoIntento < BH_REINTENTO_MS) return false;
    if (!iniciarBh1750()) return false;
    Serial.println(F("[Luz] BH1750 de vuelta"));
    return false;  // la primera medición tras configurarlo tarda ~55 ms
  }
  float valor = bh1750.readLightLevel();
  if (valor < 0) {
    bhListo = false;
    Serial.println(F("[Luz] AVISO: el BH1750 dejó de responder: lux = null (se reintenta)"));
    return false;
  }
  lux = valor;
  return true;
}

LecturaLuz leerLuz() {
  LecturaLuz r;
  float crudo;
  if (!leerLuxCrudo(crudo)) return r;
  r.luxValido = true;
  r.saturado = crudo >= LUX_TOPE * 0.999f;
  r.lux = crudo * (float)LUZ_FACTOR_VENTANA;
  return r;
}
#else
static void iniciarLuz() {}
bool luzBh1750Lista() { return false; }
bool leerLuxCrudo(float &) { return false; }
#endif

// ---------------------------------------------------------------------------
// Luz: fotorresistencia KY-018 (LDR) en GPIO 35. Mide luz RELATIVA, no lux.
// Siempre alimentada (no tiene electrodos en la tierra: no se corroe).
// ---------------------------------------------------------------------------

bool luzCalibrada() { return puntosValidos(LUZ_MV_OSCURO, LUZ_MV_SOL); }

bool luzMasLuzMasMv() { return LUZ_MV_SOL > LUZ_MV_OSCURO; }

int luzPorcentaje(int mv) {
  if (!luzCalibrada()) return -1;
  return porcentajeDosPuntos(mv, LUZ_MV_OSCURO, LUZ_MV_SOL);       // oscuro 0 %, sol 100 %
}

MedicionAnalogica medirLuz(int muestras) { return muestrearPin(PIN_LUZ, muestras); }

LecturaLuz interpretarLuz(const MedicionAnalogica &m) {
  LecturaLuz r;
  r.mvValido = true;          // 0 mV puede ser oscuridad total: no se descarta
  r.mv = m.mv;
  int pct = luzPorcentaje(m.mv);
  if (pct >= 0) {
    r.pctValido = true;
    r.pct = pct;
  }
  return r;
}

#if LUZ_SENSOR == LUZ_KY018
LecturaLuz leerLuz() { return interpretarLuz(medirLuz(MUESTRAS_LUZ)); }
#elif LUZ_SENSOR == LUZ_NINGUNO
LecturaLuz leerLuz() { return LecturaLuz(); }
#endif
