#include "calibracion.h"

#include <Wire.h>

#include "ajustes.h"
#include "pantalla.h"
#include "sensores.h"

static const uint32_t PERIODO_CAL_MS = 1000;
static const int MUESTRAS_CAPTURA = 50;  // más muestras al guardar un punto
static const size_t LARGO_MAX_COMANDO = 32;
// Si los dos puntos quedan más cerca que esto, la calibración no sirve
static const int SEPARACION_SUELO_MV = 300;
static const int SEPARACION_LUZ_MV = 200;
// Lecturas que indican un pin «pegado» (posible daño por el período en 5 V)
// (con 11 dB el ADC no baja de ~142 mV: eso ya es 0 V en la entrada)
static const int MV_CASI_CERO = 200;
static const int MV_CASI_MAXIMO = 3100;

enum class Vista { SUELO, LUZ };

static bool activo = false;
static Vista vista = Vista::SUELO;
static uint32_t ultimaImpresion = 0;
static int capturaSeco = -1;
static int capturaMojado = -1;
static int capturaOscuro = -1;
static int capturaSol = -1;
static String bufferEntrada;

// Comando VCC: sonda encendida un rato fijo para medir su voltaje con el multímetro
static const uint32_t VCC_DURACION_MS = 10000;
static uint32_t vccDesde = 0;
static bool vccEncendida = false;

bool leerComando(String &comando) {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r' || c == '\n') {
      if (bufferEntrada.length() == 0) continue;
      comando = bufferEntrada;
      bufferEntrada = "";
      comando.trim();
      comando.toUpperCase();
      return comando.length() > 0;
    }
    if (bufferEntrada.length() < LARGO_MAX_COMANDO) bufferEntrada += c;
  }
  return false;
}

bool enModoCal() { return activo; }

static void apagarVcc(const __FlashStringHelper *motivo) {
  if (!vccEncendida) return;
  vccEncendida = false;
  apagarSondaSuelo();
  Serial.print(F("[VCC] Sonda apagada"));
  Serial.println(motivo);
}

// Termina (y descarta) una medición de suelo a medias: la sonda queda apagada
static void descartarMedicionSuelo() {
  MedicionSuelo descartada;
  while (midiendoSuelo()) actualizarMedicionSuelo();
  tomarMedicionSuelo(descartada);
}

static void imprimirAlimentacion() {
  if (sueloAlimentadaPorGpio()) {
    Serial.printf(" Sonda de suelo: %s, alimentada por GPIO %d solo al medir (estabiliza %d ms)\n",
                  SUELO_SENSOR_ID, SUELO_ALIM_GPIO, SUELO_T_ESTAB_MS);
  } else {
    Serial.printf(" Sonda de suelo: %s, alimentación fija (pin V, 3,3 V)\n", SUELO_SENSOR_ID);
  }
}

static void imprimirMenu() {
  Serial.println();
  Serial.println(F("================ MODO CALIBRACIÓN ================"));
  imprimirAlimentacion();
  Serial.printf(" Luz: %s en GPIO %d\n", LUZ_SENSOR_ID, PIN_LUZ);
  Serial.println(F(" SUELO  -> ver los mV del suelo. Después:"));
  Serial.println(F("   SECO    sonda AL AIRE, limpia y seca (0 %)"));
  Serial.println(F("   MOJADO  sonda EN UN VASO CON AGUA hasta la línea de los"));
  Serial.println(F("           electrodos, sin mojar la electrónica (100 %)"));
  Serial.println(F("   DIAG    mV a distintos tiempos tras encender la sonda"));
  Serial.println(F("   VCC     sonda encendida 10 s para medirla con el multímetro"));
  Serial.println(F(" LUZ    -> ver los mV de la luz. Después:"));
  Serial.println(F("   OSCURO  sensor TAPADO con la mano o un vaso opaco (0 %)"));
  Serial.println(F("   SOL     sensor a PLENO SOL en el huerto, o lo más cercano (100 %)"));
  Serial.println(F(" PINES  -> diagnóstico de GPIO 34, 35, DHT11, I2C y GPIO 25"));
  Serial.println(F(" MENU   -> esta ayuda      FIN -> volver a las lecturas normales"));
  Serial.printf(" Calibración actual: suelo seco=%d mojado=%d mV%s · luz oscuro=%d sol=%d mV%s\n",
                SUELO_MV_SECO, SUELO_MV_MOJADO, sueloCalibrado() ? "" : " (SIN calibrar)",
                LUZ_MV_OSCURO, LUZ_MV_SOL, luzCalibrada() ? "" : " (SIN calibrar)");
  Serial.println(F("=================================================="));
}

