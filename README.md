# Huerto Inteligente

Un ESP32 mide la temperatura y la humedad del aire y la humedad del suelo de una
cama del huerto. Muestra los datos en una pantallita OLED y los envía a un equipo
central, que los guarda, avisa si algo anda mal y los muestra en un tablero web.

```
ESP32 ──WiFi──> HTTP POST con JSON ──> API Flask (web) ──> base de datos MariaDB
                                            │
                                            └─ aviso ─> procesador (alertas y color de cada cama)
```

- El ESP32 **nunca** se conecta directo a la base de datos.
- La pantalla OLED funciona siempre, haya o no red.
- Si se corta el WiFi, las lecturas quedan guardadas en la memoria del ESP32 y se envían en
  orden cuando vuelve la conexión.

| Carpeta | Qué hay |
| --- | --- |
| `firmware/nodo/` | Programa del ESP32 (Arduino IDE o arduino-cli) |
| `central/` | Equipo central: base de datos, API, procesador y tablero (Docker) |
| `tools/` | Simuladores para probar sin la placa |
| `docs/` | Instrucciones del proyecto |

---

## 1. El montaje (no cambiar los cables)

La placa ESP32 va montada sobre una placa base morada. Cada pin de la placa base tiene tres
patitas en fila: **S** (señal), **V** (3,3 V) y **G** (tierra). El puente de voltaje está en 3.3V.

| Qué mide | Módulo | Cable del módulo | Va a la placa base |
| --- | --- | --- | --- |
| Temperatura y humedad del aire | DHT11 (KY-015, 3 patitas) | S | S del **GPIO 4** |
| | | + | V del GPIO 4 |
| | | − | G del GPIO 4 |
| Humedad del suelo | DFRobot Moisture Sensor V2 (cable Gravity de 3 colores) | Azul (señal A) | S de la fila P34 → **GPIO 34** |
| | | Rojo (VCC) | **Hoy (temporal):** un pin V → 3,3 V fijos (`SUELO_ALIM_GPIO -1`). Con el GPIO 25 directo la DFRobot no encendía (sección 5.3) |
| | | Negro (GND) | G |
| Luz | Fotorresistencia KY-018 | S | S de la fila P35 → **GPIO 35** (hoy dañada: da 0 V) |
| Pantalla | OLED SSD1306 128×64 | SDA | **GPIO 21** |
| | | SCL | **GPIO 22** |
| | | VCC / GND | V / G |

- **USB:** usa el USB-C **del módulo ESP32** para programar. El USB-C «USB5V» de la placa morada
  solo da energía.
- **Puerto:** en este PC la placa aparece como **COM5**. COM3 y COM4 son Bluetooth: no los uses.
- **LED azul integrado (GPIO 2):**
  - parpadeo lento = sin conexión con el equipo central;
  - fijo = suelo fuera del rango ideal;
  - apagado = todo bien.

Límites de los sensores:

- **DHT11:** mide de 0 a 50 °C (±2 °C) y no mide bajo cero. Si marca 0 °C, puede estar
  más frío.
- **Sonda DFRobot V2:** es resistiva (electrodos dorados). Con corriente continua sus electrodos
  se corroen, como le pasó a la YL-69 que se usaba antes
  ([docs/hallazgo_corrosion_y_voltaje.md](docs/hallazgo_corrosion_y_voltaje.md)). Lo correcto es que el ESP32
  la encienda unos 200 ms en cada lectura (cada 5 min) con `SUELO_ALIM_GPIO 25`, y la deje apagada
  el resto del tiempo, también al arrancar o después de un reinicio. **Desde el 30-11-2026 (~17:15)
  va alimentada fija** porque el GPIO 25 directo no la encendía: es una medida **temporal** hasta
  armar el transistor (5.3) o instalar la sonda inoxidable (5.5). Mientras tanto, el nodo avisa al
  arrancar (Monitor Serie y OLED: «Sensor resistivo alimentado fijo: se corroerá»).
- **Corriente del GPIO 25:** una salida del ESP32 entrega con seguridad unos 20 mA y la sonda puede
  pedir más (DFRobot indica hasta ~35 mA, probablemente a 5 V). El firmware pone el pin en su
  capacidad máxima de salida. Si la sonda no alcanza a encenderse bien, ver la sección 5.3.

