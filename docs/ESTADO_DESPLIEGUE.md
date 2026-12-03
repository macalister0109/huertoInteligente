# Estado del despliegue — Huerto Inteligente (smartYusChaMau)

**Actualizado:** 01-12-2026, 16:50 (hora de Chile) · **Sistema en uso:** `https://huerto.mjvirtual.cl`
(VPS Debian, Docker) · **Camas en servicio:** 1 (Cama A, tomate) · **Rama:** `main`

Este documento reúne en un solo lugar **qué hace el sistema**, **qué está desplegado hoy** y **qué
falta**. Cómo está construido por dentro está en [ARQUITECTURA.md](ARQUITECTURA.md); cómo se
instala y actualiza el servidor, en [DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md); el montaje
y el firmware, en el [README](../README.md).

> Este archivo no contiene claves. Las credenciales están solo en archivos que no se suben al
> repositorio: `central/.env`, `central/mosquitto/config/passwd` y `firmware/nodo/config.h`.

**Cómo se obtuvo este estado.** Lo marcado «verificado» se comprobó el 01-12-2026 desde fuera
del servidor, con las páginas y la API públicas. Lo que solo se puede ver entrando al VPS (registros,
migraciones aplicadas, contenido de la BD) dice «por confirmar».

---

## 1. Resumen

| Parte | Estado |
| --- | --- |
| Sitio público y tablero | ✅ En línea con HTTPS. Responden 200 `/`, `/montaje`, `/contexto`, `/equipo`, `/modelos`, `/tablero`, `/tablero?kiosco=1` y `/cama/1` (verificado) |
| API de los nodos | ✅ La Cama A envía cada 5 min. Última lectura: 16:45, seq 8017, llegó en 3 s (verificado) |
| Procesador (alertas, estado, análisis, tendencia, clima) | ✅ En marcha: la tarjeta de la Cama A se recalculó con la última lectura (verificado) |
| Base de datos | ✅ Migración **010** aplicada (la API entrega columnas de luz y sensor). **011** (tramos excluidos): por confirmar |
| Borrón y cuenta nueva | ✅ Hecho: las mediciones parten el 30-11-2026 a las 17:12, con la DFRobot V2 en la cama (verificado) |
| Clima de referencia | ✅ Open-Meteo responde `estado: ok` (verificado) |
| Versión desplegada | ✅ Commit `5c5f340` o posterior: ya están la galería en carrusel de `/contexto` y el arreglo del falso aviso de lluvia (verificado) |
| Cambios sin desplegar | ⏳ «Revisar sonda» para lecturas fuera de la calibración: en el PC, **sin commit** (sección 6) |
| Sonda de suelo | ✅ **Capacitiva v1.2** desde el 02-12-2026 11:52: sin electrólisis, puede ir con VCC fijo. Registrada (`capacitivo_v12`) y calibrada en el servidor (seco 2219 / mojado 977 mV) |
| Sensor de luz | ✅ **BH1750** (lux, I2C 0x23) desde el 02-12-2026 11:52, registrado como `bh1750`. Las horas de luz se cuentan sobre 25 000 lux |
| Tests automáticos | ✅ 573 en verde (pytest con la BD de test, PC, 01-12-2026) |
| Iteración 2 (nube, celular) | ➖ No implementada; solo el punto de extensión |

---

## 2. Qué hace el sistema

### 2.1 En la cama: el nodo ESP32 (`firmware/nodo/`)

- **Mide cada 5 minutos** (`INTERVALO_MS`):
  - la **humedad del suelo**, en mV, promediando 10 muestras;
  - la **temperatura y la humedad del aire**, con el DHT11;
  - la **luz** con la KY-018, hoy dañada.
- **Calcula su propio %** con la calibración de su `config.h` y lo muestra en la **pantalla OLED**
  (dos pantallas) y en el **LED**, así la cama se puede leer aunque falle la red.
- **Guarda antes de enviar.** Cada lectura entra primero a la memoria flash del nodo (LittleFS):
  - caben hasta 720 lecturas;
  - si se corta el WiFi, las reenvía al volver;
  - la OLED muestra `Pend:n` con las que faltan por enviar.
