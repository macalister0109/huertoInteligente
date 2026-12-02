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
// Puntos opcionales en la tierra de la cama (para la calibración del servidor)
static int capturaTierraSeca = -1;
static int capturaTierraRegada = -1;
// BH1750: lux sin la tapa y con la tapa (factor de la ventana)
static float capturaSinTapa = -1;
static float capturaConTapa = -1;
static String bufferEntrada;

// Capacitiva: si la salida no se mueve, el oscilador (NE555) no partió a 3,3 V.
// Se vigila en la vista SUELO: 10 s seguidos con menos de esto de variación.
static const int SUELO_FIJO_MV = 10;
static const int SUELO_FIJO_SEGUNDOS = 10;
static int vistaMin = INT_MAX, vistaMax = -1, vistaSegundos = 0;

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
  Serial.printf(" Luz: %s (%s)\n", LUZ_SENSOR_ID, nombreSensorLuz());
  Serial.println(F(" SUELO  -> ver los mV del suelo. Después:"));
  Serial.println(F("   SECO    sonda AL AIRE, limpia y seca (0 %)"));
  Serial.println(F("   MOJADO  sonda EN UN VASO CON AGUA hasta la línea de los"));
  Serial.println(F("           electrodos, sin mojar la electrónica (100 %)"));
  Serial.println(F("   TIERRA_SECA / TIERRA_REGADA  (opcional) sonda en la tierra"));
  Serial.println(F("           de la cama antes y después de regar"));
  Serial.println(F("   DIAG    mV a distintos tiempos tras encender la sonda"));
  if (sueloAlimentadaPorGpio()) {
    Serial.println(F("   VCC     sonda encendida 10 s para medirla con el multímetro"));
  }
#if LUZ_SENSOR == LUZ_BH1750
  Serial.println(F(" LUZ    -> ver los lux en vivo. Para el factor de la ventana:"));
  Serial.println(F("   SIN_TAPA  BH1750 a la luz SIN el acrílico encima"));
  Serial.println(F("   CON_TAPA  el mismo lugar y luz, CON el acrílico encima"));
#elif LUZ_SENSOR == LUZ_KY018
  Serial.println(F(" LUZ    -> ver los mV de la luz. Después:"));
  Serial.println(F("   OSCURO  sensor TAPADO con la mano o un vaso opaco (0 %)"));
  Serial.println(F("   SOL     sensor a PLENO SOL en el huerto, o lo más cercano (100 %)"));
#endif
  Serial.println(F(" PINES  -> diagnóstico de suelo, luz, DHT11 y escaneo I2C"));
  Serial.println(F(" MENU   -> esta ayuda      FIN -> volver a las lecturas normales"));
  Serial.printf(" Calibración actual: suelo seco=%d mojado=%d mV%s\n", SUELO_MV_SECO,
                SUELO_MV_MOJADO, sueloCalibrado() ? "" : " (SIN calibrar)");
#if LUZ_SENSOR == LUZ_BH1750
  Serial.printf(" Luz: BH1750 0x%02X %s · MTreg %d · factor ventana %.2f\n", BH1750_DIRECCION,
                luzBh1750Lista() ? "OK" : "SIN RESPUESTA", BH1750_MTREG,
                (float)LUZ_FACTOR_VENTANA);
#elif LUZ_SENSOR == LUZ_KY018
  Serial.printf(" Luz: oscuro=%d sol=%d mV%s\n", LUZ_MV_OSCURO, LUZ_MV_SOL,
                luzCalibrada() ? "" : " (SIN calibrar)");
#endif
  Serial.println(F("=================================================="));
}

static void reiniciarVigilanciaFija() {
  vistaMin = INT_MAX;
  vistaMax = -1;
  vistaSegundos = 0;
}