void entrarModoCal() {
  activo = true;
  vista = Vista::SUELO;
  ultimaImpresion = 0;
  imprimirMenu();
}

void salirModoCal() {
  activo = false;
  apagarVcc(F(" (fin del modo CAL)."));
  descartarMedicionSuelo();
  apagarSondaSuelo();
  Serial.println(F("[CAL] Fin del modo calibración. Vuelven las lecturas normales."));
}

// ---------------------------------------------------------------------------
// Capturas y líneas para config.h
// ---------------------------------------------------------------------------

static void imprimirSueloConfig() {
  int seco = capturaSeco >= 0 ? capturaSeco : SUELO_MV_SECO;
  int mojado = capturaMojado >= 0 ? capturaMojado : SUELO_MV_MOJADO;
  Serial.println(F("[CAL] Copia estas líneas en firmware/nodo/config.h:"));
  Serial.printf("  #define SUELO_MV_SECO %d\n", seco);
  Serial.printf("  #define SUELO_MV_MOJADO %d\n", mojado);
  if (seco < 0 || mojado < 0) {
    Serial.println(F("[CAL] Falta el otro punto (SECO o MOJADO)."));
    return;
  }
  Serial.printf("[CAL] Sentido detectado: más agua = %s mV\n", mojado > seco ? "MÁS" : "MENOS");
  if (abs(seco - mojado) < SEPARACION_SUELO_MV) {
    Serial.printf("[CAL] OJO: seco y mojado están muy cerca (< %d mV).\n", SEPARACION_SUELO_MV);
    Serial.println(F("      Revisa que la sonda esté bien sumergida, el cable azul firme y"));
    Serial.println(F("      el voltaje del cable rojo (DIAG, VCC y README sección 5)."));
  }
}

static void imprimirLuzConfig() {
  int oscuro = capturaOscuro >= 0 ? capturaOscuro : LUZ_MV_OSCURO;
  int sol = capturaSol >= 0 ? capturaSol : LUZ_MV_SOL;
  Serial.println(F("[CAL] Copia estas líneas en firmware/nodo/config.h:"));
  Serial.printf("  #define LUZ_MV_OSCURO %d\n", oscuro);
  Serial.printf("  #define LUZ_MV_SOL %d\n", sol);
  if (oscuro < 0 || sol < 0) {
    Serial.println(F("[CAL] Falta el otro punto (OSCURO o SOL)."));
    return;
  }
  Serial.printf("[CAL] Sentido detectado: más luz = %s mV\n", sol > oscuro ? "MÁS" : "MENOS");
  if (abs(sol - oscuro) < SEPARACION_LUZ_MV) {
    Serial.printf("[CAL] OJO: oscuro y sol están muy cerca (< %d mV). Tapa bien el sensor\n",
                  SEPARACION_LUZ_MV);
    Serial.println(F("      para OSCURO y repite SOL con más luz. Si no cambia, revisa PINES."));
  }
}

static bool capturarSuelo(int &destino, const char *nombre) {
  apagarVcc(F(" (otro comando)."));
  MedicionSuelo m = medirSuelo(MUESTRAS_CAPTURA);
  if (!m.valida) {
    Serial.printf("[CAL] Lectura de suelo no válida (%d mV). Revisa el cable azul y el rojo.\n", m.mv);
    return false;
  }
  destino = m.mv;
  Serial.printf("[CAL] %s guardado: %d mV (mín %d · máx %d)\n", nombre, m.mv, m.mvMin, m.mvMax);
  return true;
}

static void capturarLuz(int &destino, const char *nombre) {
  MedicionAnalogica m = medirLuz(MUESTRAS_CAPTURA);
  destino = m.mv;
  Serial.printf("[CAL] %s guardado: %d mV (mín %d · máx %d)\n", nombre, m.mv, m.mvMin, m.mvMax);
}

