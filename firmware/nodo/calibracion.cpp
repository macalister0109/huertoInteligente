#include "calibracion.h"

#include "config.h"
#include "pantalla.h"
#include "sensores.h"

static const uint32_t PERIODO_CAL_MS = 1000;
static const int MUESTRAS_CAPTURA = 50;  // más muestras al guardar SECO / MOJADO
static const size_t LARGO_MAX_COMANDO = 32;
// Si seco y mojado quedan más cerca que esto, la calibración no sirve
static const int SEPARACION_MINIMA_MV = 300;

static bool activo = false;
static uint32_t ultimaImpresion = 0;
static int capturaSeco = -1;
static int capturaMojado = -1;
static String bufferEntrada;
// Comando VCC: sonda encendida un rato fijo para medir su voltaje con el multímetro
static const uint32_t VCC_DURACION_MS = 10000;
static uint32_t vccDesde = 0;
static bool vccEncendida = false;

static void apagarVcc(const __FlashStringHelper *motivo) {
  if (!vccEncendida) return;
  vccEncendida = false;
  apagarSondaSuelo();
  Serial.print(F("[VCC] Sonda apagada"));
  Serial.println(motivo);
}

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

static void imprimirAlimentacion() {
  if (sueloAlimentadaPorGpio()) {
    Serial.printf(" Sonda: %s, alimentada por GPIO %d solo al medir (estabiliza %d ms)\n",
                  SUELO_SENSOR, SUELO_ALIM_GPIO, SUELO_T_ESTAB_MS);
  } else {
    Serial.printf(" Sonda: %s, alimentación fija (pin V, 3,3 V)\n", SUELO_SENSOR);
  }
}

void entrarModoCal() {
  activo = true;
  ultimaImpresion = 0;
  Serial.println();
  Serial.println(F("================ MODO CALIBRACIÓN ================"));
  imprimirAlimentacion();
  Serial.println(F(" 1. Deja la sonda AL AIRE, limpia y seca. Espera que el"));
  Serial.println(F("    valor se estabilice y escribe  SECO"));
  Serial.println(F(" 2. Mete la sonda EN UN VASO CON AGUA hasta la línea de los"));
  Serial.println(F("    electrodos (sin mojar la electrónica) y escribe  MOJADO"));
  Serial.println(F(" 3. Copia las líneas #define que aparecen en config.h"));
  Serial.println(F(" DIAG: diagnóstico de la alimentación (al aire y en agua)."));
  Serial.println(F(" VCC: deja la sonda encendida 10 s para medirla con el multímetro."));
  Serial.println(F(" Escribe  FIN  para volver a las lecturas normales."));
  Serial.printf(" Calibración actual: seco=%d mV, mojado=%d mV%s\n",
                SUELO_MV_SECO, SUELO_MV_MOJADO,
                sueloCalibrado() ? "" : " (SIN calibrar: el % va como null)");
  Serial.println(F("=================================================="));
}

void salirModoCal() {
  activo = false;
  apagarVcc(F(" (fin del modo CAL)."));
  // Si quedó una medición a medias, se termina y se descarta (sonda apagada)
  MedicionSuelo descartada;
  while (midiendoSuelo()) actualizarMedicionSuelo();
  tomarMedicionSuelo(descartada);
  apagarSondaSuelo();
  Serial.println(F("[CAL] Fin del modo calibración. Vuelven las lecturas normales."));
}

static void imprimirLineasConfig() {
  int seco = capturaSeco >= 0 ? capturaSeco : SUELO_MV_SECO;
  int mojado = capturaMojado >= 0 ? capturaMojado : SUELO_MV_MOJADO;
  Serial.println(F("[CAL] Copia estas líneas en firmware/nodo/config.h:"));
  Serial.printf("  #define SUELO_MV_SECO %d\n", seco);
  Serial.printf("  #define SUELO_MV_MOJADO %d\n", mojado);
  if (seco >= 0 && mojado >= 0 && seco - mojado < SEPARACION_MINIMA_MV) {
    Serial.printf("[CAL] OJO: seco y mojado están muy cerca (< %d mV).\n", SEPARACION_MINIMA_MV);
    Serial.println(F("      Revisa que la sonda esté bien sumergida, el cable azul firme y"));
    Serial.println(F("      el voltaje del cable rojo (comando DIAG y README, sección 5)."));
  }
}

