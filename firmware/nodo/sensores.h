// Sensores del nodo. Una función por sensor; para sumar otro sensor
// (luz en el prototipo 2) se agrega su función y su campo en Lectura.
#pragma once

#include <Arduino.h>

// Tipos de sonda de suelo para SUELO_TIPO en config.h
#define RESISTIVO 1   // electrodos expuestos (DFRobot V2, YL-69): se corroen con corriente continua
#define CAPACITIVO 2  // electrodos aislados: puede quedar siempre alimentada

// Aire: DHT11 (0 a 50 °C, ±2 °C, resolución 1 °C)
struct LecturaAire {
  bool tempValida = false;
  float temp = NAN;       // °C
  bool humValida = false;
  float hum = NAN;        // % humedad del aire
};

// Medición cruda del suelo (promedio de varias muestras)
struct MedicionSuelo {
  bool valida = false;
  int mv = -1;            // promedio
  int mvMin = -1;
  int mvMax = -1;
};

// Suelo ya interpretado
struct LecturaSuelo {
  bool mvValido = false;
  int mv = -1;
  bool pctValido = false; // false si la sonda falla o aún no está calibrada
  int pct = -1;           // 0 a 100 %
};

struct Lectura {
  LecturaAire aire;
  LecturaSuelo suelo;
  // Luz: no hay sensor en el prototipo 1 (va null). Prototipo 2: HU-04.
  bool luzValida = false;
  float luz = NAN;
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

// Conversión lineal entre SUELO_MV_SECO y SUELO_MV_MOJADO, acotada a 0–100.
// Devuelve -1 si la sonda no está calibrada: NUNCA se inventa un porcentaje.
int sueloPorcentaje(int mv);
bool sueloCalibrado();
bool sueloAlimentadaPorGpio();
