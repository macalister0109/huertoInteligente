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

// ---------------------------------------------------------------------------
// Luz (fotorresistencia KY-018). Si config.h no la trae, queda sin calibrar.
// ---------------------------------------------------------------------------
#ifndef PIN_LUZ
#define PIN_LUZ 35
#endif
#ifndef LUZ_SENSOR_ID
#define LUZ_SENSOR_ID "ky018_ldr"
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