### Hardware del prototipo y del piloto

| | Prototipo 1 (hasta el 30-11-2026) | Temporal (hoy, Cama A) | Piloto (previsto) |
| --- | --- | --- | --- |
| Humedad del suelo | YL-69 + LM393, VCC fijo: **retirada por corrosión** | DFRobot Moisture Sensor V2, resistiva, **VCC fijo** (se corroerá). Pedida: sonda de varillas de **acero inoxidable** + módulo HD-38 (resistiva, se corroe más lento), encendida solo al medir | Sonda **capacitiva** (electrodos aislados, no se corroe), con VCC fijo; o una sonda **industrial** 4-20 mA o RS485 (Modbus) si el piloto necesita más precisión y durabilidad |
| Temperatura y humedad del aire | DHT11 (0 a 50 °C, ±2 °C) | DHT11 | Un sensor que mida bajo 0 °C (para avisar de heladas), por ejemplo BME280 o SHT31 |
| Luz | Sin sensor | KY-018 (luz relativa); hoy dañada | BH1750 (lux, HU-04) |
| Placa | ESP32 en placa base con pines S/V/G | ídem, puente en 3.3V | ESP32 en caja con protector solar ([hardware/3d/](hardware/3d/)), alimentación estable |

El firmware ya está preparado para cualquiera de estas sondas analógicas: solo se cambia `config.h`
(`SUELO_TIPO`, `SUELO_ALIM_GPIO`, `SUELO_SENSOR_ID`, calibración en `-1`) y se calibra de nuevo
(secciones 5.4 y 5.5). Una sonda 4-20 mA o RS485 necesita otro circuito de entrada y otro código:
no está implementada.

---

## 2. Equipo central en Windows

Necesitas **Docker Desktop** abierto (la ballena en la barra de tareas). En una terminal de Git Bash:

```bash
cd central
cp .env.example .env              # y cambia TODOS los "cambia_esto"
./mosquitto/usuarios.sh servicios # usuarios internos de MQTT
docker compose up -d --build
docker compose exec web python -m comun.migrar          # pone la base al día
docker compose exec web python -m web.nodos crear cama-a
```

El último comando muestra **una sola vez** una línea como esta:

```
#define API_TOKEN "xY3...."
```

Cópiala en `firmware/nodo/config.h`. El token no se guarda en ningún lado. Si lo pierdes, genera
uno nuevo con `python -m web.nodos crear cama-a --regenerar`.

- **Tablero:** http://localhost:8080
- **Configuración de las camas:** http://localhost:8080/configuracion (pide el `PIN_DOCENTE` del `.env`)

---

## 3. La red, paso a paso

### 3.1 La IP de tu PC

1. Abre **PowerShell** y escribe `ipconfig`.
2. Busca el adaptador con el que tu PC está conectado a la red de la casa («Ethernet» si va por
   cable, «Wi-Fi» si va inalámbrico). Ignora los que dicen «vEthernet», «VirtualBox» o «WSL».
3. Copia su «Dirección IPv4», por ejemplo `192.168.0.139`.
4. En `firmware/nodo/config.h`:

   ```c
   #define API_URL "http://192.168.0.139:8080/api/lecturas"
   ```

Si la IP del PC cambia (pasa al reiniciar el router), hay que cambiarla aquí y volver a subir el
programa. Para evitarlo, en el router puedes «reservar» la IP del PC (DHCP estático).

### 3.2 Abrir el puerto 8080 en el Firewall, solo en la red privada

1. **Marca tu red como privada.** Ve a *Configuración → Red e Internet → Ethernet* (o *Wi-Fi*)
   → tu red, y en «Tipo de perfil de red» elige **Privada**. Una red «Pública» bloquea las
   conexiones que vienen de otros equipos, y así debe quedar en redes de cafés o del colegio.
2. Abre PowerShell **como administrador** (clic derecho → «Ejecutar como administrador») y
   escribe:

   ```powershell
   New-NetFirewallRule -DisplayName "Huerto API 8080" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private
   ```

3. Para comprobarlo, desde un celular conectado al mismo WiFi abre `http://192.168.0.139:8080`.
   Debe aparecer el tablero.

Para deshacerlo: `Remove-NetFirewallRule -DisplayName "Huerto API 8080"`.

