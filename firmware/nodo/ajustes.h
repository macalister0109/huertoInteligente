// config.h + valores por defecto y revisiones al compilar.
//
// Todos los módulos incluyen este archivo en vez de config.h directamente:
// así un config.h antiguo (sin las constantes nuevas) sigue compilando con
// valores seguros, y una combinación imposible avisa al compilar.
#pragma once

#include "config.h"

// Tipos de sonda de suelo para SUELO_TIPO
#define RESISTIVO 1   // electrodos expuestos (DFRobot V2, YL-69): se corroen con corriente continua
#define CAPACITIVO 2  // electrodos aislados: puede quedar siempre alimentada

// ---------------------------------------------------------------------------
// Suelo
// ---------------------------------------------------------------------------
// Nombre antiguo (SUELO_SENSOR) aceptado por compatibilidad
#if !defined(SUELO_SENSOR_ID) && defined(SUELO_SENSOR)
#define SUELO_SENSOR_ID SUELO_SENSOR
#endif
#ifndef SUELO_SENSOR_ID
#error "Falta SUELO_SENSOR_ID en config.h (ej. \"dfrobot_v2\"). Mira config.example.h"
#endif
#ifndef SUELO_TIPO
#error "Falta SUELO_TIPO en config.h (RESISTIVO o CAPACITIVO). Mira config.example.h"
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

// Capacitiva: espera tras el arranque antes de la primera lectura (el
// oscilador y el filtro RC de la sonda tardan en asentarse)
#ifndef SUELO_T_ARRANQUE_MS
#define SUELO_T_ARRANQUE_MS 1500
#endif

// ---------------------------------------------------------------------------
// Luz. Sensores posibles para LUZ_SENSOR (no se llama «BH1750» a secas
// porque ese es el nombre de la clase de la librería):
// ---------------------------------------------------------------------------
#define LUZ_NINGUNO 0  // sin sensor de luz: lux y luz_pct van null
#define LUZ_KY018 1    // fotorresistencia KY-018 (análoga, GPIO 35): luz RELATIVA 0–100 %
#define LUZ_BH1750 2   // BH1750 (GY-302) por I2C: lux absolutos

// Un config.h antiguo (sin LUZ_SENSOR) sigue con la KY-018
#ifndef LUZ_SENSOR
#define LUZ_SENSOR LUZ_KY018
#endif
#if LUZ_SENSOR != LUZ_NINGUNO && LUZ_SENSOR != LUZ_KY018 && LUZ_SENSOR != LUZ_BH1750
#error "LUZ_SENSOR debe ser LUZ_BH1750, LUZ_KY018 o LUZ_NINGUNO"
#endif

#ifndef PIN_LUZ
#define PIN_LUZ 35
#endif
#ifndef LUZ_SENSOR_ID
#if LUZ_SENSOR == LUZ_BH1750
#define LUZ_SENSOR_ID "bh1750"
#elif LUZ_SENSOR == LUZ_KY018
#define LUZ_SENSOR_ID "ky018_ldr"
#else
#define LUZ_SENSOR_ID ""
#endif
#endif

// BH1750: dirección (ADDR sin conectar o a GND = 0x23; a VCC = 0x5C) y MTreg.
// MTreg 31 (el mínimo) amplía el rango a ~121 500 lux para el sol directo
// (con el de fábrica, 69, se satura a ~54 600 lux). README, sección 5.
#ifndef BH1750_DIRECCION
#define BH1750_DIRECCION 0x23
#endif
#ifndef BH1750_MTREG
#define BH1750_MTREG 31
#endif
// Corrección por el acrílico de la ventana de la tapa: lux enviados =
// lux medidos × factor. 1.0 = sin corrección. Se mide con CAL -> LUZ ->
// SIN_TAPA y CON_TAPA (README, sección 5).
#ifndef LUZ_FACTOR_VENTANA
#define LUZ_FACTOR_VENTANA 1.0
#endif
#ifndef LUZ_MV_OSCURO
#define LUZ_MV_OSCURO -1
#endif
#ifndef LUZ_MV_SOL
#define LUZ_MV_SOL -1
#endif
#ifndef MUESTRAS_LUZ
#define MUESTRAS_LUZ 10
#endif

// ---------------------------------------------------------------------------
// Pantalla
// ---------------------------------------------------------------------------
#ifndef PANTALLA_ALTERNAR_MS
#define PANTALLA_ALTERNAR_MS 5000
#endif

// Con menos diferencia que esto entre los dos puntos, una calibración no sirve
#define CALIBRACION_DIFERENCIA_MIN_MV 100