void entrarModoCal() {
  activo = true;
  vista = Vista::SUELO;
  ultimaImpresion = 0;
  reiniciarVigilanciaFija();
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

// Diagnóstico NE555: algunas capacitivas v1.2 traen un NE555 que no oscila
// bien a 3,3 V (el TLC555 sí). Sin oscilación, la salida no cambia con el agua.
static void avisarCapacitivaSinRespuesta(const char *motivo) {
  Serial.println(F("[CAL] ************************************************"));
  Serial.println(F("[CAL] * Sensor capacitivo sin respuesta a 3.3 V      *"));
  Serial.println(F("[CAL] ************************************************"));
  Serial.printf("[CAL] Motivo: %s.\n", motivo);
  Serial.println(F("[CAL] 1. Revisa el cable amarillo (S de P34), el rojo (V) y el negro (G)."));
  Serial.println(F("[CAL] 2. Mira el chip de la placa: «NE555» suele fallar a 3,3 V, «TLC555» no."));
  Serial.println(F("[CAL] 3. Alternativa: alimentarlo a 5 V SOLO si antes mides con el"));
  Serial.println(F("[CAL]    multímetro que AOUT nunca pasa de 3,0 V al aire (README, 5)."));
  mostrarTexto("SUELO CAPACITIVO", "Sin respuesta", "a 3.3 V", "Ver Serial/README");
  ultimaImpresion = millis() + 4000;  // deja el aviso en la OLED unos segundos
}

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
#if SUELO_TIPO == CAPACITIVO
  if (mojado > seco) {
    Serial.println(F("[CAL] OJO: en una capacitiva lo normal es MENOS mV con agua. ¿Se"));
    Serial.println(F("      invirtieron SECO y MOJADO? Repite los dos puntos."));
  }
#endif
  if (abs(seco - mojado) < SEPARACION_SUELO_MV) {
#if SUELO_TIPO == CAPACITIVO
    avisarCapacitivaSinRespuesta("seco y mojado a menos de 300 mV");
#else
    Serial.printf("[CAL] OJO: seco y mojado están muy cerca (< %d mV).\n", SEPARACION_SUELO_MV);
    Serial.println(F("      Revisa que la sonda esté bien sumergida, el cable azul firme y"));
    Serial.println(F("      el voltaje del cable rojo (DIAG, VCC y README sección 5)."));
#endif
  }
}

// Puntos en la tierra de la cama: no van a config.h (los extremos siguen
// siendo aire y agua); sirven para ver en qué % queda la tierra real y para
// la calibración en el servidor (/configuracion).
static void imprimirTierra() {
  int seco = capturaSeco >= 0 ? capturaSeco : SUELO_MV_SECO;
  int mojado = capturaMojado >= 0 ? capturaMojado : SUELO_MV_MOJADO;
  bool hayEscala = seco >= 0 && mojado >= 0 && abs(seco - mojado) >= CALIBRACION_DIFERENCIA_MIN_MV;
  const int puntos[] = {capturaTierraSeca, capturaTierraRegada};
  const char *nombres[] = {"TIERRA_SECA", "TIERRA_REGADA"};
  for (int i = 0; i < 2; i++) {
    if (puntos[i] < 0) continue;
    Serial.printf("[CAL] %s = %d mV", nombres[i], puntos[i]);
    if (hayEscala) {
      float pct = (float)(puntos[i] - seco) * 100.0f / (float)(mojado - seco);
      Serial.printf(" -> %.0f %% en la escala aire (%d) / agua (%d)", pct, seco, mojado);
    }
    Serial.println();
  }
  if (capturaTierraSeca >= 0 && capturaTierraRegada >= 0) {
    Serial.printf("[CAL] La tierra va de %d a %d mV (%d mV de diferencia). Anótalo en\n",
                  capturaTierraSeca, capturaTierraRegada, abs(capturaTierraSeca - capturaTierraRegada));
    Serial.println(F("      /configuracion si quieres que el servidor use la escala de la tierra."));
  }
}

#if LUZ_SENSOR == LUZ_KY018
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
#endif

