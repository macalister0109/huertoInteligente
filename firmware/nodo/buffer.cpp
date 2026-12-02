#include "buffer.h"

#include <LittleFS.h>

#include "config.h"

static const char *ARCHIVO = "/lecturas.bin";
static const char *ARCHIVO_ANTIGUO = "/lecturas_antiguo.bin";
static const uint32_t MAGICO = 0x48554552;  // "HUER"
// 2: el registro incluye sueloSensor. 3: también la luz (KY-018).
// 4: también los lux (BH1750).
// Un buffer de un formato anterior se migra sin perder lecturas.
static const uint16_t VERSION_FORMATO = 4;

// Encabezado al inicio del archivo; después van los registros
struct Encabezado {
  uint32_t magico;
  uint16_t version;
  uint16_t capacidad;
  uint16_t cabeza;      // posición del más antiguo
  uint16_t cantidad;
  uint32_t descartadas; // por buffer lleno (histórico)
};

// Formatos anteriores: 1 = sin sensor ni luz; 2 = con sueloSensor, sin luz;
// 3 = con la luz de la KY-018, sin lux
struct RegistroV1 {
  uint32_t seq;
  uint32_t medidoEn;
  int16_t temp10;
  int16_t hum10;
  int16_t sueloPct;
  int16_t sueloMv;
};

struct RegistroV2 {
  RegistroV1 base;
  char sueloSensor[16];
};

// Cada formato empieza con el anterior: se leen todos en un RegistroV3
struct RegistroV3 {
  RegistroV2 v2;
  int16_t luzPct;
  int16_t luzMv;
  char luzSensor[16];
};
static_assert(sizeof(RegistroV3) == offsetof(Registro, lux),
              "RegistroV3 debe calzar con el inicio de Registro");

static size_t tamanoRegistro(uint16_t version) {
  switch (version) {
    case 1: return sizeof(RegistroV1);
    case 2: return sizeof(RegistroV2);
    case 3: return sizeof(RegistroV3);
    default: return sizeof(Registro);
  }
}

static Encabezado enc;
static bool listo = false;

static size_t posicion(uint16_t indice, size_t tamano = sizeof(Registro)) {
  return sizeof(Encabezado) + (size_t)indice * tamano;
}

static bool escribirEncabezado(File &f) {
  f.seek(0);
  return f.write((const uint8_t *)&enc, sizeof(enc)) == sizeof(enc);
}

static bool crearArchivoVacio() {
  enc = {MAGICO, VERSION_FORMATO, BUFFER_MAX_LECTURAS, 0, 0, 0};
  File f = LittleFS.open(ARCHIVO, "w");
  if (!f) return false;
  bool ok = f.write((const uint8_t *)&enc, sizeof(enc)) == sizeof(enc);
  Registro vacio = {};
  for (uint16_t i = 0; ok && i < BUFFER_MAX_LECTURAS; i++) {
    ok = f.write((const uint8_t *)&vacio, sizeof(vacio)) == sizeof(vacio);
  }
  f.close();
  return ok;
}

// Pasa las lecturas pendientes de un buffer de formato anterior al actual, en
// orden. Lo que el formato antiguo no guardaba va vacío: sensor "" (null en el
// JSON; el equipo central lo asigna según la fecha) y luz sin dato.
static void migrarFormatoAntiguo() {
  Encabezado viejo = enc;
  size_t tamano = tamanoRegistro(viejo.version);
  LittleFS.remove(ARCHIVO_ANTIGUO);
  if (!LittleFS.rename(ARCHIVO, ARCHIVO_ANTIGUO) || !crearArchivoVacio()) {
    Serial.println(F("[Buffer] ERROR al migrar el buffer antiguo: se parte vacío"));
    crearArchivoVacio();
    return;
  }
  listo = true;
  File f = LittleFS.open(ARCHIVO_ANTIGUO, "r");
  uint16_t pasadas = 0;
  for (uint16_t i = 0; f && i < viejo.cantidad; i++) {
    RegistroV3 v = {};
    f.seek(posicion((viejo.cabeza + i) % viejo.capacidad, tamano));
    if (f.read((uint8_t *)&v, tamano) != tamano) break;
    Registro r = {};
    r.seq = v.v2.base.seq;
    r.medidoEn = v.v2.base.medidoEn;
    r.temp10 = v.v2.base.temp10;
    r.hum10 = v.v2.base.hum10;
    r.sueloPct = v.v2.base.sueloPct;
    r.sueloMv = v.v2.base.sueloMv;
    if (viejo.version >= 2) memcpy(r.sueloSensor, v.v2.sueloSensor, sizeof(r.sueloSensor));
    r.luzPct = SIN_VALOR;
    r.luzMv = SIN_VALOR;
    if (viejo.version >= 3) {
      r.luzPct = v.luzPct;
      r.luzMv = v.luzMv;
      memcpy(r.luzSensor, v.luzSensor, sizeof(r.luzSensor));
    }
    r.lux = NAN;
    if (guardarEnBuffer(r)) pasadas++;
  }
  if (f) f.close();
  enc.descartadas += viejo.descartadas;
  LittleFS.remove(ARCHIVO_ANTIGUO);
  Serial.printf("[Buffer] Formato %u migrado: %u lecturas pendientes conservadas\n",
                viejo.version, pasadas);
}