### 3.3 Dos cosas importantes

- **El ESP32 solo se conecta a WiFi de 2,4 GHz.** Muchos routers tienen dos redes, por ejemplo
  «MiCasa» y «MiCasa-5G»: usa la que no dice 5G. El PC y el ESP32 deben estar en la **misma red**.
  El PC puede ir por cable al mismo router.
- **Las redes con portal de inicio de sesión no sirven.** Son las que te muestran una página para
  aceptar condiciones o poner usuario y clave, típicas en colegios, hoteles y cafés. El ESP32 no
  puede completar ese paso. En ese caso usa la zona WiFi (hotspot) de un celular a 2,4 GHz.

---

## 4. Subir el programa al ESP32

1. Copia `firmware/nodo/config.example.h` como `firmware/nodo/config.h` y completa:
   - `WIFI_SSID` y `WIFI_PASS`;
   - `API_URL`;
   - `API_TOKEN`;
   - la sonda de suelo: `SUELO_TIPO`, `SUELO_SENSOR` y `SUELO_ALIM_GPIO` (sección 1);
   - `SUELO_MV_SECO` y `SUELO_MV_MOJADO` (déjalos en `-1` hasta calibrar: sección 5).
2. **Cierra el Monitor Serie del Arduino IDE.** Si está abierto, la subida falla porque el puerto
   está ocupado.

**Con el Arduino IDE:** abre `firmware/nodo/nodo.ino`, elige la placa **ESP32 Dev Module** y el
puerto **COM5**, y presiona *Subir*.

**Con la terminal (PowerShell):** usa el arduino-cli que viene dentro del Arduino IDE, con el mismo
core y las mismas librerías:

```powershell
$cli = "C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
& $cli compile --fqbn esp32:esp32:esp32 firmware\nodo
& $cli upload  --fqbn esp32:esp32:esp32 -p COM5 firmware\nodo
```

Si se queda en `Connecting.....`, mantén apretado el botón **Boot** del ESP32 hasta que empiece a
escribir.

Librerías (Herramientas → Administrar bibliotecas): «DHT sensor library», «Adafruit Unified Sensor»,
«Adafruit SSD1306», «Adafruit GFX» y «ArduinoJson».

### Lo que debes ver en el Monitor Serie (115200 baudios, «Nueva línea»)

```
[WiFi] Conectado. IP 192.168.0.57, señal -58 dBm
[Lectura] {"nodo_id":"cama-a","seq":12,"medido_en":"2026-11-27T18:00:00Z","temp":23,...,"suelo_sensor":"dfrobot_v2"}
[API] seq=12 -> HTTP 201 guardada
```

Comandos que puedes escribir en el Monitor Serie:

- `ESTADO`: muestra la red, el buffer y el último código HTTP.
- `LEER`: mide en ese momento.
- `CAL`: entra al modo calibración (ahí también están `DIAG` y `VCC`, sección 5).

En la línea de arriba de la OLED aparece el estado de la red:

- `WiFi OK`
- `Sin WiFi`
- `Error API`
- `Pend: N`: cantidad de lecturas esperando para enviarse.

---

## 5. Calibrar la sonda de suelo (modo CAL)

Cada sonda tiene su propia calibración: **cada vez que cambies la sonda, vuelve a calibrar.**
La sonda entrega milivolts (mV) en el GPIO 34: **más agua = menos mV** (en la resistiva y en la
capacitiva).

Mientras `SUELO_MV_MOJADO` sea `-1` (sin calibrar), el % se envía como `null` y la OLED muestra
**«Calibrar»** en la fila del suelo. Nunca muestra 100 % por falta de calibración.

### 5.1 Paso a paso

1. Conecta la placa al PC por el USB-C del módulo ESP32, abre el Monitor Serie (115200 baudios,
   «Nueva línea») y escribe `CAL` + Enter. Los mV aparecen cada segundo, también en la OLED.
2. **Seco:** saca la sonda de la tierra, límpiala con un paño y déjala **al aire**, seca y sin
   tocar los electrodos. Espera que el número se estabilice (unos 10 s) y escribe `SECO`.
3. **Mojado:** mete la sonda en un **vaso con agua** hasta la línea de los electrodos, **sin mojar
   la electrónica** (la parte con componentes y el conector). Espera que se estabilice y escribe
   `MOJADO`.
