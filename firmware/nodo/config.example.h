// Configuración del nodo del Huerto Inteligente.
//
// CÓMO USARLO: copia este archivo como "config.h" en esta misma carpeta
// y cambia los valores. El config.h real NO se sube al repositorio
// (está en .gitignore) porque lleva la clave del WiFi y el token del nodo.
#pragma once

// ---------------------------------------------------------------------------
// WiFi (solo redes de 2,4 GHz y sin portal de inicio de sesión)
// ---------------------------------------------------------------------------
#define WIFI_SSID "nombre_de_tu_wifi"
#define WIFI_PASS "clave_de_tu_wifi"

// ---------------------------------------------------------------------------
// API del equipo central
// ---------------------------------------------------------------------------
// En la casa: la IP de tu PC (mírala con "ipconfig") y el puerto 8080.
// En el servidor: "https://huerto.mjvirtual.cl/api/lecturas"
#define API_URL "http://192.168.1.50:8080/api/lecturas"

// Token del nodo. Se genera con:  python -m web.nodos crear cama-a
#define API_TOKEN "pega_aqui_el_token"

// Solo para https: certificado raíz (CA) con que el ESP32 verifica al servidor.
//   - Servidor mjvirtual (certbot / Let's Encrypt):  CA_LETS_ENCRYPT  (ca_letsencrypt.h)
//   - En la casa por http: no se usa (déjalo en nullptr).
// Con nullptr y https la conexión va cifrada pero SIN verificar el servidor
// (sirve para probar, no para dejarlo así).
#define API_CA_CERT nullptr

// Identificador de la cama que mide este nodo (igual que en web.nodos)
#define NODO_ID "cama-a"

// ---------------------------------------------------------------------------
// Hora
// ---------------------------------------------------------------------------
#define NTP_SERVER "pool.ntp.org"
// Hora de Chile continental (America/Santiago) en formato POSIX.
// Solo se usa para el reloj de la pantalla: medido_en siempre va en UTC.
#define ZONA_HORARIA "<-04>4<-03>,M9.1.6/24,M4.1.6/24"

// ---------------------------------------------------------------------------
// Lectura
// ---------------------------------------------------------------------------
// Cada cuánto se toma, guarda y envía una lectura (milisegundos). 300000 = 5 min.
// La sonda de suelo se enciende SOLO en ese momento (~200 ms): lecturas más
// espaciadas = menos tiempo con corriente = la sonda dura más.
#define INTERVALO_MS 300000
// Cada cuánto se refresca la pantalla con el aire y la luz (mínimo 2000: DHT11).
// El suelo en pantalla se actualiza solo en cada lectura (cada INTERVALO_MS).
#define REFRESCO_PANTALLA_MS 2500
// Las dos pantallas de la OLED (aire / suelo y luz) se alternan cada:
#define PANTALLA_ALTERNAR_MS 5000

// Rango ideal de humedad del suelo para el aviso de la pantalla y el LED.
// (Las alertas "oficiales" las calcula el equipo central con el rango de la cama.)
#define SUELO_MIN 30
#define SUELO_MAX 70

// ---------------------------------------------------------------------------
// Pines (montaje verificado: NO cambiar sin revisar el cableado)
// ---------------------------------------------------------------------------
#define PIN_DHT 4      // DHT11 (KY-015), pin S
#define PIN_SUELO 34   // Sonda de suelo, cable azul (señal A) -> S de P34. Solo entrada, ADC1 (sirve con WiFi)
#define PIN_LUZ 35     // Fotorresistencia KY-018, pin S -> S de P35. Solo entrada, ADC1
#define PIN_LED 2      // LED azul integrado del ESP32
#define PIN_SDA 21     // OLED SSD1306
#define PIN_SCL 22
#define DIRECCION_OLED 0x3C   // si la pantalla queda negra, prueba 0x3D

