# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Qué es

Huerto Inteligente (smartYusChaMau): nodos ESP32 miden suelo, aire y luz de una cama del huerto y
envían lecturas por HTTPS a un equipo central en Docker (Flask + procesador MQTT + MariaDB). En
producción corre en `huerto.mjvirtual.cl`. Código, comentarios, interfaz y docs van en español (Chile).
Visión completa en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md); guía operativa en [README.md](README.md).

## Comandos

Todo lo de Python se ejecuta desde `central/` (el `pytest.ini` define `pythonpath = . procesador web`).

```bash
cd central
docker compose --profile test up -d --wait mariadb_test   # BD de test en memoria, puerto 3307
python -m pytest                                          # suite completa (>500 tests)
python -m pytest procesador/tests/test_reglas.py          # un archivo
python -m pytest procesador/tests/test_reglas.py -k nombre_del_test
python -m pytest -m "not bd"                              # solo los que no usan BD
```

Sin la `mariadb_test` levantada, los tests con fixture `bd` se **omiten** (skip), no fallan: revisar
el resumen para no confundir “verde” con “no corrió”. Dependencias: `pip install -r requirements-dev.txt`
(hay un `.venv` en la raíz del repo).

Equipo central local: `docker compose up -d --build`, luego
`docker compose exec web python -m comun.migrar` y `docker compose exec web python -m web.nodos crear cama-a`.
Recalcular análisis: `python -m comun.analitica.recalcular --desde AAAA-MM-DD --hasta AAAA-MM-DD`.

Firmware del nodo (`firmware/nodo/`, Arduino core 3.x): requiere `config.h` copiado de
`config.example.h` (no se sube). Compilar con el arduino-cli del Arduino IDE:
`& $cli compile --fqbn esp32:esp32:esp32 firmware\nodo` (ver README §4). `firmware/diagnostico/` es
PlatformIO (`pio run`).

Simuladores sin placa: `python tools/simular_esp32_http.py --token ...` (deja lecturas en la BD),
`tools/simular_nodos.py` (MQTT).

## Arquitectura (lo que cruza varios archivos)

- **Recorrido de una lectura:** nodo → `POST /api/lecturas` (web, `web/rutas_api.py`) → valida con
  `procesador/ingreso.py` → guarda en `lecturas` → publica el id en `huerto/central/lectura` (MQTT QoS 1)
  → procesador (`procesador/servicio.py`, reglas en `procesador/reglas/`) calcula alertas y estado →
  publica la tarjeta retenida en `huerto/tablero/cama/<nodo>` → la web la reparte por SSE
  (`web/difusor.py`, `/api/eventos`).
- **Web y procesador nunca se llaman directo**, solo por MQTT. La imagen `web` copia
  `procesador/procesador/` para que la validación sea **una sola** (HTTP y MQTT validan igual).
- **`central/comun/`** es código compartido por ambos servicios: config (`.env` → `Config`), BD,
  migraciones, calibración, historial de sensores, capa de análisis (`comun/analitica/`) y clima
  (`comun/clima/`, proveedores Open-Meteo/DMC/OpenWeather tras una interfaz común).
- **Procesador:** ACK MQTT manual solo después de guardar en BD; un hilo con cola; tareas periódicas
  (`TareaAnalitica`, `TareaTendencia`, `TareaClima`) más un `tick` por minuto. Cero lecturas perdidas
  depende de esto + `UNIQUE(cama_id, seq)` + buffer del nodo.
- **Web:** `crear_app(cfg, difusor, conectar_bd, reloj, ...)` en `web/web/__init__.py` recibe sus
  dependencias inyectadas (los tests pasan un `Reloj` controlable y un difusor falso). Gunicorn con
  **1 worker** a propósito: el difusor MQTT→SSE vive en memoria. Rutas agrupadas en `rutas_*.py`.
- **CSP estricta, sin CDN:** Chart.js y three.js están en `web/web/static/vendor/`. No agregar
  recursos externos.
- **Textos al usuario** centralizados en `comun/mensajes.py`; los tests verifican textos exactos.

## Datos y migraciones

- **Las lecturas crudas nunca se modifican ni se borran.** Lo que se sabe después va en tablas
  aparte (`calidad_lecturas`, `tramos_excluidos`, `historial_sensores`); las marcas excluyentes sacan
  el valor de estado, alertas, gráficos, agregados y tendencia, pero el crudo queda en BD y exportes.
- El % de humedad se calcula con la calibración del sensor que midió esa lectura (por período en
  `historial_sensores`). Sensor sin calibrar → % vacío; nunca usar la calibración de otro sensor.
  Ojo: según la sonda, más mV puede ser más seco (YL-69) o más húmedo (DFRobot V2).
- Fechas en BD siempre en **UTC**; la zona `America/Santiago` solo para mostrar.
- Migraciones: `central/db/migraciones/NNN_nombre.sql` + `NNN_nombre.down.sql`, aplicadas con
  `python -m comun.migrar` (`--revertir NNN_nombre.sql`). No se usa Alembic. Al agregar una:
  1. actualizar también `db/schema.sql` (la BD de test y una BD nueva se crean **solo** desde
     `schema.sql` + `semillas.sql`, que debe incluir todas las migraciones y su `INSERT` en `migraciones`);
  2. si hay tabla nueva, agregarla a `TABLAS` en `central/pruebas/bd.py` (se truncan entre tests);
  3. ninguna reversión debe tocar `lecturas`.
- Valores por defecto en `.env` (ver `central/.env.example`); lo editable por el docente
  (cultivos, rangos por zona, calibraciones, clima) vive en la BD vía `/configuracion` (con PIN).

## Despliegue

Servidor: `git pull` → `docker compose build web procesador` → respaldo de la BD →
`up -d web` → `exec web python -m comun.migrar` → recién entonces `up -d procesador`
(el procesador nuevo falla si la BD no está migrada). Detalle en
[docs/DESPLIEGUE_MJVIRTUAL.md](docs/DESPLIEGUE_MJVIRTUAL.md). En el servidor los puertos escuchan solo
en `127.0.0.1` (web 18020, MariaDB 13306, MQTT 11883) detrás de nginx.

## Documentación que hay que mantener al día

README.md (guía paso a paso para el equipo), `docs/ARQUITECTURA.md`, `docs/diccionario_de_datos.md`
(columnas y limitaciones de sensores) y `docs/ESTADO_DESPLIEGUE.md`. Los hallazgos de hardware se
registran en `docs/` con evidencia en `docs/evidencias/`.
