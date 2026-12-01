# Arquitectura del Huerto Inteligente (smartYusChaMau)

**Actualizado:** 30-11-2026 · **Estado:** prototipo 1 (Cama A) en el servidor `huerto.mjvirtual.cl`

Este documento explica cómo está armado el sistema: qué piezas tiene, cómo viaja una lectura
desde la tierra hasta la pantalla y por qué está separado así. El detalle de cada parte está en el
[README](../README.md) (montaje y firmware), el [diccionario de datos](diccionario_de_datos.md)
(tablas y columnas) y [DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md) (servidor).

## 1. En una frase

Un **nodo ESP32** por cama mide el suelo, el aire y la luz cada 5 minutos y envía la lectura por
HTTPS a un **equipo central**. Ahí, la **web** la guarda y avisa a un **procesador**, que calcula
alertas, el color de la cama y las tendencias. El procesador publica el resultado y la web lo
empuja **en vivo** a los navegadores.

## 2. Vista general

```mermaid
flowchart LR
  subgraph Cama["Cama del huerto"]
    S["Sensores<br/>suelo · DHT11 · luz"] --> N["Nodo ESP32<br/>firmware/nodo"]
    N --> OLED["OLED + LED<br/>(lectura local)"]
  end

  subgraph Central["Equipo central (Docker)"]
    W["web<br/>Flask + gunicorn"]
    M[("mosquitto<br/>broker MQTT")]
    P["procesador<br/>reglas · alertas · análisis"]
    DB[("mariadb<br/>MariaDB 11.4")]
  end

  N -- "HTTPS POST /api/lecturas<br/>token por nodo" --> NG["nginx + certbot"] --> W
  W -- "guarda la lectura" --> DB
  W -- "huerto/central/lectura" --> M --> P
  P -- "alertas, estado,<br/>agregados, tendencia" --> DB
  P -- "huerto/tablero/cama/&lt;nodo&gt;<br/>(retenido)" --> M --> W
  W -- "SSE (en vivo)" --> B["Navegadores<br/>tablero · kiosco · celular"]
  OM["Open-Meteo<br/>(clima de referencia)"] --> P
  OM --> W
```

| Pieza | Dónde está | Qué hace |
| --- | --- | --- |
| **Nodo** | `firmware/nodo/` (ESP32, Arduino core 3.x) | Mide, guarda en su memoria si no hay red, envía por HTTPS y muestra la lectura en la OLED |
| **web** | `central/web/` (Flask + gunicorn) | API de los nodos, tablero y páginas públicas, configuración con PIN, exportación de datos, visor 3D, difusión en vivo (SSE) |
| **procesador** | `central/procesador/` | Reglas de suelo, temperatura y luz; alertas sin duplicar; estado de cada cama; tareas periódicas (análisis, tendencia, clima) |
| **mosquitto** | `central/mosquitto/` | Broker MQTT: une la web y el procesador sin que se llamen directo |
| **mariadb** | `central/db/` | Base de datos **propia del proyecto** (base `huerto`, en su propio contenedor y volumen): lecturas crudas, marcas de calidad, alertas, historial de sensores, agregados |
| **comun** | `central/comun/` | Código compartido por la web y el procesador: configuración, BD, migraciones, calibración, historial de sensores, capa de análisis, clima |
| **tools / analisis** | `tools/`, `analisis/` | Simuladores de nodos, exportación (CSV/Parquet), evaluación del modelo de tendencia, cuaderno exploratorio |
| **hardware** | `hardware/3d/` | Caja del nodo y protector solar en STL, con su `modelos.json` para el visor `/modelos` |

## 3. El recorrido de una lectura

1. **Medir (nodo).** Cada `INTERVALO_MS` (5 min) el nodo:
   - enciende la sonda de suelo si es resistiva y se alimenta por GPIO;
   - espera 200 ms y toma 10 muestras con `analogReadMilliVolts` (en mV, porque el ADC del ESP32 no
     es lineal);
   - lee el DHT11 y la fotorresistencia, y vuelve a apagar la sonda.

   La medición no bloquea: es una máquina de estados con `millis()`, así la pantalla y el WiFi siguen
   atendidos.