4. El monitor imprime dos líneas como estas. Cópialas en `firmware/nodo/config.h`:

   ```c
   #define SUELO_MV_SECO 2950
   #define SUELO_MV_MOJADO 1180
   ```

   Si avisa que seco y mojado están a menos de 300 mV, revisa la sonda y el voltaje (5.3).
5. **Opcional, como referencia:** entierra la sonda en tierra **recién regada** del mismo macetero
   y anota los mV que muestra `CAL` (sin escribir `MOJADO`). Después, en tierra **seca** del mismo
   macetero. Esos valores deberían quedar entre el seco y el mojado del vaso; sirven para saber
   qué % marca la tierra real.
6. Escribe `FIN`, cierra el Monitor Serie y vuelve a subir el programa (sección 4).
7. Copia los mismos dos valores en la web (`/configuracion` → «Calibración de la sonda de suelo»),
   para que el equipo central calcule el mismo % (siguiente apartado).

### 5.2 Calibrar desde la web, sin conectar la placa

Como el nodo envía siempre los mV, el equipo central puede calcular el % por su cuenta. En
`/configuracion`, cada cama tiene el recuadro **«Calibración de la sonda de suelo»**:

- escribe los mV de «seco» y «mojado», o usa **«Usar la lectura actual como mojado/seco»** (promedia
  las lecturas de los últimos minutos). Para el «mojado», deja la sonda en la tierra de la cama
  saturada unos 5 minutos antes de apretar el botón;
- con **«Aplicar también a las lecturas ya guardadas»** marcado, se recalculan el historial, los
  gráficos, los agregados, los riegos y la tendencia;
- **«Quitar calibración»** deja el % vacío hasta volver a calibrar.

La calibración de la web es **de la sonda instalada hoy** (tabla `historial_sensores`): solo
recalcula las lecturas de esa sonda. Las de una sonda anterior conservan la calibración de su
período, y las de la YL-69 corroída quedan marcadas `sensor_degradado`: se guardan, pero no cuentan
para el estado, los avisos, los gráficos ni la tendencia.

La calibración de la web solo cambia lo que se guarda y se muestra en el sitio. La OLED y el LED
del nodo siguen usando `SUELO_MV_SECO` y `SUELO_MV_MOJADO` de `config.h`: para que coincidan, copia
los mismos valores en `config.h` y vuelve a subir el programa cuando puedas.

### 5.3 Diagnóstico del voltaje de la sonda

Una salida del ESP32 entrega con seguridad unos 20 mA y la DFRobot V2 puede pedir más. Si el GPIO 25
no alcanza, el voltaje de la sonda baja y sus mV quedan más bajos o inestables. Para revisarlo:

1. **Con el firmware (sin multímetro):** en el modo `CAL`, escribe `DIAG` con la sonda **al aire** y
   otra vez con la sonda **en agua**. Muestra los mV a los 10, 50, 100, 200, 500 y 1000 ms de
   encenderla. Si a los 200 ms todavía cambian mucho respecto de los 500 ms, sube
   `SUELO_T_ESTAB_MS` en `config.h`.
2. **Con multímetro:**
   1. Pon el multímetro en voltaje continuo (V⎓, escala de 20 V).
   2. En el modo `CAL`, escribe `VCC`: la sonda queda **encendida 10 segundos** (se apaga sola).
   3. Toca con la punta **roja** el cable **rojo** de la sonda (o el pin S de la fila P25) y con la
      punta **negra** el cable **negro** (o un pin G).
   4. Mide con la sonda **al aire** y repite con la sonda **en agua** (ahí consume más).
   - **3,0 V o más:** el GPIO alcanza. No hay que cambiar nada.
   - **Menos de ~3,0 V:** el pin no entrega la corriente que pide la sonda. Hay que encenderla con un
     transistor (circuito alternativo, más abajo).
3. **Comparar con alimentación fija (opcional):** anota los mV de `DIAG` al aire y en agua. Si
   quieres comparar, puedes pasar el cable rojo **un momento** al pin **V** de la fila P25 (3,3 V
   fijos), repetir `DIAG` y volver a dejarlo en **S**. Si con VCC fijo los mV son bastante distintos
   (más de ~100 mV), el GPIO se está quedando corto. **No lo dejes en V:** así la sonda se corroe.