- **Envía por HTTPS** a `/api/lecturas` con su token. La hora viene de internet (NTP) y cada
  lectura lleva un `seq` que no se repite.
- **Modo `CAL` por el Monitor Serie:**
  - calibrar el suelo (`SECO` y `MOJADO`);
  - calibrar la luz;
  - diagnosticar los pines con `PINES`.

### 2.2 En el servidor: recibir y validar

- **La web recibe la lectura:**
  - revisa el token del nodo;
  - valida la lectura con el mismo código del procesador;
  - la guarda;
  - avisa al procesador por MQTT.
- **Rangos físicos y saltos imposibles.** Un valor malo se descarta **solo en ese campo**: la
  lectura se guarda igual, con el campo marcado. Ejemplos:
  - temperatura del DHT11 fuera de 0–50 °C;
  - humedad del suelo que baja de golpe.
- **Calibración en el servidor, por sensor.** El % de humedad se calcula desde los mV con la
  calibración **del sensor que midió esa lectura** (`historial_sensores`):
  - sirve en los dos sentidos (YL-69: menos mV con agua; DFRobot V2: más);
  - un sensor sin calibrar deja el % vacío y muestra «Calibrar».
- **Cero lecturas perdidas o duplicadas:**
  - el buffer del nodo guarda lo que no se pudo enviar;
  - `UNIQUE(cama_id, seq)` en la BD descarta los reenvíos;
  - el procesador confirma cada aviso solo después de guardar;
  - la API responde `201` (lectura nueva), `200` (reenvío) o `409` (el contador del nodo se
    reinició).

### 2.3 Reglas, alertas y semáforo (procesador)

- **Suelo:**
  - «seco» bajo el mínimo del cultivo;
  - «exceso de agua» sobre el máximo;
  - con histéresis (2 puntos), para que la alerta no se abra y cierre una y otra vez en el borde.
- **Temperatura:**
  - helada bajo el mínimo;
  - calor sostenido: sobre el máximo durante 30 min seguidos.
- **Luz:** horas de luz del día comparadas con el mínimo del cultivo. Hoy no hay datos, porque el
  sensor está dañado.
- **Las alertas no se duplican.** Mientras la condición siga, la alerta se actualiza sin volver a
  avisar («Este aviso no se repite mientras la condición continúe»).
- **Estado de cada cama:**
  - 🟢 «Todo bien»;
  - 🔴 «Revisar: …»;
  - ⚪ gris: sin datos de un sensor por más de 120 min;
  - «Configura un cultivo» si la cama no tiene cultivo.

  El estado se publica al LED del nodo y al tablero.
- **Acción sugerida** en la tarjeta: por ejemplo, «No regar hoy: la tierra tiene exceso de agua».

### 2.4 Tablero y ficha de cada cama (web)

- **`/tablero`, en vivo:** las tarjetas se actualizan solas (Server-Sent Events) apenas llega una
  lectura. Cada tarjeta muestra:
  - el estado;
  - la humedad, la temperatura y las horas de luz, con su rango ideal;
  - la tendencia del suelo;
  - la comparación con el clima exterior;
  - la hora de la medición.
- **`/tablero?kiosco=1`:** modo pantalla completa para una pantalla en el huerto.
- **`/cama/<id>`:**
  - gráficos de humedad, temperatura y luz, de 24 h a 30 días;
  - el rango ideal sombreado;
  - los **riegos detectados**;
  - las líneas de **cambio de sensor**;
  - comparación con el clima de la zona;
  - tendencia;
  - resumen por día de los últimos 30 días;
  - avisos de los últimos 7 días;
  - descarga de lecturas en CSV.
- **Avisos:** lista de alertas abiertas y resueltas hoy.

### 2.5 Análisis de datos

