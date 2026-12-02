#include "pantalla.h"

#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>

#include "ajustes.h"
#include "hora.h"

static Adafruit_SSD1306 pantalla(128, 64, &Wire, -1);
static bool hayPantalla = false;

static const uint8_t SIMBOLO_GRADOS = 248;  // en la tabla cp437

bool iniciarPantalla() {
  Wire.begin(PIN_SDA, PIN_SCL);
  hayPantalla = pantalla.begin(SSD1306_SWITCHCAPVCC, DIRECCION_OLED);
  if (!hayPantalla) {
    Serial.println(F("[OLED] No encontrada: revisa SDA->21, SCL->22, VCC y GND (o prueba 0x3D)"));
    return false;
  }
  pantalla.cp437(true);
  pantalla.setTextColor(SSD1306_WHITE);
  pantalla.clearDisplay();
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 0);
  pantalla.println(F("Huerto Inteligente"));
  pantalla.println();
  pantalla.println(F("Nodo " NODO_ID));
  pantalla.println(F("Iniciando..."));
  pantalla.display();
  return true;
}

const char *textoEstadoRed(EstadoRed red) {
  switch (red) {
    case EstadoRed::WIFI_OK:   return "WiFi OK";
    case EstadoRed::SIN_WIFI:  return "Sin WiFi";
    case EstadoRed::ERROR_API: return "Error API";
    default:                   return "Conectando";
  }
}

// Línea de estado arriba, en letra chica
static void barraEstado(EstadoRed red, uint16_t pendientes) {
  char texto[24];
  if (pendientes > 0) snprintf(texto, sizeof(texto), "%s Pend:%u", textoEstadoRed(red), pendientes);
  else snprintf(texto, sizeof(texto), "%s", textoEstadoRed(red));

  pantalla.setTextSize(1);
  pantalla.setCursor(0, 0);
  pantalla.print(texto);
  // La hora (5 caracteres de 6 px) a la derecha, solo si cabe junto al estado
  if (strlen(texto) <= 15) {
    char hora[6];
    formatearHoraLocal(hora, sizeof(hora));
    pantalla.setCursor(128 - 5 * 6, 0);
    pantalla.print(hora);
  }
  pantalla.drawFastHLine(0, 9, 128, SSD1306_WHITE);
}

// Una fila: etiqueta chica a la izquierda y valor grande a la derecha
static const int X_VALOR = 46;

static void fila(int y, const __FlashStringHelper *etiqueta) {
  pantalla.setTextSize(1);
  pantalla.setCursor(0, y + 4);
  pantalla.print(etiqueta);
  pantalla.setTextSize(2);
  pantalla.setCursor(X_VALOR, y);
}

// Texto chico en lugar del valor (ej. «Calibrar»), alineado con la etiqueta
static void textoEnFila(int y, const __FlashStringHelper *texto) {
  pantalla.setTextSize(1);
  pantalla.setCursor(X_VALOR, y + 4);
  pantalla.print(texto);
}

// Aviso corto a la derecha de una fila (SECO / OK / AGUA / FALLA)
static void avisoDerecha(int y, const char *aviso) {
  pantalla.setTextSize(1);
  pantalla.setCursor(128 - (int)strlen(aviso) * 6, y + 4);
  pantalla.print(aviso);
}

static void indicadorPagina(uint8_t pagina) {
  char texto[6];
  snprintf(texto, sizeof(texto), "%u/%u", pagina + 1, PAGINAS_PANTALLA);
  pantalla.setTextSize(1);
  pantalla.setCursor(128 - (int)strlen(texto) * 6, 56);
  pantalla.print(texto);
}

static const int FILA_1 = 14;
static const int FILA_2 = 36;

static void paginaAire(const LecturaAire &aire) {
  fila(FILA_1, F("Temp."));
  if (aire.tempValida) pantalla.print(aire.temp, 0);
  else pantalla.print(F("--"));
  pantalla.write(SIMBOLO_GRADOS);
  pantalla.print(F("C"));

  fila(FILA_2, F("Aire"));
  if (aire.humValida) pantalla.print(aire.hum, 0);
  else pantalla.print(F("--"));
  pantalla.print(F("%"));
}

// Lux en formato corto: «850 lx» bajo 1000 y «18,2 klx» desde 1000 (coma
// decimal). El número va en letra grande y la unidad en chica, para que
// quepa en la fila hasta «121,5 klx».
void formatearLux(float lux, char *numero, size_t largoNumero, const char **unidad) {
  if (lux < 999.5f) {
    snprintf(numero, largoNumero, "%ld", lroundf(lux));
    *unidad = "lx";
    return;
  }
  long decimas = lroundf(lux / 100.0f);  // klx con un decimal
  snprintf(numero, largoNumero, "%ld,%ld", decimas / 10, decimas % 10);
  *unidad = "klx";
}