// ---------------------------------------------------------------------------
// DIAG: mV a distintos tiempos tras encender la sonda de suelo
// ---------------------------------------------------------------------------
static void diagnosticarSuelo() {
  // Hasta 10 s: algunas sondas (la DFRobot V2) tardan segundos en estabilizarse
  static const uint16_t TIEMPOS_MS[] = {50, 200, 500, 1000, 1500, 2000, 3000, 4000,
                                        5000, 6000, 8000, 10000};
  static const size_t N = sizeof(TIEMPOS_MS) / sizeof(TIEMPOS_MS[0]);
  int valores[N];
  Serial.println(F("[DIAG] -------- diagnóstico de la sonda de suelo (10 s) --------"));
  Serial.println(F("[DIAG] No toques la sonda ni los cables mientras mide."));
  imprimirAlimentacion();
  apagarVcc(F(" (otro comando)."));
  descartarMedicionSuelo();

  uint32_t inicio = millis();
  encenderSondaSuelo();
  for (size_t i = 0; i < N; i++) {
    while (millis() - inicio < TIEMPOS_MS[i]) delay(1);
    valores[i] = muestrearPin(PIN_SUELO, 10).mv;
    Serial.printf("[DIAG]  %5u ms encendida: %4d mV\n", TIEMPOS_MS[i], valores[i]);
  }
  apagarSondaSuelo();
  delay(50);
  Serial.printf("[DIAG]  apagada (50 ms después): %4d mV\n", muestrearPin(PIN_SUELO, 10).mv);

  // Primer tiempo desde el que la señal queda a menos de 50 mV (o 5 %) del valor final
  int final = valores[N - 1];
  int margen = max(50, abs(final) / 20);
  size_t estable = N - 1;
  for (size_t i = N; i-- > 0;) {
    if (abs(valores[i] - final) > margen) break;
    estable = i;
  }
  if (final <= MV_CASI_CERO) {
    Serial.println(F("[DIAG] La señal casi no sube: si la sonda está EN AGUA, revisa cables y"));
    Serial.println(F("[DIAG] el voltaje con VCC. Al aire, la DFRobot puede dar ~0 mV (es normal)."));
  } else if (TIEMPOS_MS[estable] > SUELO_T_ESTAB_MS) {
    Serial.printf("[DIAG] La señal se estabiliza recién a los %u ms y config.h espera %d ms.\n",
                  TIEMPOS_MS[estable], SUELO_T_ESTAB_MS);
    Serial.printf("[DIAG] Sugerencia: #define SUELO_T_ESTAB_MS %u\n",
                  (unsigned)(TIEMPOS_MS[estable] + TIEMPOS_MS[estable] / 2));
  } else {
    Serial.printf("[DIAG] OK: estable a los %u ms (config.h espera %d ms).\n",
                  TIEMPOS_MS[estable], SUELO_T_ESTAB_MS);
  }
  Serial.println(F("[DIAG] Haz DIAG con la sonda EN AGUA y otra vez AL AIRE."));
  Serial.println(F("[DIAG] ---------------------------------------------------"));
}

// ---------------------------------------------------------------------------
// PINES: ¿algún pin quedó dañado por el período con el puente en 5 V?
// ---------------------------------------------------------------------------
static int avisosPines = 0;

static void avisoPin(const char *texto) {
  avisosPines++;
  Serial.printf("[PINES]    ⚠ %s\n", texto);
}

