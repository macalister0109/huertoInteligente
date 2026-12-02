// Pantalla OLED SSD1306 128×64 (I2C en GPIO 21/22).
//
// Dos pantallas que se alternan cada PANTALLA_ALTERNAR_MS (5 s), con letra
// grande para leer desde lejos. Arriba, siempre el estado de la red:
//
//   Pantalla 1 (aire)            Pantalla 2 (suelo y luz)
//   ┌────────────────────────┐   ┌────────────────────────┐
//   │WiFi OK  Pend:3    15:04│   │WiFi OK  Pend:3    15:04│
//   │Temp.   23°C            │   │Suelo   42%         OK  │ <- SECO / OK / AGUA
//   │Aire    61%             │   │Luz     18,2 klx        │
//   │                     1/2│   │                     2/2│
//   └────────────────────────┘   └────────────────────────┘
//
// Sin calibración se lee «Calibrar» (suelo) o «Calibrar luz» (KY-018): nunca
// un % inventado. Con el BH1750 la luz va en lux («850 lx», «18,2 klx»). Si la pantalla no está conectada, el nodo sigue funcionando igual.
#pragma once

#include <Arduino.h>

#include "sensores.h"

enum class EstadoRed { CONECTANDO, WIFI_OK, SIN_WIFI, ERROR_API };

static const uint8_t PAGINAS_PANTALLA = 2;

bool iniciarPantalla();
// pagina: 0 = aire, 1 = suelo y luz
void mostrarLectura(const LecturaAire &aire, const LecturaSuelo &suelo, const LecturaLuz &luz,
                    EstadoRed red, uint16_t pendientes, uint8_t pagina);
// Modo CAL: título («CAL SUELO», «CAL LUZ»), mV actuales, % (-1 = sin calibrar)
// y la línea de comandos de abajo
void mostrarCalibracion(const char *titulo, int mv, int pct, const char *comandos);
// Modo CAL de la luz con el BH1750: lux en grande, una línea y los comandos
void mostrarCalibracionLux(const char *titulo, bool valido, float lux, const char *linea,
                           const char *comandos);
// «850» + «lx» o «18,2» + «klx» (también para el Serial)
void formatearLux(float lux, char *numero, size_t largoNumero, const char **unidad);
// Texto libre de varias líneas (diagnóstico de pines)
void mostrarTexto(const char *titulo, const char *linea1, const char *linea2,
                  const char *linea3);

// Texto corto del estado ("WiFi OK", "Sin WiFi", ...), también para el log
const char *textoEstadoRed(EstadoRed red);