#### Circuito con transistor (documentado, aún sin armar)

Si el GPIO no alcanza (le pasó a la DFRobot V2 el 30-11-2026), el ESP32 puede encender la sonda a
través de un transistor. Se conmuta el **negativo** (GND) de la sonda, así el firmware no cambia:
`SUELO_ALIM_GPIO 25`, HIGH = encendida. Sirve un **BC547** o un **2N2222** (NPN), con las mismas
resistencias; el dibujo dice 2N2222 pero el BC547 va en el mismo lugar. Ojo: las patitas del BC547
(mirando la cara plana, de izquierda a derecha) son **C, B, E**; las del 2N2222 en cápsula TO-92
son **E, B, C**. Revisa la hoja de datos del que tengas antes de soldar.

```
            3,3 V (pin V) ─────────────── cable ROJO de la sonda
                                          cable AZUL  ─── S de P34 (GPIO 34)
                                          cable NEGRO ─┐
                                                       │ colector (C)
  GPIO 25 (S de P25) ── R 1 kΩ ──┬──── base (B)   2N2222 (NPN)
                                 │                     │ emisor (E)
                              R 10 kΩ                  │
                                 │                     │
  G (tierra) ────────────────────┴─────────────────────┘
```

- **2N2222 (NPN):** 1 kΩ entre el GPIO 25 y la base (unos 2,6 mA de base, de sobra para 35 mA), y
  10 kΩ de base a tierra, para que la sonda quede apagada mientras el ESP32 arranca. Entre colector
  y emisor caen unos 0,1–0,2 V: los mV medidos se corren un poco, pero la calibración lo absorbe
  (hay que **calibrar de nuevo** después del cambio).
- **MOSFET de nivel lógico (canal N), ej. AO3400 o IRLZ44N:** mismo lugar que el 2N2222. Gate al
  GPIO 25 con una resistencia de 100 Ω, 100 kΩ de gate a tierra, source a tierra y drain al cable
  negro de la sonda. Casi no tiene caída de voltaje. Debe ser «logic level» (que conduzca bien con
  3,3 V en el gate).
- En los dos casos el cable rojo pasa al pin **V** (3,3 V fijo) y el negro al transistor. **Es un
  cambio de cableado: hazlo solo si el diagnóstico lo pide**, y vuelve a calibrar después.

### 5.4 Cambio de sonda: registrarlo en el equipo central

El equipo central guarda qué sonda midió cada lectura (tabla `historial_sensores`) y calcula el %
con la calibración de **esa** sonda. Al cambiar la sonda:

1. En `config.h`, cambia `SUELO_SENSOR_ID` (y `SUELO_TIPO` / `SUELO_ALIM_GPIO` si corresponde) y deja
   `SUELO_MV_SECO` y `SUELO_MV_MOJADO` en `-1`. Sube el programa.
2. En el servidor (desde `central/`), registra el cambio con la hora en que la cambiaste (hora de
   Chile). Agrega `--degradado` si la sonda que sale estaba dañada:

   ```bash
   docker compose exec web python -m comun.sensores cambiar cama-a hd38_inox "2026-12-15 09:00" \
       --alimentacion "GPIO 25 (solo al medir)" --nota "Varillas de acero inoxidable + HD-38"
   docker compose exec web python -m comun.sensores listar cama-a
   ```

3. Si la fecha quedó mal: `python -m comun.sensores corregir-cambio cama-a "2026-12-15 09:20"`.
4. Calibra (5.1 y 5.2) y recalcula la capa de análisis de esos días:
   `python -m comun.analitica.recalcular --desde 2026-12-15 --hasta 2026-12-15`.

Si el nodo envía un `suelo_sensor` distinto del registrado, el % queda vacío (no se usa la
calibración de otra sonda) y aparece una incidencia en `/configuracion`.

### 5.5 Pasar a la sonda de acero inoxidable (HD-38) o a una capacitiva