static void diagnosticarPines() {
  avisosPines = 0;
  apagarVcc(F(" (otro comando)."));
  descartarMedicionSuelo();
  Serial.println(F("[PINES] -------- diagnóstico de pines --------"));
  Serial.println(F("[PINES] El puente estuvo en 5 V hasta el 30-11-2026. Un pin que da siempre 0"));
  Serial.println(F("[PINES] o siempre el máximo puede estar dañado. Hazlo con la sonda de suelo"));
  Serial.println(F("[PINES] EN AGUA (al aire, algunas sondas dan ~0 mV aunque estén bien)."));

  // 1 y 5. Suelo (GPIO 34) con la sonda apagada y encendida por el GPIO 25
  apagarSondaSuelo();
  delay(50);
  int apagada = muestrearPin(PIN_SUELO, 10).mv;
  encenderSondaSuelo();
  delay(SUELO_T_ESTAB_MS);
  int encendida = muestrearPin(PIN_SUELO, 10).mv;
  apagarSondaSuelo();
  Serial.printf("[PINES] 1. GPIO %d (suelo): sonda apagada %d mV · encendida %d mV\n", PIN_SUELO,
                apagada, encendida);
  if (apagada >= MV_CASI_MAXIMO && encendida >= MV_CASI_MAXIMO) {
    avisoPin("GPIO 34 siempre al máximo: revisa el cable azul. Posible daño del GPIO 34.");
  } else if (encendida < MV_CASI_CERO) {
    avisoPin("GPIO 34 en ~0 mV con la sonda encendida: revisa el cable azul y el rojo (S de "
             "P25). Si la sonda está en agua, posible daño del GPIO 34 o del 25.");
  } else {
    Serial.println(F("[PINES]    OK: el GPIO 34 lee valores intermedios."));
  }
  Serial.printf("[PINES] 2. GPIO %d (encendido de la sonda): ", SUELO_ALIM_GPIO);
  if (!sueloAlimentadaPorGpio()) {
    Serial.println(F("no se usa (alimentación fija)."));
  } else if (abs(encendida - apagada) < 30) {
    Serial.println();
    avisoPin("La señal no cambia al encender la sonda: revisa el cable rojo en S de P25. "
             "Posible daño del GPIO 25.");
  } else {
    Serial.printf("OK: la señal cambia %d mV al encender y apagar.\n", encendida - apagada);
  }

  // 3. Luz (GPIO 35)
  MedicionAnalogica luz = medirLuz(20);
  Serial.printf("[PINES] 3. GPIO %d (luz): %d mV (mín %d · máx %d)\n", PIN_LUZ, luz.mv, luz.mvMin,
                luz.mvMax);
  if (luz.mv < MV_CASI_CERO || luz.mv >= MV_CASI_MAXIMO) {
    avisoPin("Luz en un extremo. Tapa el sensor (o ilumínalo) y repite PINES: si NO cambia, "
             "revisa el cable S en P35. Posible daño del GPIO 35.");
  } else {
    Serial.println(F("[PINES]    OK. Para confirmar, en LUZ tapa el sensor y mira que cambie."));
  }

  // 4. DHT11 (GPIO 4)
  LecturaAire aire = leerAire();
  if (aire.tempValida && aire.humValida) {
    Serial.printf("[PINES] 4. DHT11 (GPIO %d): %.0f °C, %.0f %% -> OK\n", PIN_DHT, aire.temp, aire.hum);
  } else {
    Serial.printf("[PINES] 4. DHT11 (GPIO %d): sin respuesta\n", PIN_DHT);
    avisoPin("Revisa S en P4 y que + y - no estén invertidos. Si sigue sin responder, "
             "posible daño del GPIO 4 o del DHT11.");
  }

  // 5. Escaneo I2C (GPIO 21 y 22)
  Serial.print(F("[PINES] 5. I2C (SDA 21, SCL 22):"));
  int encontrados = 0;
  bool hayOled = false;
  for (uint8_t dir = 1; dir < 127; dir++) {
    Wire.beginTransmission(dir);
    if (Wire.endTransmission() == 0) {
      Serial.printf(" 0x%02X", dir);
      encontrados++;
      if (dir == DIRECCION_OLED) hayOled = true;
    }
  }
  Serial.println(encontrados ? "" : " ningún dispositivo");
  if (!hayOled) {
    char texto[120];
    snprintf(texto, sizeof(texto), "No aparece la OLED en 0x%02X: revisa SDA, SCL, VCC y GND. "
             "Posible daño del GPIO 21 o 22.", DIRECCION_OLED);
    avisoPin(texto);
  } else {
    Serial.printf("[PINES]    OK: OLED en 0x%02X.\n", DIRECCION_OLED);
  }

  Serial.printf("[PINES] Resultado: %d aviso(s). ---------------------------\n", avisosPines);
  char linea1[24], linea2[24], linea3[24];
  snprintf(linea1, sizeof(linea1), "Suelo %d/%d mV", apagada, encendida);
  snprintf(linea2, sizeof(linea2), "Luz %d mV DHT %s", luz.mv, aire.tempValida ? "OK" : "NO");
  snprintf(linea3, sizeof(linea3), "I2C %s  Avisos: %d", hayOled ? "OK" : "NO", avisosPines);
  mostrarTexto("DIAGNOSTICO PINES", linea1, linea2, linea3);
  ultimaImpresion = millis() + 4000;  // deja el resumen en la OLED unos segundos
}

// ---------------------------------------------------------------------------
// Comandos
// ---------------------------------------------------------------------------

