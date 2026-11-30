# Estado del despliegue — Huerto Inteligente, prototipo 1

**Actualizado:** 30-11-2026  ·  **Equipo central en uso:** servidor `huerto.mjvirtual.cl`
(VPS Debian)  ·  **Desarrollo:** PC con Windows 11 (Docker Desktop 29.9.3)  ·  **Versión:** `main`
(en el servidor sigue `502664a`, con la migración 008; **falta desplegar** el cambio de sonda y la
migración 009)

> **30-11-2026: se cambió la sonda de suelo de la Cama A.** La YL-69 se corroyó por electrólisis
> ([hallazgo_corrosion_yl69.md](hallazgo_corrosion_yl69.md)) y se reemplazó por una DFRobot
> Moisture Sensor V2 encendida solo al medir. Los pasos pendientes están en
> «[Cambio de sonda: pendiente](#cambio-de-sonda-de-la-cama-a-pendiente-30-11-2026)». La
> [NOTA_LUNES_30-11.md](NOTA_LUNES_30-11.md) quedó superada en los pasos 3 y 4.

> Este archivo no contiene claves. Las credenciales están solo en archivos que no se suben al
> repositorio: `central/.env`, `central/mosquitto/config/passwd` y `firmware/nodo/config.h`.

## Resumen

| Parte | Estado |
| --- | --- |
| Servidor mjvirtual (`huerto.mjvirtual.cl`) | ✅ En marcha con HTTPS, actualizado el 28-11-2026 a `502664a` (calibración en el servidor, formulario por SMTP, historia del prototipo y equipo en la portada) |
| Base de datos (MariaDB 11.4) | ✅ En el servidor, con las migraciones 001 a 008 aplicadas (la 008, el 28-11-2026) |
| API HTTP para el ESP32 | ✅ En marcha; la Cama A recibe lecturas en el servidor (28-11-2026 12:45, seq 2449) |
| Procesador (alertas, estado, agregados, tendencia, clima) | ✅ En marcha en el servidor |
| Página principal, camas y configuración | ✅ Inicio (presentación del proyecto) en https://huerto.mjvirtual.cl, con «Así construimos el primer prototipo» (6 fotos, `#prototipo`) y «Quiénes somos» (`#equipo`), ambas en el menú · camas en `/tablero` · kiosco en `/tablero?kiosco=1` |
| Clima exterior de referencia (Open-Meteo) | ✅ Responde con `estado: ok` desde el servidor |
| Tendencias y predicción (RF-15) | ✅ Se calcula de nuevo desde la calibración en el servidor: la Cama A muestra «Subiendo» (+0,33 pts/h a las 12:45; sin tendencia clara, no se está secando). Alerta preventiva **desactivada** (por defecto) |
| Tests automáticos | ✅ 485 de 485 en verde (pytest, en el PC, 30-11-2026; incluye 30 tests nuevos del cambio de sonda) |
| Firmware del nodo | ✅ La placa envía lecturas al servidor (la Cama A en https://huerto.mjvirtual.cl; del 27-11 23:40 al 28-11 10:43 pasó de seq 896 a 2206, unas 1310 de 1326 esperadas a 30 s; llegan en unos 3 s) |
| Sonda de suelo | 🔄 **Cambiada el 30-11-2026:** YL-69 + LM393 retirada por corrosión; ahora DFRobot Moisture Sensor V2 (rojo → S de P25 / GPIO 25, azul → S de P34 / GPIO 34, negro → G). Firmware nuevo compilado (`SUELO_ALIM_GPIO 25`, `SUELO_SENSOR "dfrobot_v2"`), ⏳ **falta subirlo a la placa** |
| Calibración de la sonda | ⏳ **Sin calibrar** (`SUELO_MV_SECO` y `SUELO_MV_MOJADO` en `-1`): el % va vacío y la OLED muestra «Calibrar». Calibrar con `CAL` (README, sección 5) y copiar los valores en `/configuracion`. La calibración provisional de la YL-69 (seco 3160, mojado 980 mV) queda solo en su período |
| Datos de la YL-69 | ⏳ Al aplicar la migración 009 quedan marcados `sensor_degradado` (no cuentan para estado, avisos, gráficos ni tendencia; los crudos se conservan) |
| Red (firewall y perfil privado del PC) | ➖ Ya no hace falta con el servidor: el ESP32 solo necesita salir a internet |
| Formulario de contacto de la portada | ✅ El servidor envía la solicitud por SMTP (cuenta `mensajeria@mjvirtual.cl` del hosting) a `macarena@mjamett.cl`; no guarda los datos. Probado el 28-11-2026 a las 12:18: llegó a la bandeja de entrada de Gmail (Workspace) |
| Prueba con la placa real y corte de WiFi | ⏳ Pendiente |
| Evaluación del modelo (CQ-10 a CQ-13) | ⏳ Faltan semanas de lecturas reales: `tools/evaluar_tendencia.py` |
| Rangos por zona | ⏳ Valores de ejemplo: confirmar con fichas INIA/INDAP |

## Cambio de sonda de la Cama A: pendiente (30-11-2026)

**Hecho en el repositorio** (commits del 30-11-2026):

- Firmware: la sonda se enciende por el GPIO 25 solo al medir (200 ms de estabilización, 10
  muestras, sin bloquear la pantalla ni el envío), `SUELO_TIPO`, `SUELO_SENSOR`, `suelo_sensor` en
  cada lectura, buffer en formato 2 (migra las lecturas pendientes del formato 1), «Calibrar» en la
  OLED y comandos `DIAG` y `VCC` en el modo `CAL`. Compila sin advertencias (87 % de la memoria de
  programa) en las variantes resistiva y capacitiva.
- Migración **009** (reversible): `historial_sensores`, `lecturas.suelo_sensor` y la marca
  `sensor_degradado`. Registra la YL-69 (de la primera lectura de la Cama A al cambio, con la nota
  «Retirada por corrosión del electrodo (electrólisis por alimentación continua)»), la DFRobot V2
  desde el cambio y el DHT11; marca las lecturas de suelo de la YL-69; deja sin calibración la
  cama (la de la YL-69 no sirve para la sonda nueva) y cierra los avisos de suelo abiertos.
- **Fecha del cambio:** la migración usa la primera lectura del 30-11-2026 que llegue con el
  firmware nuevo (mV sin % o `suelo_sensor = dfrobot_v2`); si aún no hay ninguna, la hora en que
  se aplica. Se corrige con `python -m comun.sensores corregir-cambio cama-a "2026-11-30 HH:MM"`.
- Tablero: línea vertical «Cambio de sensor» en el gráfico de humedad del suelo; «Calibrar» en la
  tarjeta y en `/api/camas/cama-a/ultima`; la calibración de `/configuracion` solo se aplica a la
  sonda instalada.
- Exportaciones con `suelo_sensor` y `suelo_calidad` (CSV de la cama y `tools/exportar.py`).

**Pasos pendientes, en orden:**

1. **Placa:** cerrar el Monitor Serie y subir el firmware por COM5 (README, sección 4). En el
   Monitor Serie debe aparecer `Sonda de suelo: dfrobot_v2 (resistiva)`, `Calibración: FALTA` y
   `Sonda alimentada solo al medir (GPIO 25, estabiliza 200 ms)`.
2. **Diagnóstico:** `CAL` → `DIAG` al aire y en agua; `VCC` y multímetro entre el cable rojo y el
   negro (≥ 3,0 V). README, sección 5.3.
3. **Calibrar:** `CAL` → `SECO` (al aire) → `MOJADO` (en agua). Copiar los dos valores en
   `config.h` y volver a subir (README, sección 5.1).
4. **Servidor:** desplegar con la guía de mantenimiento
   ([DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md), sección 3). Con la web nueva y antes de
   migrar, `POST /api/lecturas` falla unos segundos (la columna `suelo_sensor` aún no existe): el
   ESP32 guarda esas lecturas en su buffer y las reenvía. Después:

   ```bash
   docker compose exec web python -m comun.sensores listar cama-a     # revisar la fecha del cambio
   docker compose exec web python -m comun.sensores corregir-cambio cama-a "2026-11-30 HH:MM"   # solo si no calza
   docker compose exec web python -m comun.analitica.recalcular --desde 2026-11-27 --hasta 2026-11-30
   ```

5. **Calibración en el servidor:** en `/configuracion`, escribir los mismos seco y mojado del paso 3
   (con «Aplicar también a las lecturas ya guardadas»). Solo cambia las lecturas de la DFRobot.
6. **Verificar:** `/api/camas/cama-a/ultima` con `suelo_sensor: "dfrobot_v2"` y un % razonable; en
   `/cama/1`, la línea «Cambio de sensor» y la curva de la YL-69 ya no aparece; el CSV de la cama
   con `suelo_calidad = sensor_degradado` en las lecturas anteriores al cambio.
7. Agregar la foto del electrodo corroído en `docs/evidencias/` (sin EXIF).

## Servidor mjvirtual: en marcha

**Actualizaciones del 28-11-2026, tarde (hasta el commit `502664a`, sin migraciones):**
- **Formulario «Sumarse al piloto»:** ahora lo envía el servidor por SMTP (`POST /api/piloto`,
  `central/web/web/rutas_piloto.py`) en vez de abrir el programa de correo del visitante. Cuenta de
  envío `mensajeria@mjvirtual.cl` (`mail.mjvirtual.cl:465`), destino `macarena@mjamett.cl`. Las
  variables `SMTP_*` (o `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`) están en el `.env` del servidor.
  Probado a las 12:18: llegó a Gmail. Ver «Observaciones» por el problema del enrutamiento del cPanel.
- **Portada:** secciones «Así construimos el primer prototipo» (fotos del 27-11 en
  `static/img/prototipo-*.webp`, sin EXIF) y «Quiénes somos» (equipo del Magíster en Ingeniería en
  Informática, UNAB, asignatura Proyecto Integrador de Ingeniería de Software), ambas en el menú. Se
  corrigieron textos para que solo digan hechos confirmados: la iteración 1 cuenta que hoy se usa un
  servidor en internet (la Raspberry Pi local queda como meta), la cita de Trees.com se verificó
  (enero de 2022, 1.250 adultos de EE. UU., personas que empezaron con plantas en la pandemia), y
  sensores más profesionales y paneles solares figuran como meta.
- Verificado desde fuera a las 12:45: las secciones y el menú nuevos están en línea; la portada ya
  no muestra el aviso «Falta configurar el envío automático».

**Actualización del 28-11-2026 (commit `625d4df`): calibración de la sonda en el servidor.**
Desplegada con el orden de la guía (migración 008 antes del procesador). En `/configuracion` se
guardó la calibración provisional de la Cama A (seco 3160, mojado 980 mV) y se recalculó el
historial.

**Verificado desde fuera (11:16):**
- `/api/camas/cama-a/ultima`: seq 2272, 1422 mV → `suelo_pct` 79,7 % (antes, 100 %);
- en el CSV de la Cama A solo queda 1 lectura en 100 % (la de 978 mV) y 38 en 0 % (la sonda al
  aire antes de enterrarla, 27-11 de 17:18 a 17:40);
- `/api/tendencias`: «Subiendo», +0,4 pts/h;
- la ficha `/cama/1` muestra la curva entre 67 % y 80 %.

**Observado en la ficha:**
- la instalación del 27-11 en la tarde (de 0 % a 100 %) aparece como «Riego detectado», pero no
  fue un riego;
- la humedad sube lento durante la noche y la mañana (de 1700 a 1422 mV). En esta sonda,
  **menos mV = más húmedo**: ¿rocío, agua que se reparte en la tierra o deriva de la sonda?

**Revisión del 28-11-2026, 10:45 (antes de desplegar la calibración):**
- `/`, `/tablero`, `/tablero?kiosco=1`, `/api/clima/actual`, `/api/tendencias` y
  `/api/camas/cama-a/ultima` responden 200; `/proyecto` responde 301 hacia `/`. El rediseño
  (`07eee89`) ya está en el servidor.
- Última lectura de la Cama A: 10:43 (hora de Chile), seq 2206, suelo 1458 mV → 100 %, aire
  24,4 °C y 61 %.
- Clima: Open-Meteo con `estado: ok` (24,7 °C, ET0 de hoy 0,74 mm).
- Tendencia de la Cama A: «Sin datos suficientes», porque la humedad está fija en 100 %. Se
  resuelve con la recalibración del lunes.
- Falta `PILOTO_CORREO` en el `.env` del servidor (correo elegido: `macarena@mjamett.cl`). Después
  de agregarlo: `docker compose up -d web` (desde `central/`).
- No se revisaron los registros del procesador (requiere entrar al VPS).


**Actualización del 27-11-2026 (commit `c7559f1`)**, con el orden de la guía (sección 3 de
[DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md)):

1. `git pull` y `docker compose build web procesador`.
2. Respaldo antes de migrar: `~/respaldos/huerto-antes-de-migrar-2026-11-27-2333.sql.gz` (18 KB).
   Un primer intento quedó vacío (20 bytes) por correr `docker compose` fuera de `central/`; se
   borró y se repitió.
3. `docker compose up -d web` y `python -m comun.migrar`: se aplicaron 002, 003, 004, 005, 006 y 007.
4. `docker compose up -d procesador`: los 4 servicios quedaron «Up».

**Verificado desde fuera (HTTPS):**
- `/`, `/proyecto`, el logo y `/api/tendencias` respondían 200 (antes de pasar la presentación a `/`);
- `/api/clima/actual` entrega datos de Open-Meteo para La Pintana con `estado: ok`;
- la Cama A tiene tendencia calculada. El 27-11 a las 23:40 decía «Subiendo», +1,1 puntos por hora
  en 6 h: revisar si hubo riego o si es la sonda sin calibrar.

**Por revisar:**
- en los registros del procesador, que aparezcan «Agregados recalculados» y «Clima de referencia
  guardado», y ningún `ERROR`;
- variables opcionales del `.env` del servidor: `PILOTO_CORREO` (formulario de `/proyecto`) y
  `EXPORT_TOKEN` (exportación desde scripts).

### Preparación del servidor (27-11-2026)

- **Ya está en el repo:**
  - el `.env` del servidor se genera con `python3 despliegue/crear_env.py --servidor`;
  - todos los puertos quedan solo en `127.0.0.1` (web 18020, MariaDB 13306, MQTT 11883);
  - la web confía en el `X-Forwarded-For` de nginx (`PROXY_SALTOS=1`) y la cookie de sesión es
    segura;
  - la configuración de nginx con soporte para SSE está en `central/despliegue/`;
  - `firmware/nodo/ca_letsencrypt.h` trae ISRG Root X1 y X2.
- **Verificado:**
  - con la configuración del servidor, el compose publica solo en `127.0.0.1`;
  - el firmware con `https://huerto.mjvirtual.cl` + `CA_LETS_ENCRYPT` compila;
  - la cadena TLS de `asistente.mjvirtual.cl` valida con solo esos dos certificados raíz;
  - pasan 166 tests.
- **Hecho después:** el registro DNS, el HTTPS con certbot y la instalación en el VPS (la Cama A ya
  envía lecturas al servidor).

## Servicios en el servidor (`central/docker-compose.yml`)

Todos los puertos quedan solo en `127.0.0.1` del VPS; desde fuera se entra por nginx con HTTPS
(detalle en [DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md)).

| Servicio | Puerto en el VPS | Para qué |
| --- | --- | --- |
| `web` | `127.0.0.1:18020` (nginx → https://huerto.mjvirtual.cl) | Sitio, tablero, configuración y **API** (`POST /api/lecturas`, `GET /api/camas/<nodo>/ultima`) |
| `procesador` | (interno) | Valida lecturas MQTT, calcula alertas, estado, agregados, tendencia y clima |
| `mariadb` | `127.0.0.1:13306` | Base de datos |
| `mosquitto` | `127.0.0.1:11883` | Broker MQTT interno (web → procesador) |

Comandos útiles (en el VPS, desde `~/huertoInteligente/central`):

```bash
docker compose ps                   # ver qué está corriendo
docker compose logs -f web procesador
git pull && docker compose up -d --build web   # actualizar (si hay migraciones: ver la guía, sección 3)
```

## Datos registrados

- **Nodo `cama-a`:** creado y activo, con su token guardado como hash SHA-256. El token en texto
  plano está **solo** en `firmware/nodo/config.h` (`API_TOKEN`).
- **Cama A:** creada sin cultivo, así que el tablero muestra «Configura un cultivo para activar las
  alertas». Se configura en https://huerto.mjvirtual.cl/configuracion/ con el `PIN_DOCENTE` del `.env` del
  servidor.
- **Lecturas:** las del simulador se borraron después de la prueba en el PC. En el servidor, la
  Cama A envía lecturas reales desde el 27-11-2026 (seq 2206 el 28-11 a las 10:43).

## Observaciones

- **Correo de mjamett.cl en el hosting (resuelto el 28-11-2026):** el correo de mjamett.cl lo
  recibe Google Workspace, pero el servidor de correo del cPanel seguía tratando el dominio como
  local. Todo lo que se enviaba desde el hosting a `@mjamett.cl` (el formulario, y también correos
  de Google que pasaban por ahí) quedaba en la casilla del sistema `qdvpctdb` y no llegaba a Gmail.
  En «Seguimiento de entregas» se veía `Router: localuser`, `Transporte: dovecot_delivery`, `Host:
  localhost`. Se corrigió marcando explícitamente «Intercambiador de correo remoto» en
  «Enrutamiento de emails» (aunque la detección automática ya decía «Remoto»). Los correos
  anteriores siguen en «Consultar Email» de la cuenta `qdvpctdb`.

- El log de `web` muestra `Control server error: Permission denied: '/home/huerto'` (gunicorn). El
  tablero y la API funcionan igual; queda por revisar.
- La carpeta `firmware/diagnostico/` (PlatformIO) es del hardware anterior: ADS1115, BME280 y LED
  RGB. No se usa en este montaje.
- El nodo envía solo por HTTP. MQTT queda como canal interno entre la web y el procesador, y para
  el simulador antiguo (`tools/simular_nodos.py`).

## Historial: montaje inicial en el PC (noviembre 2026)

> Estas secciones describen el primer montaje en el PC con Docker Desktop, antes del servidor. Se
> dejan como referencia; ya **no** reflejan el estado actual. Hoy el ESP32 envía por HTTPS a
> `huerto.mjvirtual.cl`, ya tiene WiFi configurado y la sonda está calibrada (falta corregir el
> «mojado», ver el resumen).

### Servicios en Docker en el PC (`central/docker-compose.yml`)

| Servicio | Puerto | Para qué |
| --- | --- | --- |
| `web` | `0.0.0.0:8080` | Tablero, configuración y **API** (`POST /api/lecturas`, `GET /api/camas/<nodo>/ultima`) |
| `procesador` | (interno) | Valida lecturas MQTT, calcula alertas y el color de cada cama |
| `mariadb` | `127.0.0.1:3306` | Base de datos (solo accesible desde este PC) |
| `mosquitto` | `0.0.0.0:1883` | Broker MQTT interno (web → procesador) |
| `mariadb_test` | `127.0.0.1:3307` | BD desechable para pytest (perfil `test`, se puede apagar) |

Comandos útiles (desde `central/`):

```bash
docker compose ps                   # ver qué está corriendo
docker compose logs -f web procesador
docker compose down                 # apagar (los datos se conservan)
docker compose up -d                # volver a encender
docker compose --profile test stop mariadb_test   # apagar la BD de tests
```

### Red

- **IP del PC:** `192.168.0.139` (adaptador «Ethernet», red «Programacion»).
- **`API_URL` en `config.h`:** `http://192.168.0.139:8080/api/lecturas`.
- ⚠️ La red está marcada como **Pública**. Así Windows bloquea las conexiones que llegan desde el
  ESP32. Falta:
  1. Cambiar la red a **Privada** (Configuración → Red e Internet → Ethernet).
  2. Crear la regla del firewall en PowerShell **como administrador**:

     ```powershell
     New-NetFirewallRule -DisplayName "Huerto API 8080" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private
     ```

  3. Comprobarlo desde un celular en la misma red: `http://192.168.0.139:8080`.
- El ESP32 debe conectarse a un WiFi de **2,4 GHz** del mismo router y sin portal de inicio de
  sesión.

### Firmware (`firmware/nodo/`)

- **Entorno:** el arduino-cli 1.6.0 que viene con el Arduino IDE, core esp32 3.3.12, FQBN
  `esp32:esp32:esp32`, puerto COM5.
- **Librerías:** DHT sensor library 1.4.7, Adafruit Unified Sensor 1.1.15, Adafruit SSD1306 2.5.17,
  Adafruit GFX 2.0.0 y ArduinoJson 7.4.3 (instalada hoy).
- **Tamaño:** usa el 86 % de la memoria de programa y el 17 % de la RAM.
- **Variantes compiladas:**
  - la normal (http, VCC fijo, sin calibrar);
  - una con https + CA, sonda en GPIO 25 y calibrada.
- **En `config.h` ya están** `API_URL` y `API_TOKEN`. **Faltan** `WIFI_SSID`, `WIFI_PASS` y
  `SUELO_MV_MOJADO`.

### Próximos pasos del equipo de desarrollo (PC, en orden)

> Esta lista es del montaje inicial en el PC. Hoy el equipo central en uso es el servidor; los
> pasos del firmware y la calibración siguen vigentes.

1. Completar `WIFI_SSID` y `WIFI_PASS` en `firmware/nodo/config.h`.
2. Cambiar la red a Privada y crear la regla del firewall (sección Red).
3. Cerrar el Monitor Serie y subir el firmware por COM5 (README, sección 4).
4. Calibrar con `CAL` → `SECO` → `MOJADO`, copiar los valores en `config.h` y volver a subir
   (README, sección 5).
5. Verificar que lleguen lecturas: Monitor Serie con `HTTP 201`, la consulta SQL o
   `/api/camas/cama-a/ultima` (README, sección 6).
6. Prueba de corte de WiFi de 5 minutos y la consulta de seq sin huecos (README, sección 6).
7. Configurar el cultivo o el rango de la Cama A en el tablero.
8. Hacer commit de los cambios.
9. Más adelante: servidor con HTTPS y `API_CA_CERT` (README, sección 7).