- **Marcas de calidad**, sin tocar el dato crudo:
  - `rango`, `salto` y `pegado`;
  - `hueco`;
  - `sensor_degradado` y `sin_alimentacion`;
  - `manipulacion` (tramos excluidos a mano).

  Lo marcado sale del estado, las alertas, los gráficos, los agregados y la tendencia.
- **Agregados** por hora y por día; **riegos detectados** (subidas bruscas de humedad).
- **Tendencia (RF-15):** regresión lineal sobre el tramo de secado:
  - «Secándose rápido / lento», «Estable» o «Subiendo»;
  - horas estimadas hasta el mínimo.

  La **alerta preventiva** está desactivada por defecto.
- **Tendencia de temperatura y luz** (web, se calcula al consultar; no genera alertas):
  - temperatura: pendiente de las últimas 3 h → «Subiendo», «Estable» o «Bajando»;
  - temperatura y luz de hoy frente a los 7 días anteriores a la misma hora →
    «Sobre», «Similar a» o «Bajo lo habitual». Necesita al menos 3 días con datos del mismo
    sensor: la luz del BH1750 (desde el 02-12-2026) no se compara con la del sensor anterior.
- **Recalcular** cualquier rango de fechas: `python -m comun.analitica.recalcular --desde … --hasta …`.
  No duplica, porque vuelve a escribir los resultados desde las lecturas crudas.

### 2.6 Clima exterior de referencia

- **Proveedores:**
  - Open-Meteo, el que está en uso (gratis, sin clave);
  - DMC y OpenWeather, opcionales, con credenciales en el `.env`.
- **Qué muestra:** compara la cama con el exterior (temperatura y humedad del aire), la
  evaporación del día (ET0) y la humedad del suelo de la zona según el modelo.
- **Sugerencias informativas:**
  - «Posible acumulación de calor»;
  - «Está lloviendo en la zona», solo con **0,2 mm o más** (desde el 01-12-2026: antes avisaba
    lluvia con restos de 0,05 mm del modelo en pleno sol).

### 2.7 Configuración docente (`/configuracion`, con PIN)

| Sección | Qué se configura |
| --- | --- |
| Camas | Nombre, cultivo, rangos propios y **calibración de la sonda** (seco/mojado en mV, con «usar la lectura actual» y «recalcular» el historial) |
| Cultivos | Rangos ideales de humedad, temperatura y luz, y sus valores por zona |
| Zona climática | La zona del huerto (rangos por zona; hoy con valores de ejemplo) |
| Tendencia y riego | Alerta preventiva y sus umbrales |
| Clima exterior | Proveedor y ubicación, con botón «probar» |
| Datos para análisis | Exportación en CSV y Parquet (`/api/exportar`) |
| Pantalla del huerto | Modo kiosco |
| Problemas técnicos | Incidencias registradas (por ejemplo, el contador del nodo reiniciado o un sensor que no coincide), para marcarlas como revisadas |

Seguridad del acceso:
- el PIN se bloquea tras 5 intentos;
- los formularios usan token CSRF;
- la configuración vive en la BD: el `.env` solo trae los valores por defecto.

### 2.8 Sitio público

| Página | Contenido |
| --- | --- |
| `/` | Presentación del proyecto, simulador de la tarjeta de una cama y formulario «Sumarse al piloto» (se envía por SMTP a `macarena@mjamett.cl`; no guarda datos) |
| `/montaje` | Cómo se montó el prototipo, con fotos, y el hallazgo de la sonda corroída |
| `/contexto` | El Proyecto YusChaMau del colegio y una galería de 13 fotos del espacio en carrusel, con visor de foto completa |
| `/equipo` | El equipo y la historia del nombre |
| `/modelos` | Visor 3D de la caja del nodo y el protector solar (STL) |

### 2.9 Herramientas de mantenimiento (terminal)