static void encenderVcc() {
  if (!sueloAlimentadaPorGpio()) {
    Serial.println(F("[VCC] La sonda tiene VCC fijo (pin V): ya está encendida siempre."));
    return;
  }
  descartarMedicionSuelo();
  encenderSondaSuelo();
  vccEncendida = true;
  vccDesde = millis();
  Serial.printf("[VCC] Sonda ENCENDIDA por %lu s. Mide con el multímetro (DC, 20 V) entre el\n",
                (unsigned long)(VCC_DURACION_MS / 1000));
  Serial.println(F("[VCC] cable ROJO (+) y el NEGRO (-). Debe dar 3,0 V o más (README 5)."));
}

bool atenderComandoCal(const String &comando) {
  if (comando == "FIN") {
    salirModoCal();
  } else if (comando == "MENU") {
    imprimirMenu();
  } else if (comando == "SUELO") {
    vista = Vista::SUELO;
    Serial.println(F("[CAL] Vista SUELO: SECO, MOJADO, DIAG o VCC."));
  } else if (comando == "LUZ") {
    apagarVcc(F(" (otro comando)."));
    descartarMedicionSuelo();
    vista = Vista::LUZ;
    Serial.println(F("[CAL] Vista LUZ: OSCURO (tapado) o SOL (a pleno sol)."));
  } else if (comando == "SECO") {
    if (capturarSuelo(capturaSeco, "SECO")) imprimirSueloConfig();
  } else if (comando == "MOJADO") {
    if (capturarSuelo(capturaMojado, "MOJADO")) imprimirSueloConfig();
  } else if (comando == "OSCURO") {
    capturarLuz(capturaOscuro, "OSCURO");
    imprimirLuzConfig();
  } else if (comando == "SOL") {
    capturarLuz(capturaSol, "SOL");
    imprimirLuzConfig();
  } else if (comando == "DIAG") {
    diagnosticarSuelo();
    ultimaImpresion = millis();
  } else if (comando == "VCC") {
    encenderVcc();
  } else if (comando == "PINES") {
    diagnosticarPines();
  } else {
    return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Vista periódica (cada segundo)
// ---------------------------------------------------------------------------

static void mostrarSuelo(const MedicionSuelo &m) {
  Serial.printf("[CAL] suelo = %4d mV  (mín %4d · máx %4d en %d muestras)", m.mv, m.mvMin,
                m.mvMax, MUESTRAS_SUELO);
  int pct = m.valida ? sueloPorcentaje(m.mv) : -1;
  mostrarCalibracion("CAL SUELO", m.mv, pct, "SECO/MOJADO/DIAG/VCC");
  if (!m.valida) Serial.print(F("  -> FALLA: casi 0 mV, revisa el cable azul y el rojo"));
  else if (pct >= 0) Serial.printf("  -> %d %%", pct);
  else Serial.print(F("  -> sin calibrar"));
  Serial.println();
}

static void mostrarLuz() {
  MedicionAnalogica m = medirLuz(MUESTRAS_LUZ);
  int pct = luzPorcentaje(m.mv);
  Serial.printf("[CAL] luz = %4d mV  (mín %4d · máx %4d)", m.mv, m.mvMin, m.mvMax);
  if (pct >= 0) Serial.printf("  -> %d %%", pct);
  else Serial.print(F("  -> sin calibrar"));
  Serial.println();
  mostrarCalibracion("CAL LUZ", m.mv, pct, "OSCURO / SOL");
}

void actualizarModoCal() {
  if (!activo) return;
  uint32_t ahora = millis();

  // Mientras dure el comando VCC no se mide (medir apagaría la sonda)
  if (vccEncendida) {
    if (ahora - vccDesde >= VCC_DURACION_MS) {
      apagarVcc(F(" (pasaron los 10 s)."));
      ultimaImpresion = ahora;
    } else if (ahora - ultimaImpresion >= PERIODO_CAL_MS) {
      ultimaImpresion = ahora;
      Serial.printf("[VCC] encendida · señal en GPIO %d: %d mV\n", PIN_SUELO,
                    muestrearPin(PIN_SUELO, 10).mv);
    }
    return;
  }

  // Suelo: el resultado de la medición pedida antes (sin bloquear)
  MedicionSuelo m;
  if (tomarMedicionSuelo(m) && vista == Vista::SUELO) mostrarSuelo(m);

  if (ultimaImpresion != 0 && (int32_t)(ahora - ultimaImpresion) < (int32_t)PERIODO_CAL_MS) return;
  if (midiendoSuelo()) return;
  ultimaImpresion = ahora;
  if (vista == Vista::SUELO) pedirMedicionSuelo(MUESTRAS_SUELO);
  else mostrarLuz();
}