2. **Armar el mensaje.** JSON con `nodo_id`, un `seq` que no se repite, `medido_en` en UTC (hora por
   NTP), los mV crudos, el % calculado por el nodo y el `suelo_sensor` (qué sonda midió).
3. **Guardar antes de enviar.** La lectura entra a un buffer en la memoria flash (LittleFS, hasta 720
   lecturas, unas 60 h). Si no hay WiFi, queda ahí y se reenvía después. La OLED muestra `Pend:n`.
4. **Enviar.** `POST https://huerto.mjvirtual.cl/api/lecturas` con el token del nodo. La conexión va
   cifrada. El ESP32 además verifica el certificado del servidor si su `config.h` tiene
   `API_CA_CERT CA_LETS_ENCRYPT`; con `nullptr` cifra igual, pero sin verificar quién responde.
5. **Recibir (web).** nginx termina HTTPS y pasa la petición al contenedor web (solo escucha en
   `127.0.0.1`). La web:
   - revisa el token;
   - valida la lectura con el **mismo código del procesador** (`procesador/ingreso.py`): rangos físicos
     y saltos imposibles;
   - calcula el % con la calibración del sensor vigente (historial de sensores);
   - guarda la lectura. Si un valor viene malo, la lectura se guarda igual, con ese campo marcado como
     inválido.

   Responde `201` (nueva), `200` (duplicada, un reenvío del buffer) o `409` (el contador del nodo se
   reinició).
6. **Avisar.** La web publica el id de la lectura en `huerto/central/lectura` (MQTT, QoS 1).
7. **Procesar.** El procesador:
   - evalúa las reglas (suelo seco o encharcado, temperatura extrema, horas de luz);
   - abre, actualiza o resuelve alertas sin duplicarlas;
   - calcula el estado de la cama (verde, rojo, gris o sin configurar).

   El mensaje se confirma al broker **solo después** de guardar en la BD: si el procesador se cae a
   mitad de camino, el broker se lo reenvía.
8. **Publicar.** El procesador publica la **tarjeta** de la cama en `huerto/tablero/cama/<nodo>` y su
   estado en `huerto/cama/<nodo>/estado`. Los dos son mensajes **retenidos**: el último queda guardado
   en el broker.
9. **Mostrar en vivo.** La web tiene un solo cliente MQTT que recibe las tarjetas y las reparte a todos
   los navegadores abiertos por **Server-Sent Events** (`/api/eventos`). Una pantalla recién abierta se
   dibuja al instante con la última tarjeta retenida.

Mientras tanto, el nodo muestra su propia lectura en la OLED y en el LED, sin esperar al central.

## 4. Tareas periódicas del procesador

| Tarea | Cada cuánto | Qué hace |
| --- | --- | --- |
| Ciclo (`tick`) | 1 min | Detecta camas sin datos (gris), cierra los días de luz y vuelve a evaluar el estado |
| Capa de análisis (`TareaAnalitica`) | 5 min | Marcas de calidad (rango, salto, pegado, hueco, sensor degradado, manipulación), agregados por hora y por día, y riegos detectados |
| Tendencia (`TareaTendencia`) | 5 min | Regresión lineal sobre el tramo de secado actual: tendencia («se está secando») y horas estimadas hasta el umbral (RF-15) |
| Clima (`TareaClima`) | según el caché | Guarda el clima de la zona (Open-Meteo por defecto; DMC u OpenWeather opcionales) para comparar con la cama. La web también lo consulta, con su propio caché, para mostrar el clima actual |

La capa de análisis se puede recalcular para cualquier rango de fechas:
`python -m comun.analitica.recalcular --desde … --hasta …`. Como vuelve a escribir los resultados
desde las lecturas crudas, nunca duplica.

## 5. Datos: crudos intactos, marcas aparte