static bool capturarSuelo(int &destino, const char *nombre) {
  apagarVcc(F(" (otro comando)."));
  MedicionSuelo m = medirSuelo(MUESTRAS_CAPTURA);
  if (!m.valida) {
    Serial.printf("[CAL] Lectura de suelo no válida (%d mV). Revisa el cable azul y el rojo.\n", m.mv);
    return false;
  }
  destino = m.mv;
  Serial.printf("[CAL] %s guardado: %d mV (mín %d · máx %d)\n", nombre, m.mv, m.mvMin, m.mvMax);
#if SUELO_TIPO == CAPACITIVO
  // Una capacitiva sana nunca da el tope del ADC: la salida quedó pegada a VCC
  if (m.mv >= MV_CASI_MAXIMO) avisarCapacitivaSinRespuesta("la salida está en el tope del ADC");
#endif
  return true;
}

#if LUZ_SENSOR == LUZ_BH1750
// Factor de la ventana = lux sin el acrílico / lux con el acrílico, medidos
// en el mismo lugar y con la misma luz (uno justo después del otro)
static void capturarLux(float &destino, const char *nombre) {
  float lux;
  if (!leerLuxCrudo(lux)) {
    Serial.println(F("[CAL] El BH1750 no responde: revisa PINES (escaneo I2C)."));
    return;
  }
  destino = lux;
  Serial.printf("[CAL] %s guardado: %.1f lux (sin factor)\n", nombre, lux);
  if (capturaSinTapa < 0 || capturaConTapa < 0) {
    Serial.println(F("[CAL] Falta el otro punto (SIN_TAPA o CON_TAPA)."));
    return;
  }
  if (capturaConTapa < 50 || capturaSinTapa < 50) {
    Serial.printf("[CAL] Guardados: SIN_TAPA %.1f lux · CON_TAPA %.1f lux. Uno de los dos tiene\n",
                  capturaSinTapa, capturaConTapa);
    Serial.println(F("      menos de 50 lux: repite SIN_TAPA y CON_TAPA seguidos, con más luz"));
    Serial.println(F("      (ideal, al sol) y sin tapar el sensor con la mano."));
    return;
  }
  float factor = capturaSinTapa / capturaConTapa;
  Serial.printf("[CAL] El acrílico deja pasar el %.0f %% de la luz.\n", 100.0f / factor);
  Serial.println(F("[CAL] Copia esta línea en firmware/nodo/config.h:"));
  Serial.printf("  #define LUZ_FACTOR_VENTANA %.2f\n", factor);
  if (factor < 1.0f) {
    Serial.println(F("[CAL] OJO: con el acrílico midió MÁS luz. ¿Cambió la luz entre las dos?"));
  }
}
#endif