La sonda pedida («Sensor Humedad Suelo Sonda 120 cm Resistente a la Corrosión») tiene dos varillas
de **acero inoxidable**, un cable de 120 cm y un módulo **HD-38** (comparador LM393, potenciómetro
azul, salidas AO y DO). Es **resistiva**: la corriente pasa por la tierra igual que en la YL-69.
El acero inoxidable se corroe mucho más lento que el cobre de las otras sondas, pero **igual hay
que encenderla solo al medir**. Más agua = **menos** mV (como la YL-69).

1. **Probarla primero en el banco** (Arduino Leonardo,
   [docs/banco_de_pruebas_leonardo.md](docs/banco_de_pruebas_leonardo.md)): al aire, en tierra seca y
   en agua. Así se descarta una sonda defectuosa antes de tocar el nodo.
2. **Desconectar la DFRobot V2** (y el transistor, si se armó). Guardarla seca y limpia.
3. **Conectar el módulo HD-38** con el puente de la placa base en **3.3V**:
   - **AO** (salida analógica) → **S de P34** (GPIO 34). La salida **DO** no se usa.
   - **VCC** → **S de P25** (GPIO 25, encendida solo al medir). Si `CAL` → `PINES` avisa que la
     señal no cambia al encender, usar el transistor de la sección 5.3.
   - **GND** → **G**.
   - Las varillas van al módulo por su conector de 2 pines (no tiene polaridad).
4. **Cambiar `config.h`:**

   ```c
   #define SUELO_TIPO RESISTIVO
   #define SUELO_SENSOR_ID "hd38_inox"
   #define SUELO_ALIM_GPIO 25
   #define SUELO_MV_SECO -1
   #define SUELO_MV_MOJADO -1
   ```

   Subir el programa. Con `SUELO_ALIM_GPIO 25` desaparece el aviso «se corroerá» del arranque.
5. **Calibrar con `CAL`** (5.1): `SECO` con las varillas al aire, limpias y secas; `MOJADO` en agua
   hasta la marca de inserción. Si se puede, anotar además los mV en tierra **seca** y **recién
   regada** de la cama: sirven para ajustar la calibración en la web (5.2).
6. **Registrar el cambio** en `historial_sensores` (5.4), con la hora de Chile en que se cambió y
   `--alimentacion "GPIO 25 (solo al medir)"`.

**Capacitiva (piloto):** los mismos pasos, con `SUELO_TIPO CAPACITIVO`, `SUELO_ALIM_GPIO -1` (rojo →
**V**, negro → **G**, señal → **S de P34**) y `SUELO_SENSOR_ID "capacitivo_v12"`. Entrega entre ~1 V
(en agua) y ~3 V (al aire): cabe en el rango del ADC con `ADC_11db` (hasta ~3,1 V). Antes de
conectarla, mira el chip: las v1.2 con **NE555** no funcionan a 3,3 V; solo las que traen
**TLC555**.

---

## 6. Comprobar que las lecturas llegan

### Sin la placa: simulador del ESP32

```bash
python tools/simular_esp32_http.py --token EL_TOKEN_DEL_NODO
```

Prueba una lectura normal, un duplicado, una lectura atrasada, un valor imposible, un token malo y
un JSON roto. Cada prueba debe decir `OK`. **Ojo:** las lecturas de prueba quedan en la base, así
que úsalo antes de dejar el huerto funcionando.

### En la base de datos

```bash
cd central
docker compose exec mariadb sh -c 'mariadb -u"$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE"'
```

Las últimas 10 lecturas de la cama A:

```sql
SELECT l.seq, l.medido_en, l.recibido_en, l.temp, l.hum_aire,
       l.suelo_prom AS suelo_pct, l.suelo_mv, l.valida, l.motivo_invalida
  FROM lecturas l JOIN camas c ON c.id = l.cama_id
 WHERE c.nodo_id = 'cama-a'
 ORDER BY l.medido_en DESC
 LIMIT 10;
```

Las horas están en UTC (en Chile son 3 horas menos en verano y 4 en invierno). `medido_en` es
cuándo midió el ESP32 y `recibido_en` es cuándo llegó.

Con la API, sin entrar a la base: http://localhost:8080/api/camas/cama-a/ultima

### Prueba de corte de WiFi (5 minutos)

1. Con el nodo enviando bien, apaga el WiFi del router (o del celular) durante 5 minutos. La OLED
   debe mostrar `Sin WiFi Pend:1`, `Pend:2`, ... y la pantalla debe seguir actualizándose.