// Diagnóstico: enciende la sonda una vez y mide a distintos tiempos.
// Si el valor sigue cambiando mucho después de SUELO_T_ESTAB_MS, hay que
// subir ese tiempo; si al aire queda muy por debajo de ~3 000 mV, el GPIO
// puede no estar dando suficiente corriente (medir con multímetro).
static void diagnosticar() {
  static const uint16_t TIEMPOS_MS[] = {10, 50, 100, 200, 500, 1000};
  Serial.println(F("[DIAG] -------- diagnóstico de la sonda de suelo --------"));
  imprimirAlimentacion();
  // La medición asíncrona en curso (si había) se descarta
  MedicionSuelo descartada;
  while (midiendoSuelo()) actualizarMedicionSuelo();
  tomarMedicionSuelo(descartada);

  uint32_t inicio = millis();
  encenderSondaSuelo();
  for (uint16_t t : TIEMPOS_MS) {
    while (millis() - inicio < t) delay(1);
    uint32_t suma = 0;
    for (int i = 0; i < 10; i++) {
      suma += analogReadMilliVolts(PIN_SUELO);
      delayMicroseconds(500);
    }
    Serial.printf("[DIAG]  %4u ms encendida: %4lu mV\n", t, (unsigned long)((suma + 5) / 10));
  }
  apagarSondaSuelo();
  delay(50);
  Serial.printf("[DIAG]  apagada (50 ms después): %4u mV  (debe ser cercano a 0)\n",
                (unsigned)analogReadMilliVolts(PIN_SUELO));
  Serial.println(F("[DIAG] Haz DIAG con la sonda AL AIRE y otra vez EN AGUA, y anota los"));
  Serial.println(F("[DIAG] valores de 200 ms. Compáralos con la alimentación fija (README 5.3)."));
  Serial.println(F("[DIAG] ---------------------------------------------------"));
}

bool atenderComandoCal(const String &comando) {
  if (comando != "VCC" && (comando == "FIN" || comando == "DIAG" || comando == "SECO" ||
                           comando == "MOJADO")) {
    apagarVcc(F(" (otro comando)."));
  }
  if (comando == "FIN") {
    salirModoCal();
    return true;
  }
  if (comando == "VCC") {
    if (!sueloAlimentadaPorGpio()) {
      Serial.println(F("[VCC] La sonda tiene VCC fijo (pin V): ya está encendida siempre."));
      return true;
    }
    MedicionSuelo descartada;
    while (midiendoSuelo()) actualizarMedicionSuelo();
    tomarMedicionSuelo(descartada);
    encenderSondaSuelo();
    vccEncendida = true;
    vccDesde = millis();
    Serial.printf("[VCC] Sonda ENCENDIDA por %lu s. Mide con el multímetro (DC, 20 V) entre el\n",
                  (unsigned long)(VCC_DURACION_MS / 1000));
    Serial.println(F("[VCC] cable ROJO (+) y el NEGRO (-). Debe dar 3,0 V o más (README 5.3)."));
    return true;
  }
  if (comando == "DIAG") {
    diagnosticar();
    ultimaImpresion = millis();
    return true;
  }
  if (comando == "SECO" || comando == "MOJADO") {
    MedicionSuelo m = medirSuelo(MUESTRAS_CAPTURA);
    if (!m.valida) {
      Serial.printf("[CAL] Lectura no válida (%d mV). Revisa el cable azul (señal) y el rojo (VCC).\n",
                    m.mv);
      return true;
    }
    if (comando == "SECO") {
      capturaSeco = m.mv;
      Serial.printf("[CAL] SECO guardado: %d mV (mín %d · máx %d)\n", m.mv, m.mvMin, m.mvMax);
    } else {
      capturaMojado = m.mv;
      Serial.printf("[CAL] MOJADO guardado: %d mV (mín %d · máx %d)\n", m.mv, m.mvMin, m.mvMax);
    }
    imprimirLineasConfig();
    return true;
  }
  return false;
}

void actualizarModoCal() {
  if (!activo) return;

  // Mientras dure el comando VCC no se mide (medir apagaría la sonda)
  if (vccEncendida) {
    uint32_t ahora = millis();
    if (ahora - vccDesde >= VCC_DURACION_MS) {
      apagarVcc(F(" (pasaron los 10 s)."));
      ultimaImpresion = ahora;
    } else if (ahora - ultimaImpresion >= PERIODO_CAL_MS) {
      ultimaImpresion = ahora;
      Serial.printf("[VCC] encendida · señal en GPIO %d: %u mV\n", PIN_SUELO,
                    (unsigned)analogReadMilliVolts(PIN_SUELO));
    }
    return;
  }

  // Resultado de la medición pedida en la vuelta anterior (sin bloquear)
  MedicionSuelo m;
  if (tomarMedicionSuelo(m)) {
    Serial.printf("[CAL] suelo = %4d mV  (mín %4d · máx %4d en %d muestras)",
                  m.mv, m.mvMin, m.mvMax, MUESTRAS_SUELO);
    int pct = m.valida ? sueloPorcentaje(m.mv) : -1;
    mostrarCalibracion(m.mv, pct);
    if (!m.valida) {
      Serial.print(F("  -> FALLA: casi 0 mV, revisa el cable azul y el rojo"));
    } else if (pct >= 0) {
      Serial.printf("  -> %d %%", pct);
    } else {
      Serial.print(F("  -> sin calibrar"));
    }
    Serial.println();
  }

  uint32_t ahora = millis();
  if (ultimaImpresion != 0 && ahora - ultimaImpresion < PERIODO_CAL_MS) return;
  if (midiendoSuelo()) return;
  ultimaImpresion = ahora;
  pedirMedicionSuelo(MUESTRAS_SUELO);
}