#if LUZ_SENSOR == LUZ_KY018
static void capturarLuz(int &destino, const char *nombre) {
  MedicionAnalogica m = medirLuz(MUESTRAS_CAPTURA);
  destino = m.mv;
  Serial.printf("[CAL] %s guardado: %d mV (mín %d · máx %d)\n", nombre, m.mv, m.mvMin, m.mvMax);
}
#endif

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
// PINES: ¿algún pin o cable falla? (el puente estuvo en 5 V hasta el 30-11-2026)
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
  Serial.println(F("[PINES] Un pin que da siempre 0 o siempre el máximo puede estar dañado o"));
  Serial.println(F("[PINES] con el cable suelto. Hazlo con la sonda de suelo EN AGUA."));

  // 1. Suelo (GPIO 34)
  int apagada = -1;
  if (sueloAlimentadaPorGpio()) {
    apagarSondaSuelo();
    delay(50);
    apagada = muestrearPin(PIN_SUELO, 10).mv;
    encenderSondaSuelo();
    delay(SUELO_T_ESTAB_MS);
  }
  MedicionAnalogica suelo = muestrearPin(PIN_SUELO, 20);
  int encendida = suelo.mv;
  apagarSondaSuelo();
  if (apagada >= 0) {
    Serial.printf("[PINES] 1. GPIO %d (suelo): sonda apagada %d mV · encendida %d mV\n", PIN_SUELO,
                  apagada, encendida);
  } else {
    Serial.printf("[PINES] 1. GPIO %d (suelo, %s): %d mV (mín %d · máx %d)\n", PIN_SUELO,
                  SUELO_TIPO == CAPACITIVO ? "capacitiva" : "resistiva", encendida, suelo.mvMin,
                  suelo.mvMax);
  }
  if (encendida >= MV_CASI_MAXIMO) {
#if SUELO_TIPO == CAPACITIVO
    avisoPin("GPIO 34 en el tope del ADC: el oscilador de la capacitiva no partió (NE555 a "
             "3,3 V) o AOUT está pegado a VCC. Revisa el cable amarillo; ver CAL -> SUELO.");
#else
    avisoPin("GPIO 34 siempre al máximo: revisa el cable de señal. Posible daño del GPIO 34.");
#endif
  } else if (encendida < MV_CASI_CERO) {
#if SUELO_TIPO == CAPACITIVO
    avisoPin("GPIO 34 en ~0 mV: revisa el cable amarillo (S de P34), el rojo (V) y el negro "
             "(G). Si siguen bien, la sonda no tiene alimentación o está dañada.");
#else
    avisoPin("GPIO 34 en ~0 mV con la sonda encendida: revisa el cable de señal y el de VCC. "
             "Si la sonda está en agua, posible daño del GPIO 34 o del de alimentación.");
#endif
  } else {
    Serial.println(F("[PINES]    OK: el GPIO 34 lee valores intermedios."));
  }

  // 2. Alimentación por GPIO (solo resistivas)
  if (sueloAlimentadaPorGpio()) {
    Serial.printf("[PINES] 2. GPIO %d (encendido de la sonda): ", SUELO_ALIM_GPIO);
    if (abs(encendida - apagada) < 30) {
      Serial.println();
      avisoPin("La señal no cambia al encender la sonda: revisa el cable de VCC en el pin S. "
               "Posible daño del GPIO de alimentación.");
    } else {
      Serial.printf("OK: la señal cambia %d mV al encender y apagar.\n", encendida - apagada);
    }
  } else {
    Serial.println(F("[PINES] 2. Alimentación de la sonda: fija (pin V). GPIO 25 libre."));
  }

  // 3. Luz
  char textoLuz[24];
#if LUZ_SENSOR == LUZ_BH1750
  float lux = -1;
  bool hayLux = leerLuxCrudo(lux);
  if (hayLux) {
    Serial.printf("[PINES] 3. Luz BH1750 (0x%02X): %.1f lux sin factor -> OK. GPIO 35 libre.\n",
                  BH1750_DIRECCION, lux);
    snprintf(textoLuz, sizeof(textoLuz), "Luz %.0f lx", lux);
  } else {
    Serial.printf("[PINES] 3. Luz BH1750 (0x%02X): sin respuesta\n", BH1750_DIRECCION);
    avisoPin("El BH1750 no responde: revisa SDA y SCL en las columnas de la protoboard, VCC "
             "en V, GND en G y que ADDR quede sin conectar (0x23).");
    snprintf(textoLuz, sizeof(textoLuz), "Luz BH1750 NO");
  }
#elif LUZ_SENSOR == LUZ_KY018
  MedicionAnalogica luz = medirLuz(20);
  Serial.printf("[PINES] 3. GPIO %d (luz): %d mV (mín %d · máx %d)\n", PIN_LUZ, luz.mv, luz.mvMin,
                luz.mvMax);
  if (luz.mv < MV_CASI_CERO || luz.mv >= MV_CASI_MAXIMO) {
    avisoPin("Luz en un extremo. Tapa el sensor (o ilumínalo) y repite PINES: si NO cambia, "
             "revisa el cable S en P35. Posible daño del GPIO 35.");
  } else {
    Serial.println(F("[PINES]    OK. Para confirmar, en LUZ tapa el sensor y mira que cambie."));
  }
  snprintf(textoLuz, sizeof(textoLuz), "Luz %d mV", luz.mv);
#else
  Serial.println(F("[PINES] 3. Luz: sin sensor configurado."));
  snprintf(textoLuz, sizeof(textoLuz), "Luz: sin sensor");