Las **lecturas crudas no se borran ni se corrigen**. Todo lo que se sabe después sobre ellas se guarda
aparte:

```mermaid
flowchart TB
  L["lecturas<br/>(crudas: mV, %, aire, luz, seq)"] --> Q["calidad_lecturas<br/>marcas por lectura y variable"]
  H["historial_sensores<br/>qué sensor, desde/hasta, calibración,<br/>alimentación, marca del período"] --> Q
  T["tramos_excluidos<br/>maceta o sonda manipulada"] --> Q
  L --> AG["agregados_hora / agregados_dia<br/>eventos_riego · tiempos_tendencia"]
  Q -. "excluye lo marcado" .-> AG
  L --> E["alertas · cambios_estado · luz_diaria"]
```

- **Calibración por período.** El % de humedad se calcula siempre con la calibración del sensor que
  midió esa lectura (`historial_sensores`), en los dos sentidos: la YL-69 da menos mV con agua y la
  DFRobot V2 da más. Si ese sensor no está calibrado, el % queda vacío: nunca se usa la calibración de
  otro sensor.
- **Marcas que excluyen.** `rango`, `salto`, `pegado`, `sensor_degradado`, `sin_alimentacion` y
  `manipulacion` sacan el valor del estado, las alertas, los gráficos, los agregados, los riegos y la
  tendencia. El valor crudo queda en la BD y en las exportaciones.
- **Migraciones reversibles.** Cada cambio de esquema es un archivo `NNN_nombre.sql` con su
  `.down.sql` (`python -m comun.migrar`, `--revertir`). Ninguna reversión toca `lecturas`.
- **Configuración editable.** Cultivos, rangos por zona climática, calibraciones y umbrales viven en la
  BD (`/configuracion`, con PIN). El `.env` solo trae los valores por defecto.

Las tablas, en grupos (detalle en el [diccionario de datos](diccionario_de_datos.md)):

| Grupo | Tablas |
| --- | --- |
| Huerto | `camas`, `cultivos`, `zonas_climaticas`, `rangos_cultivo_zona`, `configuracion_huerto` |
| Nodos y sensores | `nodos` (tokens), `historial_sensores`, `tramos_excluidos`, `heartbeats`, `conexiones_nodo` |
| Mediciones | `lecturas`, `calidad_lecturas` |
| Resultados | `alertas`, `eventos_alerta`, `cambios_estado`, `luz_diaria`, `incidencias` |
| Análisis | `agregados_hora`, `agregados_dia`, `eventos_riego`, `tiempos_tendencia` |
| Referencia y métricas | `clima_referencia`, `latencias_pantalla` (CQ-02/03) |
| Control | `migraciones` |

## 6. Por qué está separado así

- **La web y el procesador no se llaman directo: se hablan por MQTT.** Si el procesador se reinicia,
  la web sigue recibiendo lecturas y el broker guarda los avisos (sesión persistente, QoS 1). La misma
  arquitectura sirve para nodos que publiquen por MQTT directo (`huerto/cama/<nodo>/lectura`), el
  diseño original para una red local sin internet.
- **Una sola validación.** La API HTTP usa el código de validación del procesador, así una lectura vale
  lo mismo llegue por HTTP o por MQTT.
- **Cero lecturas perdidas (CQ-07)**, gracias a cuatro mecanismos:
  - el buffer del nodo;
  - `UNIQUE(cama_id, seq)` en la BD, para que un reenvío no duplique;
  - la confirmación MQTT solo después de guardar;
  - las respuestas `200`/`201` de la API, para que el nodo sepa qué ya llegó.
- **El nodo funciona solo.** Calcula su propio % y su LED con la calibración de su `config.h`, para
  que la cama se pueda leer aunque falle la red. Las alertas «oficiales» las calcula el central, con el
  rango de la cama y del cultivo.
- **Todo local en la página.** La CSP del sitio solo permite scripts y estilos del mismo servidor (sin
  CDN). Chart.js y three.js están en `static/vendor/`, así el tablero funciona en una red sin internet.

