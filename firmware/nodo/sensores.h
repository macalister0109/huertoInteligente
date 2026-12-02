// Sensores del nodo. Una función por sensor; para sumar otro sensor
// se agrega su función y su campo en Lectura.
#pragma once

#include <Arduino.h>

#include "ajustes.h"   // RESISTIVO / CAPACITIVO y valores por defecto

// Aire: DHT11 (0 a 50 °C, ±2 °C, resolución 1 °C)
struct LecturaAire {
  bool tempValida = false;
  float temp = NAN;       // °C
  bool humValida = false;
  float hum = NAN;        // % humedad del aire
};

// Medición analógica cruda (promedio de varias muestras)
struct MedicionAnalogica {
  bool valida = false;
  int mv = -1;            // promedio
  int mvMin = -1;
  int mvMax = -1;
};
using MedicionSuelo = MedicionAnalogica;

// Suelo ya interpretado
struct LecturaSuelo {
  bool mvValido = false;
  int mv = -1;
  bool pctValido = false; // false si la sonda falla o aún no está calibrada
  int pct = -1;           // 0 a 100 %
};

// Luz. Según LUZ_SENSOR:
//   KY-018: mV crudos y % relativo entre los puntos OSCURO y SOL
//   BH1750: lux absolutos (ya × LUZ_FACTOR_VENTANA); mV y % no se usan
struct LecturaLuz {
  bool mvValido = false;
  int mv = -1;
  bool pctValido = false; // false si aún no está calibrada
  int pct = -1;           // 0 a 100 %
  bool luxValido = false; // false si el BH1750 no responde (lux = null)
  float lux = NAN;
  bool saturado = false;  // el BH1750 llegó a su tope (~121 500 lux con MTreg 31)
};

struct Lectura {
  LecturaAire aire;
  LecturaSuelo suelo;
  LecturaLuz luz;
};

// Deja la sonda de suelo APAGADA. Se llama lo primero en setup(), antes que
// cualquier otra cosa: así queda apagada también tras un reinicio o watchdog.
void apagarSondaSuelo();
// Solo para el diagnóstico del modo CAL (quien la enciende debe apagarla)
void encenderSondaSuelo();

void iniciarSensores();

LecturaAire leerAire();

// --- Suelo sin bloquear (máquina de estados con millis) ---------------------
// 1. pedirMedicionSuelo(): enciende la sonda (si se alimenta por GPIO).
// 2. actualizarMedicionSuelo() en cada vuelta de loop(): tras SUELO_T_ESTAB_MS
//    toma las muestras (~5 ms), apaga la sonda y deja el resultado listo.
// 3. tomarMedicionSuelo(m): true una sola vez, cuando el resultado está listo.
// Mientras espera, el loop sigue atendiendo la pantalla, el WiFi y el envío.
bool pedirMedicionSuelo(int muestras);   // false si ya hay una en curso
void actualizarMedicionSuelo();
bool midiendoSuelo();
bool tomarMedicionSuelo(MedicionSuelo &m);

// Versión bloqueante (espera SUELO_T_ESTAB_MS como máximo + las muestras).
// Solo para comandos del modo CAL (SECO, MOJADO, DIAG).
MedicionSuelo medirSuelo(int muestras);

// mV -> lectura interpretada (porcentaje si hay calibración)
LecturaSuelo interpretarSuelo(const MedicionSuelo &m);

// Conversión lineal entre SUELO_MV_SECO (0 %) y SUELO_MV_MOJADO (100 %),
// acotada a 0–100, en el sentido que den los dos puntos. Devuelve -1 si la
// sonda no está calibrada: NUNCA se inventa un porcentaje.
int sueloPorcentaje(int mv);
bool sueloCalibrado();
bool sueloMasAguaMasMv();
bool sueloAlimentadaPorGpio();

// Capacitiva: true mientras no pasan SUELO_T_ARRANQUE_MS desde iniciarSensores()
bool sueloArrancando();

// --- I2C (SDA 21, SCL 22): OLED 0x3C y BH1750 0x23 en el mismo bus ---------
// Llena `direcciones` (hasta `max`) y devuelve cuántos dispositivos respondieron
int escanearI2C(uint8_t *direcciones, int max);
// Imprime el escaneo por Serial con el nombre de lo esperado
void imprimirEscaneoI2C(const char *prefijo);

// --- Luz ---------------------------------------------------------------------
// leerLuz() sirve para los dos sensores. Con el BH1750 no bloquea (modo
// continuo: lee el último valor); si no responde, reintenta iniciarlo cada 30 s.
LecturaLuz leerLuz();
const char *nombreSensorLuz();
// BH1750: ¿respondió al iniciarlo? y lux SIN el factor de la ventana (para CAL)
bool luzBh1750Lista();
bool leerLuxCrudo(float &lux);

// KY-018 en PIN_LUZ, siempre alimentada; bloque corto de ~5 ms
MedicionAnalogica muestrearPin(uint8_t pin, int muestras);
MedicionAnalogica medirLuz(int muestras);
LecturaLuz interpretarLuz(const MedicionAnalogica &m);
// Entre LUZ_MV_OSCURO (0 %) y LUZ_MV_SOL (100 %); -1 sin calibrar
int luzPorcentaje(int mv);
bool luzCalibrada();
bool luzMasLuzMasMv();