#endif

  // 4. DHT11 (GPIO 4)
  LecturaAire aire = leerAire();
  if (aire.tempValida && aire.humValida) {
    Serial.printf("[PINES] 4. DHT11 (GPIO %d): %.0f °C, %.0f %% -> OK\n", PIN_DHT, aire.temp, aire.hum);
  } else {
    Serial.printf("[PINES] 4. DHT11 (GPIO %d): sin respuesta\n", PIN_DHT);
    avisoPin("Revisa S en P4 y que + y - no estén invertidos. Si sigue sin responder, "
             "posible daño del GPIO 4 o del DHT11.");
  }

  // 5. Escaneo I2C (GPIO 21 y 22): OLED 0x3C y BH1750 0x23 en el mismo bus
  imprimirEscaneoI2C("[PINES] 5.");
  uint8_t dirs[16];
  int n = escanearI2C(dirs, 16);
  bool hayOled = false, hayBh = false;
  for (int i = 0; i < n && i < 16; i++) {
    if (dirs[i] == DIRECCION_OLED) hayOled = true;
#if LUZ_SENSOR == LUZ_BH1750
    if (dirs[i] == BH1750_DIRECCION) hayBh = true;
#endif
  }
  char texto[140];
  if (!hayOled) {
    snprintf(texto, sizeof(texto), "No aparece la OLED en 0x%02X: revisa SDA, SCL, VCC y GND. "
             "Posible daño del GPIO 21 o 22.", DIRECCION_OLED);
    avisoPin(texto);
  }
#if LUZ_SENSOR == LUZ_BH1750
  if (!hayBh) {
    snprintf(texto, sizeof(texto), "No aparece el BH1750 en 0x%02X%s.", BH1750_DIRECCION,
             hayOled ? " (la OLED sí: el bus funciona, revisa los cables del BH1750)" : "");
    avisoPin(texto);
  }
#endif
  if (hayOled && (LUZ_SENSOR != LUZ_BH1750 || hayBh)) {
    Serial.println(F("[PINES]    OK: el bus I2C tiene lo esperado."));
  }

  Serial.printf("[PINES] Resultado: %d aviso(s). ---------------------------\n", avisosPines);
  char linea1[24], linea3[24];
  if (apagada >= 0) snprintf(linea1, sizeof(linea1), "Suelo %d/%d mV", apagada, encendida);
  else snprintf(linea1, sizeof(linea1), "Suelo %d mV", encendida);
  snprintf(linea3, sizeof(linea3), "I2C %s DHT %s Av:%d", hayOled ? "OK" : "NO",
           aire.tempValida ? "OK" : "NO", avisosPines);
  mostrarTexto("DIAGNOSTICO PINES", linea1, textoLuz, linea3);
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

static void capturarTierra(int &destino, const char *nombre) {
  if (capturarSuelo(destino, nombre)) imprimirTierra();
}