static void imprimirLux(float lux) {
  char numero[12];
  const char *unidad;
  formatearLux(lux, numero, sizeof(numero), &unidad);
  pantalla.print(numero);         // letra grande (la deja fila())
  int16_t x = pantalla.getCursorX() + 3;
  int16_t y = pantalla.getCursorY() + 7;
  pantalla.setTextSize(1);
  pantalla.setCursor(x, y);
  pantalla.print(unidad);
}

static void paginaSueloLuz(const LecturaSuelo &suelo, const LecturaLuz &luz) {
  fila(FILA_1, F("Suelo"));
  if (!suelo.mvValido) {
    pantalla.print(F("--%"));
    avisoDerecha(FILA_1, "FALLA");
  } else if (!suelo.pctValido) {
    textoEnFila(FILA_1, F("Calibrar"));       // hay mV pero no calibración
  } else {
    pantalla.print(suelo.pct);
    pantalla.print(F("%"));
    avisoDerecha(FILA_1, suelo.pct < SUELO_MIN ? "SECO" : suelo.pct > SUELO_MAX ? "AGUA" : "OK");
  }

  fila(FILA_2, F("Luz"));
#if LUZ_SENSOR == LUZ_BH1750
  if (!luz.luxValido) {
    pantalla.print(F("--"));
    avisoDerecha(FILA_2, "FALLA");
  } else {
    imprimirLux(luz.lux);  // ocupa la fila entera (la saturación se avisa por Serial)
  }
#elif LUZ_SENSOR == LUZ_KY018
  if (!luz.mvValido) {
    pantalla.print(F("--%"));
  } else if (!luz.pctValido) {
    textoEnFila(FILA_2, F("Calibrar luz"));
  } else {
    pantalla.print(luz.pct);
    pantalla.print(F("%"));
  }
#else
  textoEnFila(FILA_2, F("sin sensor"));
#endif
}

void mostrarLectura(const LecturaAire &aire, const LecturaSuelo &suelo, const LecturaLuz &luz,
                    EstadoRed red, uint16_t pendientes, uint8_t pagina) {
  if (!hayPantalla) return;
  pantalla.clearDisplay();
  barraEstado(red, pendientes);
  pagina %= PAGINAS_PANTALLA;
  if (pagina == 0) paginaAire(aire);
  else paginaSueloLuz(suelo, luz);
  indicadorPagina(pagina);
  pantalla.display();
}

void mostrarCalibracion(const char *titulo, int mv, int pct, const char *comandos) {
  if (!hayPantalla) return;
  pantalla.clearDisplay();
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 0);
  pantalla.print(titulo);
  pantalla.drawFastHLine(0, 9, 128, SSD1306_WHITE);
  pantalla.setTextSize(2);
  pantalla.setCursor(0, 16);
  pantalla.print(mv);
  pantalla.print(F(" mV"));
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 40);
  if (pct >= 0) {
    pantalla.print(pct);
    pantalla.print(F(" %"));
  } else {
    pantalla.print(F("Calibrar"));
  }
  pantalla.setCursor(0, 54);
  pantalla.print(comandos);
  pantalla.display();
}

void mostrarCalibracionLux(const char *titulo, bool valido, float lux, const char *linea,
                           const char *comandos) {
  if (!hayPantalla) return;
  pantalla.clearDisplay();
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 0);
  pantalla.print(titulo);
  pantalla.drawFastHLine(0, 9, 128, SSD1306_WHITE);
  pantalla.setTextSize(2);
  pantalla.setCursor(0, 16);
  if (valido) {
    char numero[12];
    const char *unidad;
    formatearLux(lux, numero, sizeof(numero), &unidad);
    pantalla.print(numero);
    pantalla.print(' ');
    pantalla.print(unidad);
  } else {
    pantalla.print(F("-- lx"));
  }
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 40);
  pantalla.print(linea ? linea : "");
  pantalla.setCursor(0, 54);
  pantalla.print(comandos);
  pantalla.display();
}

void mostrarTexto(const char *titulo, const char *linea1, const char *linea2,
                  const char *linea3) {
  if (!hayPantalla) return;
  pantalla.clearDisplay();
  pantalla.setTextSize(1);
  pantalla.setCursor(0, 0);
  pantalla.print(titulo);
  pantalla.drawFastHLine(0, 9, 128, SSD1306_WHITE);
  const char *lineas[] = {linea1, linea2, linea3};
  for (int i = 0; i < 3; i++) {
    pantalla.setCursor(0, 16 + i * 16);
    pantalla.print(lineas[i] ? lineas[i] : "");
  }
  pantalla.display();
}