2. Vuelve a encender el WiFi. En el Monitor Serie deben aparecer varias líneas `HTTP 201`
   seguidas, y `Pend` vuelve a desaparecer.
3. En la base, comprueba que no falte ni se repita ningún seq:

```sql
SELECT COUNT(*) AS lecturas, COUNT(DISTINCT seq) AS distintas, MIN(seq), MAX(seq),
       MAX(seq) - MIN(seq) + 1 AS esperadas
  FROM lecturas l JOIN camas c ON c.id = l.cama_id
 WHERE c.nodo_id = 'cama-a' AND l.medido_en >= UTC_TIMESTAMP() - INTERVAL 30 MINUTE;
```

`lecturas`, `distintas` y `esperadas` deben ser iguales.

---

## 7. Llevarlo a un servidor en internet (mjvirtual)

La guía completa está en [docs/DESPLIEGUE_MJVIRTUAL.md](docs/DESPLIEGUE_MJVIRTUAL.md): DNS, `.env`
del servidor, nginx + certbot, token y respaldos. En resumen:

- En el servidor, la app escucha solo en `127.0.0.1:18020`, y nginx la publica por **HTTPS** en
  `https://huerto.mjvirtual.cl`. Por HTTP el token viajaría sin cifrar.
- En `config.h`:

  ```c
  #define API_URL "https://huerto.mjvirtual.cl/api/lecturas"
  #define API_TOKEN "token creado EN EL SERVIDOR"
  #define API_CA_CERT CA_LETS_ENCRYPT      // certificados raíz de Let's Encrypt (ca_letsencrypt.h)
  ```

- Con `API_CA_CERT nullptr`, la conexión va cifrada pero el ESP32 no comprueba que el servidor sea
  el tuyo. Sirve para probar, no para dejarlo así.

---

## 8. Clima exterior de referencia

El tablero compara cada cama con el clima de la zona (temperatura, humedad, sol y lluvia). Es una
**referencia** de las condiciones actuales, no un pronóstico. Sin internet el huerto funciona igual:
solo falta el bloque del clima. Más detalle en
[docs/CLIMA_REFERENCIA.md](docs/CLIMA_REFERENCIA.md).

**Cambiar de proveedor:** entra a `/configuracion` → «Clima exterior», elige el proveedor, la
latitud y la longitud, aprieta «Probar conexión» y después «Guardar». La tabla de abajo dice si cada
proveedor está «Configurado» o «No configurado» y qué le falta.

| Proveedor | Variables en `central/.env` | Notas |
| --- | --- | --- |
| **Open-Meteo** (por defecto) | ninguna | Gratis y sin clave. Entrega también la humedad del suelo modelada y la ET0. |
| **DMC** (Dirección Meteorológica de Chile) | `DMC_USER_EMAIL`, `DMC_API_TOKEN` | Pide registro en climatologia.meteochile.gob.cl. Usa una estación automática (EMA): escribe su código nacional en la configuración. No entrega datos de suelo ni ET0. **Aún no probado con un token real.** |
| **OpenWeatherMap** | `OPENWEATHER_API_KEY` | Basta la key gratuita (Current Weather). No entrega radiación, suelo ni ET0. |

Valores por defecto (los usa la configuración hasta que el docente los cambie): `CLIMA_PROVEEDOR`,
`CLIMA_LAT`, `CLIMA_LON`, `DMC_ESTACION` y `CLIMA_TTL_MIN` (minutos que se reutiliza el dato,
20 por defecto). Las claves **solo** van en el `.env` del servidor: nunca llegan al navegador ni a
la BD. Después de editar el `.env`: `docker compose up -d` (recrea los servicios con las variables
nuevas).

La primera vez, aplica las migraciones nuevas: `docker compose exec web python -m comun.migrar`.

---

## 9. Datos para análisis y tendencias

El equipo central calcula, a partir de las lecturas (que nunca se modifican):
- marcas de calidad (rango, salto, sensor pegado y hueco);
- resúmenes por hora y por día;
- riegos detectados;
- la tendencia de secado del suelo;
- la tendencia de la temperatura (pendiente de las últimas 3 h: «Subiendo», «Estable» o «Bajando»);
- la temperatura y la luz de hoy frente a los 7 días anteriores **a la misma hora del día**
  («Sobre», «Similar a» o «Bajo lo habitual»). Antes de las 8:00 se compara el día de ayer
  completo. Los umbrales están en `.env` (`TENDENCIA_TEMP_*`, `TENDENCIA_LUZ_DIF_PCT`,
  `TENDENCIA_DIAS_*`).