bool atenderComandoCal(const String &comando) {
  if (comando == "FIN") {
    salirModoCal();
  } else if (comando == "MENU") {
    imprimirMenu();
  } else if (comando == "SUELO") {
    vista = Vista::SUELO;
    reiniciarVigilanciaFija();
    Serial.println(F("[CAL] Vista SUELO: SECO, MOJADO, TIERRA_SECA, TIERRA_REGADA o DIAG."));
  } else if (comando == "LUZ") {
    apagarVcc(F(" (otro comando)."));
    descartarMedicionSuelo();
    vista = Vista::LUZ;
#if LUZ_SENSOR == LUZ_BH1750
    Serial.println(F("[CAL] Vista LUZ (lux en vivo): SIN_TAPA y CON_TAPA para el factor de la ventana."));
#elif LUZ_SENSOR == LUZ_KY018
    Serial.println(F("[CAL] Vista LUZ: OSCURO (tapado) o SOL (a pleno sol)."));
#else
    Serial.println(F("[CAL] No hay sensor de luz configurado (LUZ_SENSOR LUZ_NINGUNO)."));
#endif
  } else if (comando == "SECO") {
    if (capturarSuelo(capturaSeco, "SECO")) imprimirSueloConfig();
  } else if (comando == "MOJADO") {
    if (capturarSuelo(capturaMojado, "MOJADO")) imprimirSueloConfig();
  } else if (comando == "TIERRA_SECA") {
    capturarTierra(capturaTierraSeca, "TIERRA_SECA");
  } else if (comando == "TIERRA_REGADA") {
    capturarTierra(capturaTierraRegada, "TIERRA_REGADA");
#if LUZ_SENSOR == LUZ_KY018
  } else if (comando == "OSCURO") {
    capturarLuz(capturaOscuro, "OSCURO");
    imprimirLuzConfig();
  } else if (comando == "SOL") {
    capturarLuz(capturaSol, "SOL");
    imprimirLuzConfig();
#endif
#if LUZ_SENSOR == LUZ_BH1750
  } else if (comando == "SIN_TAPA") {
    capturarLux(capturaSinTapa, "SIN_TAPA");
  } else if (comando == "CON_TAPA") {
    capturarLux(capturaConTapa, "CON_TAPA");
#endif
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

// Capacitiva: ¿la salida lleva SUELO_FIJO_SEGUNDOS sin moverse? Una sonda
// sana varía algunos mV (ruido) y cambia mucho al tocarla o mojarla.
static void vigilarSueloFijo(int mv) {
#if SUELO_TIPO == CAPACITIVO
  vistaMin = min(vistaMin, mv);
  vistaMax = max(vistaMax, mv);
  if (++vistaSegundos < SUELO_FIJO_SEGUNDOS) return;
  bool fija = vistaMax - vistaMin < SUELO_FIJO_MV && (mv >= MV_CASI_MAXIMO || mv < MV_CASI_CERO);
  if (fija) avisarCapacitivaSinRespuesta("la lectura quedó fija en un extremo por 10 s");
  reiniciarVigilanciaFija();
#else
  (void)mv;
#endif
}

static void mostrarSuelo(const MedicionSuelo &m) {
  Serial.printf("[CAL] suelo = %4d mV  (mín %4d · máx %4d en %d muestras)", m.mv, m.mvMin,
                m.mvMax, MUESTRAS_SUELO);
  int pct = m.valida ? sueloPorcentaje(m.mv) : -1;
  mostrarCalibracion("CAL SUELO", m.mv, pct, "SECO/MOJADO/TIERRA_");
  if (!m.valida) Serial.print(F("  -> FALLA: casi 0 mV, revisa el cable de señal y el de VCC"));
  else if (pct >= 0) Serial.printf("  -> %d %%", pct);
  else Serial.print(F("  -> sin calibrar"));
  Serial.println();
  vigilarSueloFijo(m.mv);
}

static void mostrarLuz() {
#if LUZ_SENSOR == LUZ_BH1750
  float crudo = -1;
  bool ok = leerLuxCrudo(crudo);
  char linea[24] = "";
  if (ok) {
    float lux = crudo * (float)LUZ_FACTOR_VENTANA;
    Serial.printf("[CAL] luz = %.1f lux medidos · %.1f lux con factor %.2f\n", crudo, lux,
                  (float)LUZ_FACTOR_VENTANA);
    snprintf(linea, sizeof(linea), "medido %.0f lx", crudo);
    mostrarCalibracionLux("CAL LUZ (BH1750)", true, lux, linea, "SIN_TAPA/CON_TAPA");
  } else {
    Serial.println(F("[CAL] luz = sin respuesta del BH1750 (revisa PINES)"));
    mostrarCalibracionLux("CAL LUZ (BH1750)", false, 0, "Sin respuesta", "PINES");
  }
#elif LUZ_SENSOR == LUZ_KY018
  MedicionAnalogica m = medirLuz(MUESTRAS_LUZ);
  int pct = luzPorcentaje(m.mv);
  Serial.printf("[CAL] luz = %4d mV  (mín %4d · máx %4d)", m.mv, m.mvMin, m.mvMax);
  if (pct >= 0) Serial.printf("  -> %d %%", pct);
  else Serial.print(F("  -> sin calibrar"));
  Serial.println();
  mostrarCalibracion("CAL LUZ", m.mv, pct, "OSCURO / SOL");
#else
  mostrarTexto("CAL LUZ", "Sin sensor de luz", "", "SUELO / PINES");
#endif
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