## 7. Seguridad

- **Nodos:** un token por nodo, guardado como hash (`python -m web.nodos crear cama-a`), y un token
  que no sirve para otro `nodo_id` (`403`). Los mensajes de más de 4 KB se rechazan.
- **Configuración:** con PIN docente, bloqueo tras 5 intentos y token CSRF en los formularios.
- **MQTT:** un usuario por servicio y por nodo, con ACL por patrón (`%u`).
- **HTTPS** con certbot. En el servidor, los tres puertos del proyecto escuchan solo en `127.0.0.1`:
  - web en el **18020** (solo nginx llega a ella);
  - MariaDB en el **13306**;
  - MQTT en el **11883**.

  Desde internet solo se llega a la web, por nginx. Los puertos no son los de siempre (3306 y 1883)
  para no chocar con otros sistemas del mismo VPS.
- **Base de datos propia:** la base `huerto` vive en el contenedor `mariadb` del proyecto, con su
  usuario y su volumen (`datos_mariadb`). No se comparte con otros sistemas del servidor. Los tests
  usan otra base, `huerto_test`, que se borra al apagarla.
- **Sin datos personales:** el sistema guarda solo variables ambientales. El formulario de la portada
  envía un correo y no guarda nada en la BD.
- Las credenciales viven solo en archivos que no se suben al repositorio: `central/.env`,
  `mosquitto/config/passwd` y `firmware/nodo/config.h`.

## 8. Despliegue

| Dónde | Cómo |
| --- | --- |
| **Hoy:** servidor `huerto.mjvirtual.cl` (VPS Debian) | `docker compose` con `web`, `procesador`, `mosquitto` y `mariadb`; nginx + certbot delante. Se actualiza con `git pull`, después `docker compose build`, `migrar` dentro del contenedor web y reiniciar el procesador ([guía](DESPLIEGUE_MJVIRTUAL.md)) |
| **Desarrollo:** PC con Windows | El mismo `docker-compose.yml`, más una `mariadb_test` en memoria para los tests (`pytest`, más de 500 tests) |
| **Previsto en el colegio:** Raspberry Pi | Las mismas imágenes (multi-arquitectura), en la red del colegio, con la pantalla del huerto en modo kiosco (`/tablero?kiosco=1`). Funcionamiento híbrido: usa el internet del colegio y, si se corta, guarda los datos hasta volver a conectarse |

## 9. Lo que todavía no está (iteración 2)

La **iteración 2** (nube con respaldo, historial en la nube y alertas en el celular) **no está
implementada**. Solo quedó preparado el punto de extensión: la interfaz `Sincronizador`
(`procesador/sincronizador.py`, vacía) y la marca de qué lecturas se sincronizaron. Tampoco están el
riego automático, el pH, ni la lectura del sensor de luz BH1750 en el nodo: este último está pedido y
se agregará al firmware cuando llegue.

## 10. Mapa de carpetas

```text
firmware/
  nodo/             firmware del nodo (config.example.h -> config.h, no se sube)
  diagnostico/      sketch PlatformIO para probar sensores en el ESP32
central/
  docker-compose.yml
  comun/            código compartido: config, BD, migraciones, calibración, sensores, analitica/, clima/
  web/              Flask: rutas_*.py, templates/, static/ (css, js, vendor), tests_web/
  procesador/       servicio MQTT: ingreso, validación, reglas/, tareas periódicas, tests/
  db/               schema.sql, semillas.sql, migraciones/NNN_*.sql (+ .down.sql)
  mosquitto/        configuración y ACL del broker
  despliegue/       nginx y creación del .env
tools/              simuladores de nodos, exportar.py, evaluar_tendencia.py
analisis/           cuaderno exploratorio (Jupyter)
hardware/3d/        STL de la caja y el protector solar + modelos.json
docs/               documentación del proyecto, estado, hallazgos, evidencias
```