// ---------------------------------------------------------------------------
// Sonda de humedad del suelo
// ---------------------------------------------------------------------------
// Tipo de sonda:
//   RESISTIVO  = la corriente pasa por la tierra entre dos electrodos
//                expuestos: DFRobot Moisture Sensor V2, YL-69 y también la
//                sonda de varillas de acero inoxidable con módulo HD-38
//                («resistente a la corrosión»: se corroe más lento, pero se
//                corroe). Se corroen si quedan alimentadas: SUELO_ALIM_GPIO 25.
//   CAPACITIVO = electrodos aislados bajo barniz, sin corriente por la tierra
//                (Capacitive Soil Moisture v1.2/v2.0). No se corroe: VCC fijo
//                en el pin V y SUELO_ALIM_GPIO -1. Ojo: las v1.2 con chip
//                NE555 no funcionan a 3,3 V; solo las que traen TLC555.
// El sentido (más agua = más o menos mV) lo detecta la calibración: la YL-69
// y el módulo HD-38 dan MENOS mV con agua; la DFRobot V2 da MÁS (medido:
// seco 142 mV, mojado 1408 mV).
#define SUELO_TIPO RESISTIVO

// Identificador del sensor que se envía en cada lectura ("suelo_sensor").
// Máximo 16 caracteres. Cámbialo SIEMPRE que cambies la sonda: el central
// usa la calibración de ese sensor. Los de este proyecto:
//   "yl69_lm393"      YL-69 + LM393 (retirada por corrosión, 30-11-2026)
//   "dfrobot_v2"      DFRobot Moisture Sensor V2 (instalada el 30-11-2026)
//   "hd38_inox"       varillas de acero inoxidable + módulo HD-38 (pedida)
//   "capacitivo_v12"  capacitiva v1.2 (recomendada para el piloto)
#define SUELO_SENSOR_ID "dfrobot_v2"

// Alimentación de la sonda:
//   25 = el ESP32 la enciende solo mientras mide (resistivas). Cable rojo
//        (VCC) en el pin S de la fila P25 o, si el pin no alcanza a dar la
//        corriente, a través de un transistor (README, sección 5.3).
//   -1 = VCC fijo a 3,3 V en el pin V (obligatorio con CAPACITIVO). Con una
//        RESISTIVO el nodo avisa al arrancar (Serial y OLED): se corroerá.
#define SUELO_ALIM_GPIO 25
// Tiempo de estabilización tras encender la sonda, antes de medir (ms)
#define SUELO_T_ESTAB_MS 200

// ---------------------------------------------------------------------------
// Calibración de la sonda de suelo (en milivolts, medir con el modo CAL)
// -1 = sin calibrar: el % se envía como null y la pantalla muestra «Calibrar»
// (nunca un porcentaje inventado). Sirve en los dos sentidos.
// ¡Cada sonda tiene su propia calibración! Al cambiarla, vuelve a -1 y calibra.
// ---------------------------------------------------------------------------
#define SUELO_MV_SECO -1       // sonda al aire, limpia y seca (0 %)
#define SUELO_MV_MOJADO -1     // sonda en agua hasta la línea de los electrodos (100 %)

// Muestras que se promedian en cada lectura del suelo
#define MUESTRAS_SUELO 10
// Bajo este voltaje la lectura se considera falla (cable azul suelto o sin VCC)
#define SUELO_MV_MIN_VALIDO 50

// ---------------------------------------------------------------------------
// Luz: fotorresistencia KY-018 (LDR). Mide luz RELATIVA (0–100 %), no lux.
// Calibrar con CAL -> LUZ -> OSCURO (tapada) y SOL (a pleno sol). El sentido
// (más luz = más o menos mV) depende del divisor del módulo: lo detecta la
// calibración. -1 = sin calibrar: el % va null y la OLED dice «Calibrar luz».
// ---------------------------------------------------------------------------
#define LUZ_SENSOR_ID "ky018_ldr"
#define LUZ_MV_OSCURO -1
#define LUZ_MV_SOL -1
#define MUESTRAS_LUZ 10

// ---------------------------------------------------------------------------
// Sistema
// ---------------------------------------------------------------------------
// Lecturas que caben en la memoria flash si no hay red (720 = 60 h a 5 min)
#define BUFFER_MAX_LECTURAS 720
// Si el programa se cuelga más de este tiempo, el ESP32 se reinicia solo
#define WATCHDOG_S 30