bool iniciarBuffer() {
  // true = formatear si la partición está vacía o dañada (solo la primera vez)
  if (!LittleFS.begin(true)) {
    Serial.println(F("[Buffer] ERROR: no se pudo montar la memoria flash (LittleFS)"));
    return false;
  }
  File f = LittleFS.open(ARCHIVO, "r");
  bool valido = false;
  if (f && f.read((uint8_t *)&enc, sizeof(enc)) == sizeof(enc)) {
    valido = enc.magico == MAGICO && enc.version == VERSION_FORMATO &&
             enc.capacidad == BUFFER_MAX_LECTURAS && enc.cantidad <= enc.capacidad &&
             enc.cabeza < enc.capacidad && f.size() == posicion(enc.capacidad);
  }
  bool esAntiguo = !valido && enc.magico == MAGICO &&
                   enc.version >= 1 && enc.version < VERSION_FORMATO &&
                   enc.cantidad <= enc.capacidad && enc.cabeza < enc.capacidad && f &&
                   f.size() == posicion(enc.capacidad, tamanoRegistro(enc.version));
  if (f) f.close();

  if (esAntiguo) {
    migrarFormatoAntiguo();
    valido = true;
  }
  if (!valido) {
    Serial.println(F("[Buffer] Creando buffer nuevo en la memoria flash"));
    if (!crearArchivoVacio()) {
      Serial.println(F("[Buffer] ERROR: no se pudo crear el archivo del buffer"));
      return false;
    }
  }
  listo = true;
  Serial.printf("[Buffer] Listo: %u lecturas pendientes (capacidad %u)\n", enc.cantidad,
                enc.capacidad);
  return true;
}

bool guardarEnBuffer(const Registro &r) {
  if (!listo) return false;
  File f = LittleFS.open(ARCHIVO, "r+");
  if (!f) return false;

  if (enc.cantidad == enc.capacidad) {
    // Lleno: se pierde la más antigua para dejar lugar a la nueva
    enc.cabeza = (enc.cabeza + 1) % enc.capacidad;
    enc.cantidad--;
    enc.descartadas++;
    Serial.println(F("[Buffer] AVISO: buffer lleno, se descartó la lectura más antigua"));
  }
  uint16_t cola = (enc.cabeza + enc.cantidad) % enc.capacidad;
  f.seek(posicion(cola));
  bool ok = f.write((const uint8_t *)&r, sizeof(r)) == sizeof(r);
  if (ok) {
    enc.cantidad++;
    ok = escribirEncabezado(f);
  }
  f.close();
  return ok;
}

bool primeroDelBuffer(Registro &r) {
  if (!listo || enc.cantidad == 0) return false;
  File f = LittleFS.open(ARCHIVO, "r");
  if (!f) return false;
  f.seek(posicion(enc.cabeza));
  bool ok = f.read((uint8_t *)&r, sizeof(r)) == sizeof(r);
  f.close();
  return ok;
}

void sacarPrimeroDelBuffer() {
  if (!listo || enc.cantidad == 0) return;
  enc.cabeza = (enc.cabeza + 1) % enc.capacidad;
  enc.cantidad--;
  File f = LittleFS.open(ARCHIVO, "r+");
  if (!f) return;
  escribirEncabezado(f);
  f.close();
}

uint16_t pendientesEnBuffer() { return listo ? enc.cantidad : 0; }

uint32_t descartadasPorBufferLleno() { return enc.descartadas; }