Todo se puede recalcular sin duplicar:
`docker compose exec web python -m comun.analitica.recalcular --desde AAAA-MM-DD --hasta AAAA-MM-DD`.

| Para… | Usa |
| --- | --- |
| Descargar un CSV | `/configuracion` → «Datos para análisis», o `GET /api/exportar/<conjunto>.csv` con el PIN o con `Authorization: Bearer <EXPORT_TOKEN>` |
| Exportar en CSV y Parquet | `python tools/exportar.py --desde AAAA-MM-DD --hasta AAAA-MM-DD` (fuera de Docker: `DB_HOST=127.0.0.1`) |
| Practicar sin datos reales | `python tools/generar_sinteticos.py` (semilla fija; escribe en `analisis/datos_sinteticos/` y nunca en la BD) |
| Explorar los datos | `pip install -r analisis/requirements.txt` y abrir `analisis/exploratorio.ipynb` |
| Evaluar la predicción (CQ-10 a CQ-13) | `python tools/evaluar_tendencia.py` (escribe el reporte en `reportes/`) |

El significado de cada columna y las limitaciones de los sensores están en
[docs/diccionario_de_datos.md](docs/diccionario_de_datos.md).

---

## 10. Problemas frecuentes

| Problema | Solución |
| --- | --- |
| **El puerto COM no aparece** | Instala el driver «Silicon Labs CP210x». Prueba otro cable: muchos solo cargan y no transmiten datos. Usa el USB-C del módulo ESP32, no el «USB5V» de la placa morada. |
| **«Write timeout» o «Could not open port»** | Elegiste COM3 o COM4 (Bluetooth): usa COM5. O el Monitor Serie está abierto: ciérralo. |
| **Se queda en «Connecting.....»** | Mantén apretado **Boot** durante la subida. |
| **DHT11 «SIN DATO» / OLED muestra `--`** | Revisa que S esté en el GPIO 4 y que + y − no estén invertidos. Espera 2 s después de encender. |
| **Suelo en 0 mV (OLED: `FALLA`)** | El cable azul está suelto o la sonda no tiene VCC: el rojo debe ir al pin **S** de la fila P25 (no al V) y el negro a G. Con `CAL` → `VCC`, mide el voltaje (sección 5.3). |
| **OLED muestra «Calibrar» en el suelo** | La sonda aún no está calibrada (`SUELO_MV_MOJADO -1`): sección 5.1. El % se envía vacío; los mV sí llegan. |
| **Suelo topado en 100 % o los mV bajan días seguidos sin regar** | La sonda resistiva se está corroyendo (le pasó a la YL-69: [docs/hallazgo_corrosion_y_voltaje.md](docs/hallazgo_corrosion_y_voltaje.md)). Revisa que se encienda solo al medir (`SUELO_ALIM_GPIO 25`), mira los electrodos y cámbiala si están oscuros o verdes. |
| **Los mV al aire quedan bajos o cambian mucho** | El GPIO 25 puede no alcanzar a alimentar la sonda. Haz `DIAG` y mide con `VCC` (sección 5.3). |
| **OLED negra** | Revisa SDA → 21, SCL → 22, VCC y GND. Prueba `DIRECCION_OLED 0x3D`. |
| **`Sin WiFi` todo el rato** | La red es de 5 GHz, la clave está mal escrita o la red tiene portal de inicio de sesión (sección 3.3). |
| **`Error API` con `HTTP 401`** | El `API_TOKEN` no coincide. Genera uno nuevo con `web.nodos crear cama-a --regenerar`. |
| **`Error API` con «connection refused» o «timeout»** | Revisa `API_URL` (IP y puerto 8080), que Docker esté corriendo, que la red esté como **Privada** y la regla del firewall (sección 3.2). |
| **`Pend` crece y nunca baja** | El ESP32 aún no tiene hora (NTP): la red no deja salir a internet. Las lecturas esperan y no se pierden. |
