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
// (Una sonda RESISTIVA se enciende SOLO en ese momento; la capacitiva va
// siempre alimentada y no se desgasta.)
#define INTERVALO_MS 300000
// Cada cuánto se refresca la pantalla con el aire, el suelo y la luz (mínimo
// 2000: DHT11). Con una sonda resistiva el suelo se actualiza solo en cada lectura.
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
#define PIN_SUELO 34   // Capacitiva v1.2: amarillo (AOUT) -> S de P34; rojo -> V; negro -> G. ADC1 (sirve con WiFi)
#define PIN_LUZ 35     // Solo con LUZ_SENSOR LUZ_KY018. En el montaje v3 queda LIBRE y sin conectar
#define PIN_LED 2      // LED azul integrado del ESP32
#define PIN_SDA 21     // Bus I2C compartido: OLED SSD1306 (0x3C) y BH1750 (0x23)
#define PIN_SCL 22
#define DIRECCION_OLED 0x3C   // si la pantalla queda negra, prueba 0x3D

// ---------------------------------------------------------------------------
// Sonda de humedad del suelo
// ---------------------------------------------------------------------------
// Tipo de sonda:
//   CAPACITIVO = electrodos aislados bajo barniz, sin corriente por la tierra
//                (Capacitive Soil Moisture v1.2). No se corroe: VCC fijo a
//                3,3 V en el pin V y SUELO_ALIM_GPIO -1. Más agua = MENOS mV.
//                Ojo: algunas v1.2 traen un NE555 que no oscila bien a 3,3 V
//                (las con TLC555 sí): CAL lo detecta (README, sección 5).
//   RESISTIVO  = la corriente pasa por la tierra entre dos electrodos
//                expuestos (DFRobot V2, YL-69, varillas inox + HD-38). Se
//                corroen si quedan alimentadas: SUELO_ALIM_GPIO 25.
// El sentido (más agua = más o menos mV) lo detecta la calibración.
#define SUELO_TIPO CAPACITIVO

// Identificador del sensor que se envía en cada lectura ("suelo_sensor").
// Máximo 16 caracteres. Cámbialo SIEMPRE que cambies la sonda: el central
// usa la calibración de ese sensor. Los de este proyecto:
//   "yl69_lm393"      YL-69 + LM393 (retirada por corrosión, 30-11-2026)
//   "dfrobot_v2"      DFRobot Moisture Sensor V2 (retirada al llegar la capacitiva)
//   "capacitivo_v12"  capacitiva v1.2 (montaje v3, 02-12-2026)
#define SUELO_SENSOR_ID "capacitivo_v12"

// Alimentación de la sonda:
//   -1 = VCC fijo a 3,3 V en el pin V (obligatorio con CAPACITIVO).
//   25 = solo resistivas: el ESP32 la enciende solo mientras mide (directo o
//        con un transistor, README). En el montaje v3 el GPIO 25 queda libre.
#define SUELO_ALIM_GPIO -1
// Tiempo de estabilización tras encender la sonda, antes de medir (ms)
#define SUELO_T_ESTAB_MS 200   // solo resistivas alimentadas por GPIO
// Capacitiva: espera tras el arranque antes de la primera lectura (1–2 s)
#define SUELO_T_ARRANQUE_MS 1500

// ---------------------------------------------------------------------------
// Calibración de la sonda de suelo (en milivolts, medir con el modo CAL)
// -1 = sin calibrar: el % se envía como null y la pantalla muestra «Calibrar»
// (nunca un porcentaje inventado). Sirve en los dos sentidos.
// ¡Cada sonda tiene su propia calibración! Al cambiarla, vuelve a -1 y calibra.
// ---------------------------------------------------------------------------
// Capacitiva: SECO (al aire) da MÁS mV que MOJADO (en agua).
#define SUELO_MV_SECO -1       // sonda al aire, limpia y seca (0 %)
#define SUELO_MV_MOJADO -1     // sonda en agua hasta la línea blanca, sin mojar la electrónica (100 %)

// Muestras que se promedian en cada lectura del suelo
#define MUESTRAS_SUELO 10
// Bajo este voltaje la lectura se considera falla (cable de señal suelto o sin VCC)
#define SUELO_MV_MIN_VALIDO 50

// ---------------------------------------------------------------------------
// Luz
// ---------------------------------------------------------------------------
// Sensor de luz:
//   LUZ_BH1750  = BH1750 (GY-302) por I2C, en el bus de la OLED. Mide lux
//                 absolutos. ADDR sin conectar = 0x23.
//   LUZ_KY018   = fotorresistencia KY-018 en PIN_LUZ: luz relativa 0–100 %
//                 (calibrar con CAL -> LUZ -> OSCURO / SOL).
//   LUZ_NINGUNO = sin sensor (lux y luz_pct van null).
#define LUZ_SENSOR LUZ_BH1750
#define LUZ_SENSOR_ID "bh1750"     // "ky018_ldr" con la KY-018 (máx. 16 caracteres)

// BH1750: dirección I2C y tiempo de medición (MTreg, 31 a 254). Con el de
// fábrica (69) el tope es ~54 600 lux y el sol directo lo satura; con 31 el
// tope sube a ~121 500 lux (resolución ~1,9 lux, ~55 ms por medición).
#define BH1750_DIRECCION 0x23
#define BH1750_MTREG 31
// Corrección por el acrílico de la ventana de la tapa (lux enviados = lux
// medidos × factor). Se mide con CAL -> LUZ -> SIN_TAPA y CON_TAPA.
#define LUZ_FACTOR_VENTANA 1.0

// Solo KY-018: calibración en mV (-1 = sin calibrar)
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
