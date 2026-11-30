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
// Cada cuánto se guarda y envía una lectura (milisegundos). 30000 = 30 s.
#define INTERVALO_MS 30000
// Cada cuánto se refresca la pantalla con datos nuevos (mínimo 2000: DHT11)
#define REFRESCO_PANTALLA_MS 2500

// Rango ideal de humedad del suelo para el aviso de la pantalla y el LED.
// (Las alertas "oficiales" las calcula el equipo central con el rango de la cama.)
#define SUELO_MIN 30
#define SUELO_MAX 70

// ---------------------------------------------------------------------------
// Pines (montaje verificado: NO cambiar sin revisar el cableado)
// ---------------------------------------------------------------------------
#define PIN_DHT 4      // DHT11 (KY-015), pin S
#define PIN_SUELO 34   // Sonda de suelo, cable azul (señal A) -> S de P34. Solo entrada, ADC1 (sirve con WiFi)
#define PIN_LED 2      // LED azul integrado del ESP32
#define PIN_SDA 21     // OLED SSD1306
#define PIN_SCL 22
#define DIRECCION_OLED 0x3C   // si la pantalla queda negra, prueba 0x3D

// ---------------------------------------------------------------------------
// Sonda de humedad del suelo
// ---------------------------------------------------------------------------
// Tipo de sonda:
//   RESISTIVO  = electrodos expuestos (DFRobot Moisture Sensor V2, YL-69).
//                Se corroen si quedan alimentados: SIEMPRE con SUELO_ALIM_GPIO.
//   CAPACITIVO = electrodos aislados (Capacitive Soil Moisture v1.2/v2.0).
//                No se corroe: va con VCC fijo en el pin V y SUELO_ALIM_GPIO -1.
// En ambos tipos: más agua = MENOS mV.
#define SUELO_TIPO RESISTIVO

// Identificador del sensor que se envía en cada lectura ("suelo_sensor").
// Máximo 16 caracteres. Ejemplos: "dfrobot_v2", "capacitivo_v1.2".
// Cámbialo SIEMPRE que cambies la sonda: el central usa la calibración de ese sensor.
#define SUELO_SENSOR "dfrobot_v2"

// Alimentación de la sonda:
//   25 = cable rojo (VCC) en el pin S de la fila P25: el ESP32 la enciende
//        solo mientras mide (resistiva).
//   -1 = VCC fijo a 3,3 V en el pin V (obligatorio con CAPACITIVO).
#define SUELO_ALIM_GPIO 25
// Tiempo de estabilización tras encender la sonda, antes de medir (ms)
#define SUELO_T_ESTAB_MS 200

// ---------------------------------------------------------------------------
// Calibración de la sonda de suelo (en milivolts, medir con el modo CAL)
// Más agua = MENOS voltaje. -1 = sin calibrar: el % se envía como null y la
// pantalla muestra «Calibrar» (nunca un porcentaje inventado).
// ¡Cada sonda tiene su propia calibración! Al cambiarla, vuelve a -1 y calibra.
// ---------------------------------------------------------------------------
#define SUELO_MV_SECO -1       // sonda al aire, limpia y seca
#define SUELO_MV_MOJADO -1     // sonda en agua hasta la línea de los electrodos

// Muestras que se promedian en cada lectura del suelo
#define MUESTRAS_SUELO 10
// Bajo este voltaje la lectura se considera falla (cable azul suelto o sin VCC)
#define SUELO_MV_MIN_VALIDO 50

// ---------------------------------------------------------------------------
// Sistema
// ---------------------------------------------------------------------------
// Lecturas que caben en la memoria flash si no hay red (720 = 6 h a 30 s)
#define BUFFER_MAX_LECTURAS 720
// Si el programa se cuelga más de este tiempo, el ESP32 se reinicia solo
#define WATCHDOG_S 30