| Comando | Para qué |
| --- | --- |
| `python -m comun.migrar` | Aplica migraciones (`--revertir` para deshacer) |
| `python -m comun.sensores listar / cambiar / corregir-cambio / marcar / excluir` | Historial de sensores: registrar un cambio de sonda, corregir su fecha, marcar un sensor como dañado (aunque ya esté retirado) o excluir un tramo manipulado |
| `python -m comun.analitica.recalcular` | Vuelve a calcular calidad, agregados y riegos |
| `python -m comun.reiniciar` | Borrón y cuenta nueva de las mediciones (sin `--confirmo-borrar` solo muestra qué borraría) |
| `python -m web.nodos crear <nodo>` | Crea un nodo y su token |
| `tools/simular_esp32_http.py`, `tools/simular_nodos.py` | Simulan nodos sin la placa |
| `tools/exportar.py`, `tools/evaluar_tendencia.py` | Exportan datos y evalúan el modelo de tendencia |

---

## 3. Dónde está desplegado

**Servidor:** VPS `mjvirtual` (Debian), código en `~/huertoInteligente`, todo con
`central/docker-compose.yml`. nginx + certbot (Let's Encrypt) delante.

| Servicio | Puerto en el VPS | Para qué |
| --- | --- | --- |
| `web` | `127.0.0.1:18020` (nginx → `https://huerto.mjvirtual.cl`) | Sitio, tablero, configuración, API de los nodos y SSE |
| `procesador` | interno | Reglas, alertas, estado, análisis, tendencia y clima |
| `mariadb` | `127.0.0.1:13306` | Base `huerto`, propia del proyecto (volumen `datos_mariadb`) |
| `mosquitto` | `127.0.0.1:11883` | Broker MQTT interno (web ↔ procesador) |

- Desde internet **solo** se llega a la web, por nginx.
- El nodo verifica el certificado del servidor (ISRG Root X1 y X2 en `ca_letsencrypt.h`).
- Respaldos en `~/respaldos`.

**Desarrollo:** PC con Windows 11 y el mismo `docker-compose.yml`, más `mariadb_test` (perfil
`test`) para pytest.

**Previsto en el colegio:** Raspberry Pi con las mismas imágenes y la pantalla en modo kiosco. Aún
no instalada.

---

## 4. La Cama A hoy

### Hardware

| Parte | Estado |
| --- | --- |
| Nodo | ESP32 en COM5, firmware **montaje v3** (lecturas cada 5 min, OLED en dos pantallas, modo `CAL` con `PINES`, `SIN_TAPA`/`CON_TAPA`) |
| Sonda de suelo | **Capacitive Soil Moisture Sensor v1.2** en GPIO 34, VCC fijo 3,3 V, desde el 02-12-2026 11:52. Electrodos aislados: **no hay electrólisis**, puede quedar encendida siempre. Más agua = MENOS mV (seco 2219 / mojado 977 mV, al aire y en agua). Dejar la parte electrónica fuera de la tierra y del agua |
| Sondas anteriores | DFRobot V2 (30-11 → 02-12; resistiva, saturada en 90–100 %; marcarla con `comun.sensores marcar cama-a dfrobot_v2 --marca sensor_degradado`). YL-69 + LM393, retirada por corrosión (marca `sensor_degradado`). Ver [hallazgo_corrosion_y_voltaje.md](hallazgo_corrosion_y_voltaje.md) |
| Aire | DHT11: funciona |
| Luz | **BH1750** (GY-302) en el bus I2C de la OLED (0x23), MTreg 31. `LUZ_FACTOR_VENTANA` aún 1.0 (falta medir `SIN_TAPA`/`CON_TAPA` con sol). El KY-018 dañado se retiró; GPIO 35 y GPIO 25 quedan libres |
| Conexiones | Los cables dupont y el GND de esta placa ya fallaron antes: revisarlos primero ante cualquier lectura rara |
| Montaje v3 | Fotos en [evidencias/](evidencias/README.md) y en `/montaje` (sección «2 de diciembre») |

### Datos (verificado a las 16:45)

- **Lectura:**
  - suelo 2095 mV → **97 %**;
  - aire 25,7 °C y 59 %;
  - afuera 28 °C y 37 %.
- **Cultivo:** tomate. Ideal 30–70 % de humedad, 15–30 °C y 6 h de luz.
- **Estado:** 🔴 «Revisar: humedad 97 %», con la alerta «exceso de agua» abierta desde las 13:50.
- **Tendencia:** «Subiendo», +0,54 puntos por hora.
- **Desde el borrón (30-11, 17:12):**
  - la humedad está casi siempre entre 90 % y 100 %;
  - hubo **9 «riegos detectados»**, la mayoría ruido de la señal cerca del 100 %.

### La calibración del servidor no coincide con la de la placa

- **Servidor:** el % que entrega corresponde a **seco 142 / mojado 2154 mV**. Ese «mojado» se
  midió con la sonda en la **tierra saturada** de la cama.
- **Placa:** el 30-11 se calibró en un vaso de agua: **seco 142 / mojado 1408 mV**.
- **Por confirmar en el VPS:**

  ```bash
  docker compose exec web python -m comun.sensores listar cama-a
  ```

**¿Por qué marca 90–100 % todo el día con 28 °C afuera?** Hay tres explicaciones posibles; los
datos no alcanzan para elegir:

1. **La tierra está de verdad muy húmeda.** Con «mojado» medido en tierra saturada, cualquier
   tierra mojada da cerca de 100 %.
2. **La sonda se está corroyendo.** Con VCC fijo, la corrosión hace subir la lectura sin riego:
   coincide con la tendencia «Subiendo».
3. **Un problema de conexión** (GND o dupont).

**Qué revisar:**
- la tierra a mano;
- las manchas de los electrodos;
- los cables;
- y repetir `CAL` al aire y en agua: unos 142 y 1408 mV si la sonda está sana.

---

## 5. Pendientes, en orden

1. **Revisar la sonda de la Cama A** (sección 4): tierra, electrodos, GND y dupont. Confirmar
   qué calibración tiene el servidor y dejar la misma en la placa (`SUELO_MV_MOJADO` en `config.h`).
2. **Desplegar los cambios del 01-12-2026** (sección 6): commit, `git pull` en el VPS y reiniciar
   `web` y `procesador`. No hace falta migración.
3. **Confirmar la migración 011** (tramos excluidos). Si falta, aplicarla con la guía
   ([DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md), sección 3, con respaldo antes).
4. **Cuando llegue la sonda inoxidable:**
   - probarla en el Leonardo;
   - instalarla encendida solo al medir (GPIO 25, con transistor si hace falta);
   - calibrarla en la tierra;
   - registrar el cambio (`comun.sensores cambiar`, README 5.4 y 5.5).
5. ~~**Cuando lleguen los BH1750**~~ ✅ 02-12-2026: firmware v3, registrado como `bh1750`.
   Falta medir `LUZ_FACTOR_VENTANA` (`SIN_TAPA`/`CON_TAPA` con sol).
6. **Prueba de estabilidad de 7 días (CQ-08)** con la sonda definitiva, sin tocarla.
7. **Prueba de corte de WiFi** con la placa real (README, sección 6).
8. **Evaluar el modelo de tendencia (CQ-10 a CQ-13)** cuando haya semanas de datos:
   `tools/evaluar_tendencia.py`.
9. **Rangos por zona:** hoy son valores de ejemplo; confirmarlos con fichas INIA/INDAP.

---

## 6. Cambios hechos y todavía no desplegados

**Sin commit en el PC (01-12-2026): «Revisar sonda» cuando la lectura está fuera de la calibración.**

- **Cuándo se activa:** si los mV de la sonda superan su punto «seco» o «mojado» por más de un
  **25 % de la escala**. Ninguna sonda bien conectada mide más allá de la tierra seca al aire o del
  vaso de agua.
- **Qué pasa con esas lecturas:**
  - se guardan sin %, así que no generan alertas ni riegos ni aparecen en el gráfico;
  - la tarjeta pasa a **gris al instante** con «Revisar la sonda de suelo: mide fuera de su
    calibración»;
  - se cierra la alerta de exceso de agua que estaba abierta.
- **Al recalibrar** desde `/configuracion` con «recalcular», las lecturas guardadas se vuelven a
  evaluar.
- **Archivos:**
  - `comun/calibracion.py`, `comun/sensores.py`, `comun/mensajes.py`;
  - `procesador/validacion.py`, `procesador/servicio.py`, `procesador/reglas/estado.py`,
    `procesador/repositorio.py`;
  - pruebas en los mismos módulos.
- **Con la calibración actual del servidor** (142/2154) el límite queda en **2657 mV**: las lecturas
  de hoy (2095–2182 mV) **no** lo activan. Con 142/1408, el límite sería 1724 mV y sí lo activarían.

**Ya desplegado el 01-12-2026 (commit `5c5f340`):**
- galería de `/contexto` en una sola caja, con flechas y visor;
- el aviso de lluvia exige 0,2 mm o más.

---

## 7. Cómo actualizar y verificar

En el VPS, desde `~/huertoInteligente/central` (detalle y respaldo en
[DESPLIEGUE_MJVIRTUAL.md](DESPLIEGUE_MJVIRTUAL.md), sección 3):

```bash
git pull
docker compose build web procesador
docker compose exec web python -m comun.migrar      # solo si hay migraciones nuevas (respaldo antes)
docker compose up -d web procesador
docker compose ps                                   # los 4 servicios «Up»
docker compose logs --tail 50 web procesador        # sin ERROR
```

Verificación desde fuera:

| Qué | Dónde | Qué esperar |
| --- | --- | --- |
| Sitio | `https://huerto.mjvirtual.cl/` | 200 y candado |
| Última lectura | `/api/camas/cama-a/ultima` | `medido_en` de hace menos de 5 min, `suelo_sensor: "dfrobot_v2"` |
| Tarjeta | `/api/tablero` | `central_conectada: true` y `procesado_en` reciente |
| Clima | `/api/clima/actual` | `estado: "ok"` |
| Tendencias | `/api/tendencias` | Etiquetas de suelo, temperatura y luz por cama |

---

## 8. Observaciones conocidas

- **Avisos de lluvia falsos (resuelto el 01-12-2026).** Open-Meteo entregaba 0,05 mm en pleno sol
  (29 °C, 35 % HR, 818 W/m²), y el sistema avisaba «Está lloviendo en la zona».
- **Correo del formulario (resuelto el 28-11-2026).** El cPanel trataba `mjamett.cl` como dominio
  local y los correos quedaban en la casilla del sistema `qdvpctdb`. Se corrigió marcando
  «Intercambiador de correo remoto» en «Enrutamiento de emails».
- **Registro de la web.** Muestra `Control server error: Permission denied: '/home/huerto'`
  (gunicorn). El sitio funciona igual; queda por revisar.
- **El nodo envía solo por HTTPS.** MQTT queda como canal interno entre la web y el procesador, y
  para el simulador antiguo.
- **`firmware/diagnostico/`** es del hardware anterior (ADS1115, BME280, LED RGB) y no se usa.

---

## 9. Historial resumido

| Fecha | Qué pasó |
| --- | --- |
| 27-11-2026 | Servidor en marcha con HTTPS; migraciones 002 a 007. La Cama A (YL-69) envía lecturas al servidor desde la noche |
| 28-11-2026 | Calibración de la sonda en el servidor (migración 008); formulario por SMTP; portada con historia del prototipo y equipo |
| 30-11-2026 | La YL-69 aparece corroída y se cambia por la DFRobot V2. Montaje v2 (luz KY-018, lecturas cada 5 min, migraciones 009 y 010). Las «fallas» de la sonda eran cables dupont; el KY-018 está dañado. **Borrón y cuenta nueva** a las 17:12 con la sonda en la cama |
| 01-12-2026 | Galería del espacio en `/contexto`; arreglo del falso aviso de lluvia (desplegado). La sonda marca 90–100 % todo el día: se programa «Revisar sonda» (sin desplegar) |

El detalle día a día de los despliegues anteriores está en el historial de git de este archivo
(`git log -p docs/ESTADO_DESPLIEGUE.md`).
