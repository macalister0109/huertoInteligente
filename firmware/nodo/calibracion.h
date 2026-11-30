// Modo calibración y diagnóstico (sin recompilar).
//
// En el Monitor Serie (115200, "Nueva línea") escribe CAL. Después:
//
//   SUELO   muestra los mV del suelo cada segundo (vista inicial)
//     SECO    guarda el valor actual: sonda al aire, limpia y seca (0 %)
//     MOJADO  guarda el valor actual: sonda en agua hasta la línea (100 %)
//     DIAG    mV a distintos tiempos tras encender la sonda
//     VCC     deja la sonda encendida 10 s, para medirla con el multímetro
//   LUZ     muestra los mV de la luz cada segundo
//     OSCURO  guarda el valor actual: sensor tapado (0 %)
//     SOL     guarda el valor actual: a pleno sol (100 %)
//   PINES   diagnóstico de pines: GPIO 34 y 35, DHT11, escaneo I2C y GPIO 25
//   MENU    vuelve a mostrar esta ayuda
//   FIN     sale y vuelve a las lecturas normales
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
