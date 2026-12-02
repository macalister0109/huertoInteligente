// Modo calibración y diagnóstico (sin recompilar).
//
// En el Monitor Serie (115200, "Nueva línea") escribe CAL. Después:
//
//   SUELO   muestra los mV del suelo cada segundo (vista inicial)
//     SECO    guarda el valor actual: sonda al aire, limpia y seca (0 %)
//     MOJADO  guarda el valor actual: sonda en agua hasta la línea (100 %)
//     TIERRA_SECA / TIERRA_REGADA  (opcional) la sonda en la tierra de la cama
//     DIAG    mV a distintos tiempos tras encender la sonda
//     VCC     (solo resistivas por GPIO) sonda encendida 10 s para el multímetro
//   LUZ     BH1750: lux en vivo · SIN_TAPA / CON_TAPA = factor de la ventana
//           KY-018: mV en vivo · OSCURO (tapado, 0 %) / SOL (pleno sol, 100 %)
//   PINES   diagnóstico: suelo (GPIO 34), luz, DHT11 y escaneo I2C (0x23, 0x3C)
//   MENU    vuelve a mostrar esta ayuda
//   FIN     sale y vuelve a las lecturas normales
//
// Capacitiva: si SECO y MOJADO quedan a menos de 300 mV, o la lectura queda
// fija en un extremo, avisa «Sensor capacitivo sin respuesta a 3.3 V» (NE555).
//
// Con los dos puntos de suelo o de luz imprime las líneas para config.h y el
// SENTIDO detectado (más agua / más luz = más o menos mV): no se supone.
#pragma once

#include <Arduino.h>

// Lee el Serial sin bloquear. Devuelve true cuando llegó una línea completa
// (en mayúsculas y sin espacios en los extremos).
bool leerComando(String &comando);

bool enModoCal();
void entrarModoCal();
void salirModoCal();

// Procesa un comando del modo CAL. Devuelve true si lo usó.
bool atenderComandoCal(const String &comando);

// Llamar en cada vuelta de loop(): imprime cada segundo mientras está activo.
void actualizarModoCal();
