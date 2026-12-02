# Cómo partimos y por qué el sistema quedó así

**Actualizado:** 01-12-2026 · **Proyecto:** Huerto Inteligente (smartYusChaMau) · **Alcance:** prototipo 1 (Cama A)

Este documento cuenta el **camino** y el **razonamiento**: de qué problema partimos, qué plan
teníamos, qué cambió y **por qué** se tomó cada decisión de arquitectura. Cada decisión se explica
con la misma estructura:

- **El problema:** qué había que resolver y qué criterio del proyecto lo exige.
- **La decisión:** qué hicimos.
- **Cómo funciona:** dónde está en el código y qué hace paso a paso.
- **Alternativas descartadas:** qué otra cosa se podía hacer y por qué no.
- **Costo:** qué se pierde o qué queda pendiente. Toda decisión tiene uno.

La descripción del sistema tal como está hoy está en [ARQUITECTURA.md](ARQUITECTURA.md); qué está
desplegado, en [ESTADO_DESPLIEGUE.md](ESTADO_DESPLIEGUE.md).

---

## 1. El punto de partida

### 1.1 El problema

El proyecto nace en la asignatura Proyecto Integrador de Ingeniería de Software (Magíster en
Ingeniería en Informática, U. Andrés Bello), con el huerto del espacio **YusChaMau** del Colegio
Marista Marcelino Champagnat de La Pintana como contexto real
([documentación del proyecto](Documentación%20Proyecto%20Huerto%20Inteligente.md)).

El huerto se maneja por observación, sin datos de humedad, temperatura ni luz. Se riega por
intuición, y el riego falla en los dos sentidos (de más y de menos). Eso cuesta plantas, agua y, a
la larga, la continuidad del programa, sobre todo en vacaciones.

### 1.2 Lo que se priorizó

| Historia | Qué pide | Prioridad |
| --- | --- | --- |
| HU-01 | Ver la última humedad del suelo de cada cama, con su hora | Must |
| HU-02 | Alerta de suelo seco o encharcado en menos de 5 min, sin duplicar; tendencia | Must |
| HU-03 | Alerta de helada o calor, con inicio y término | Should |
| HU-04 | Horas de luz diarias comparadas con el cultivo | Should |
| HU-05 | Estado de la cama de un vistazo (verde, rojo, gris) | Could |

### 1.3 Los criterios que más pesaron en la arquitectura

De los trece criterios de calidad, estos son los que **dieron forma** al sistema. Vale la pena
tenerlos a mano, porque casi todas las decisiones de la sección 4 responden a uno de ellos:

| Criterio | Meta | Qué obliga a diseñar |
| --- | --- | --- |
| **CQ-07** Recuperación ante cortes | 0 lecturas perdidas en cortes de hasta 1 h | Buffer en el nodo, deduplicación, confirmaciones en cada salto |
| **CQ-02** Tiempo de alerta | < 5 min | Procesar cada lectura apenas llega, no en lotes |
| **CQ-03** Latencia de pantalla | ≤ 10 s | Empujar los cambios al navegador (no esperar que recargue) |
| **CQ-05** Calidad de alertas | ≤ 1 falsa alarma por semana | Validación, histéresis, marcas de calidad |
| **CQ-06** Sensor caído | Cama en gris en ≤ 2 h | Una tarea periódica que no depende de que lleguen datos |
| **CQ-12** Validación del modelo | Sin mezclar futuro y pasado | Predicción que solo usa datos anteriores a «ahora» |
| **CQ-13** Tiempo de cálculo | ≤ 1 s en una Raspberry Pi | Cálculos livianos |

### 1.4 Lo que quedó fuera a propósito

pH, pronóstico del tiempo, riego automático, plagas por imagen y **cuentas de estudiantes**. El
sistema solo guarda variables ambientales: **cero datos personales**. Esto no es un detalle: elimina
de raíz todo un sistema de usuarios y contraseñas (sección 4.11).

### 1.5 El hardware con el que partimos

No partimos de un diseño en papel, sino de un **montaje ya armado y probado**: ESP32 sobre una
placa base con pines S/V/G, un DHT11 (aire) y una sonda resistiva YL-69 (suelo), sin sensor de luz
ni LED RGB. La regla fue «el software se adapta al montaje, no al revés»
([PROMPT_prototipo1_montaje.md](PROMPT_prototipo1_montaje.md)). Por eso el firmware tiene
parámetros como `SUELO_ALIM_GPIO` o `SUELO_TIPO`: el hardware podía cambiar (y cambió) sin
reescribir el programa.

---

## 2. Cómo trabajamos

- **Por etapas, con pausa.** Base de datos y simulador → procesador y tests → tablero → firmware de
  diagnóstico → firmware final → herramientas de calidad → tendencia. Al cerrar cada etapa:
  verificar (tests en verde, compilación) y revisar antes de seguir. Un error se encuentra en la
  etapa que lo produjo y no tres etapas después.
- **Plan antes del código.** Cada bloque grande partió con una propuesta (carpetas, tópicos, modelo
  de datos) y preguntas sobre los puntos ambiguos. Las respuestas quedaron como reglas fijas
  (sección 4.7).
- **Simuladores antes que la placa.** `tools/` tiene simuladores del ESP32 (por MQTT y por HTTP)
  con escenarios: suelo seco, calor breve y sostenido, sensor que deja de enviar, lectura atrasada,
  reenvío con duplicados. Así el central se pudo probar antes de que existiera el nodo real.
- **Pruebas contra una base real.** Los tests corren contra una MariaDB desechable (`mariadb_test`,
  en memoria), no contra simulaciones de la base. La razón: buena parte de las garantías del sistema
  **viven en la base** (claves únicas, columnas generadas, migraciones), y una base falsa no las
  probaría. Hoy son más de 570 tests.
- **Todo en español**: código, comentarios, mensajes y documentación. El sistema lo van a leer
  estudiantes y docentes de un colegio, y el equipo trabaja en español.

---

## 3. La línea de tiempo

| Fecha | Qué pasó |
| --- | --- |
| 26-11-2026 | **Plan original:** iteración 1 «visualización local, sin internet». ESP32 → MQTT (Mosquitto) → procesador Python → MariaDB → web Flask con pantalla en modo kiosco, todo en una Raspberry Pi en el colegio. Primer código: esquema, procesador, reglas, broker con ACL. |
| 27-11-2026 (mañana) | **El nodo pasa a enviar por HTTP** (`POST /api/lecturas` con token por nodo) en vez de publicar en MQTT directo. MQTT se queda **dentro** del equipo central. |
| 27-11-2026 (tarde) | La Cama A (tomate, en maceta) queda instalada. Se despliega en un **servidor en internet** (`huerto.mjvirtual.cl`) con nginx + HTTPS. |
| 27 y 28-11-2026 | Clima exterior de referencia, capa de análisis (marcas de calidad, agregados, riegos), tendencia de secado (RF-15), zonas climáticas, sitio público. |
| 28-11-2026 | La humedad sube sola de 67 % a 79 % **sin riego**: aviso falso de exceso de agua. |
| 30-11-2026 | Se encuentra la YL-69 **corroída**. Cambio a DFRobot V2. Historial de sensores, marcas de calidad nuevas y tramos excluidos (migraciones 009 a 011). «Borrón y cuenta nueva» de las mediciones. |
| 30-11 y 01-12-2026 | Documentación de arquitectura, hallazgo de corrosión, modelos 3D y visor `/modelos`. |

---

## 4. Las decisiones, en profundidad

### Vista de conjunto

Antes del detalle, el mapa. Cada flecha es un salto donde una lectura **podría perderse**; buena
parte de la arquitectura existe para que eso no pase.

```mermaid
sequenceDiagram
  participant N as Nodo ESP32
  participant F as Flash (LittleFS)
  participant W as web (Flask)
  participant DB as MariaDB
  participant M as Mosquitto
  participant P as procesador
  participant B as Navegador

  N->>F: 1. guarda la lectura (antes de enviar)
  N->>W: 2. POST /api/lecturas (HTTPS + token)
  W->>DB: 3. valida e INSERT (UNIQUE cama_id, seq)
  W-->>N: 4. 201 / 200 / 409
  N->>F: 5. recién ahora la borra del buffer
  W->>M: 6. «llegó la lectura N» (QoS 1)
  M->>P: 7. entrega el aviso
  P->>DB: 8. alertas + estado, COMMIT
  P->>M: 9. ACK y tarjeta retenida
  M->>W: 10. tarjeta
  W->>B: 11. SSE
```

Hay un patrón que se repite en los pasos 1–5 y 7–9: **nadie borra ni confirma algo hasta que el
siguiente eslabón lo guardó**. Ese es el principio que sostiene CQ-07.

---

### 4.1 Un nodo autónomo que guarda antes de enviar

**El problema.** El WiFi del colegio se puede cortar, el servidor se puede reiniciar y el nodo puede
quedarse sin energía. CQ-07 exige cero lecturas perdidas en cortes de hasta una hora. Y una cama
tiene que poder leerse **en el lugar** aunque no haya red.

**La decisión.** Un ESP32 por cama que hace todo lo que puede por sí solo: mide, calcula su %, lo
muestra en la OLED y el LED, y **guarda cada lectura en su memoria flash antes de intentar
enviarla**.

**Cómo funciona.**

- *Buffer circular persistente* ([buffer.cpp](../firmware/nodo/buffer.cpp)). Un archivo en LittleFS
  con un encabezado (`cabeza`, `cantidad`, `capacidad`) y 720 registros de tamaño fijo. Escribir
  agrega al final; enviar lee el primero; **solo una respuesta exitosa** lo saca. Como el encabezado
  se reescribe en la flash en cada cambio, el buffer sobrevive a un corte de energía.
- *Qué hace con cada respuesta* ([envio.cpp](../firmware/nodo/envio.cpp)):

  | Respuesta | Qué significa | Qué hace el nodo |
  | --- | --- | --- |
  | `201` | Guardada | La borra del buffer |
  | `200` | Ya estaba (reenvío) | La borra: llegó antes, solo se perdió la confirmación |
  | `400`, `409`, `413` | Rechazada para siempre | La borra, para no trancar el buffer con algo que nunca va a entrar |
  | `401`, `403` | Token malo | **No** la borra: es un error de configuración, que se arregla |
  | Otro código o sin respuesta | Falla temporal | **No** la borra; reintenta con espera creciente (*backoff* exponencial) |

  La distinción entre «error permanente» y «error temporal» es la que evita los dos peores casos:
  perder datos (borrar algo que no llegó) o quedar bloqueado para siempre (reintentar algo que nunca
  va a entrar).
- *Si el buffer se llena* (más de ~60 h sin red), se descarta **la más antigua** y se cuenta en
  `descartadas`. Se prefirió conservar lo reciente, que es lo que sirve para decidir el riego.
- *El formato del buffer tiene versión.* Cuando se agregaron el sensor y la luz, el registro creció;
  el firmware nuevo **migra** el buffer viejo en vez de borrarlo. Actualizar el firmware no hace
  perder lecturas pendientes.

**La hora.** El nodo toma la hora de internet (NTP) y **nunca inventa una**. Si mide antes de tener
hora, guarda la lectura «en espera» con su `millis()`, y cuando llega la hora le asigna
`ahora − tiempo transcurrido` ([nodo.ino](../firmware/nodo/nodo.ino), `fecharLecturasEnEspera`).
¿Por qué tanto cuidado? Porque HU-01 dice que la lectura actual es la de **mayor `medido_en`**, no la
última que llegó. Una lectura con la hora mal (por ejemplo, 1970) ordenaría mal toda la historia.

**El número de secuencia (`seq`).** Un contador guardado en la memoria no volátil (NVS) que nunca se
repite. Es la identidad de la lectura: permite que el central reconozca un reenvío (mismo `seq`,
misma hora) y detecte que el contador se reinició (mismo `seq`, otra hora; sección 4.5).

**Sin bloqueos.** El `loop()` nunca espera: la sonda de suelo es una máquina de estados
(`REPOSO → ESTABILIZANDO → LISTA`, en [sensores.cpp](../firmware/nodo/sensores.cpp)) y todo se
programa con `millis()`. Si se usara `delay(200)` para esperar a que la sonda se estabilice, en ese
tiempo no se atiende el WiFi, el envío ni la pantalla, y el *watchdog* (que reinicia la placa si se
cuelga) tendría que ser más permisivo.

**Alternativas descartadas.**
- *Nodo «tonto» que solo envía:* más simple, pero cada corte de red es una pérdida de datos y la
  cama queda muda sin servidor.
- *Buffer en RAM:* más rápido, pero se pierde con un corte de luz o un reinicio del *watchdog*, que es
  justo cuando más falta hace.

**Costo.** El % que muestra el nodo usa la calibración de su `config.h`, que puede quedar
desactualizada respecto de la del central. Por eso el % del nodo es «de cortesía» y **las alertas
oficiales las calcula el central**. Además, la flash tiene ciclos de escritura limitados; con una
lectura cada 5 minutos no es un problema real, pero sí lo sería con una cada segundo.

---

### 4.2 Del MQTT directo a HTTPS

Es el cambio más grande respecto del plan original, así que conviene entender bien las dos opciones.

**El plan original.** El nodo publicaba en MQTT (`huerto/cama/<nodo>/lectura`) en una red local del
colegio, sin internet. MQTT es el estándar de IoT por buenas razones:
- mensajes chicos y conexión permanente, barata para un microcontrolador;
- QoS 1 (el broker confirma la recepción);
- mensajes **retenidos** (el último estado queda guardado para quien se conecte después);
- **LWT** («última voluntad»): si el nodo se desconecta sin avisar, el broker publica `offline` por él.

El broker se configuró con un usuario por nodo y una ACL por patrón
([acl](../central/mosquitto/config/acl)): `pattern write huerto/cama/%u/lectura`, donde `%u` es el
usuario. Así el nodo `cama-a` **solo puede escribir en los tópicos de `cama-a`**: un nodo
comprometido no puede inventar lecturas de otra cama.

**Qué cambió.** El 27-11-2026 el nodo pasó a enviar por **HTTPS** (`POST /api/lecturas` con un token
por nodo), y ese mismo día el sistema se desplegó en un servidor en internet. El motivo exacto no
quedó escrito en el repositorio. Las razones que se desprenden del código y de la guía de despliegue
son estas:

1. **Un solo puerto expuesto a internet.** En el servidor, nginx recibe solo HTTPS (443). Con MQTT
   directo había que abrir otro puerto (8883) y montar TLS también en Mosquitto, con su propio
   manejo de certificados. El comentario del broker lo dice: «sin TLS en esta iteración (red
   cerrada)»; estaba pensado para una red local, no para internet.
2. **El certificado ya existía.** nginx + certbot (Let's Encrypt) es el esquema que ya usaba el VPS
   para otros sistemas. El ESP32 verifica ese certificado con los certificados raíz que trae en
   [ca_letsencrypt.h](../firmware/nodo/ca_letsencrypt.h).
3. **Una respuesta por lectura.** Con HTTP, cada lectura tiene su respuesta (`201`, `200`, `409`…),
   y el nodo sabe con exactitud qué borrar del buffer (tabla de la sección 4.1). Con QoS 1 en MQTT,
   el broker confirma que **recibió** el mensaje, no que la base lo **guardó**.
4. **Funciona desde cualquier red.** Mientras no se decida la Raspberry Pi del colegio, el central
   no puede vivir en la sala. Con un dominio y HTTPS, el nodo envía desde el WiFi de una casa, del
   colegio o de un celular.

**Lo que no se perdió.** MQTT **sigue adentro** del central, uniendo la web y el procesador
(sección 4.3). Y el procesador sigue suscrito a `huerto/cama/+/lectura`: un nodo que publique por
MQTT directo funciona igual. Si el despliegue en el colegio vuelve al diseño local, no hay que
reescribir nada.

**Cómo funciona la API** ([rutas_api.py](../central/web/web/rutas_api.py)), en orden:
1. Rechaza cuerpos de más de 4 KB (`413`) **antes** de leerlos: una lectura pesa ~150 bytes.
2. Busca el token. El token se guarda en la base como hash SHA-256
   ([nodos.py](../central/web/web/nodos.py)); si alguien roba la base, no obtiene tokens usables.
3. Si el JSON dice `nodo_id: cama-b` pero el token es de `cama-a`, responde `403`. Es el equivalente
   HTTP de la ACL `%u` de MQTT.
4. Guarda la lectura con el **mismo código** que usa el procesador (sección 4.4).
5. Hace `commit` y **después** avisa al procesador por MQTT.

**Costo.**
- Se pierden la LWT y el estado retenido **del lado del nodo**. Se compensan con la tarea que cada
  minuto detecta camas sin datos (gris) y con la tabla `conexiones_nodo`.
- El LED del nodo ya no recibe el color «oficial» desde el central (antes se suscribía a
  `huerto/cama/<nodo>/estado`): lo calcula él mismo.
- HTTPS cuesta más al ESP32 que MQTT: cada envío abre una conexión TLS nueva (`setReuse(false)`),
  unos segundos de CPU y memoria. Con una lectura cada 5 minutos es aceptable.
- Ahora el nodo **depende de internet** para entregar los datos. El buffer cubre cortes de hasta
  ~60 h, pero sin internet el central no recibe nada. La meta para el colegio es el funcionamiento
  híbrido (sección 6).

---

### 4.3 Web y procesador separados, unidos por MQTT

**El problema.** Recibir una lectura es rápido y crítico (no se puede perder). Evaluar alertas,
recalcular estados, agregados y tendencias es más lento y más propenso a errores de programación. Si
están en el mismo proceso, un error en una regla de alertas puede impedir que se guarden lecturas.

**La decisión.** Dos servicios:
- **web** (Flask): recibe, valida, **guarda** y muestra.
- **procesador**: aplica reglas, abre y cierra alertas, calcula estados y tareas periódicas.

No se llaman directo. La web publica `{"lectura_id": N}` en `huerto/central/lectura` y el procesador
lo toma del broker.

**Cómo funciona** ([main.py](../central/procesador/procesador/main.py)):

- *Sesión persistente* (`clean_session=False`, `client_id` fijo). El broker recuerda al procesador
  aunque esté desconectado, y le **guarda los mensajes QoS 1** que lleguen mientras tanto
  (`persistence true` en [mosquitto.conf](../central/mosquitto/config/mosquitto.conf), hasta 5000
  en cola). Si el procesador se reinicia por un despliegue, al volver recibe todo lo pendiente.
- *Confirmación manual* (`manual_ack=True`). El procesador confirma el mensaje al broker
  (`cliente.ack(...)`) **después** de hacer `commit` en la base. Si se cae entre medio, el broker no
  recibió el ACK y se lo reenvía. Esto es *at-least-once* (al menos una vez): un mensaje puede
  llegar dos veces, pero nunca cero veces. La duplicación se resuelve en la base (sección 4.5).
- *Un solo hilo en orden.* Los mensajes entran a una cola y los procesa un único hilo, que también
  corre el ciclo periódico cada 60 s. Así no hay dos hilos modificando la misma alerta al mismo
  tiempo (condiciones de carrera), sin necesidad de bloqueos.
- *Reintentos ante la base caída.* Si MariaDB no responde, el procesador espera (1, 2, 4… hasta
  30 s), reconecta y **reintenta el mismo mensaje**. Si el error es del programa (un bug), lo
  registra y sigue con el siguiente: un mensaje malo no detiene el sistema.
- *Commit antes de publicar.* La tarjeta del tablero se publica **después** del `commit`
  ([servicio.py](../central/procesador/procesador/servicio.py)). La pantalla nunca muestra algo que
  no quedó guardado.
- *Tarjetas retenidas.* El procesador publica la tarjeta de cada cama con `retain=True`. Al
  arrancar, vuelve a publicar todas (`inicializar`). Una pantalla recién abierta recibe el último
  estado al instante.

**¿Y si se pierde el aviso de la web al procesador?** La lectura ya está guardada (el `commit` va
antes del aviso), así que el dato no se pierde. Lo que se atrasa es la evaluación: la cama se
recalcula con la lectura siguiente y el ciclo de cada minuto sigue revisando el gris. Por eso un
error al avisar **no** se le informa al nodo como error.

**Alternativas descartadas.**
- *Un solo proceso que haga todo:* más simple, pero un error en las reglas afectaría la recepción.
- *La web llama al procesador por HTTP:* si el procesador está caído, la web tendría que guardar y
  reintentar los avisos por su cuenta. El broker ya hace eso.
- *El procesador consulta la base cada X segundos buscando lecturas nuevas (polling):* agrega
  latencia y carga a la base. Con MQTT el aviso es inmediato.

**Costo.** Un componente más (Mosquitto) que configurar, con sus usuarios y ACL. Y el
procesamiento es *at-least-once*, lo que obliga a que todo sea idempotente (que repetirlo no cambie
el resultado).

---

### 4.4 Una sola validación para todas las entradas

**El problema.** Una lectura puede llegar por dos caminos (HTTP o MQTT). Si cada camino tuviera su
propia validación, tarde o temprano dirían cosas distintas sobre la misma lectura.

**La decisión.** Un solo módulo, [ingreso.py](../central/procesador/procesador/ingreso.py), que
**interpreta → valida → guarda**. Lo usan el procesador (MQTT) y la web (HTTP). La imagen Docker de
la web copia el paquete del procesador justamente para esto.

**Cómo funciona la validación** ([validacion.py](../central/procesador/procesador/validacion.py)):
- Es **lógica pura** (sin base ni MQTT), así que se prueba aislada con tests muy rápidos.
- **Rango físico:** el DHT11 no mide fuera de 0–50 °C; un valor de 150 °C es un error del sensor.
- **Saltos imposibles**, comparados con la lectura **anterior en el tiempo** (no la última que
  llegó). Se compara con la anterior *válida o no*: si se comparara solo con la última válida, un
  cambio real grande invalidaría todas las lecturas siguientes y la cama quedaría «pegada».
- **Validez por campo:** si falla el DHT11, solo `temp` y `hum_aire` se marcan inválidos
  (`campos_invalidos`); la humedad del suelo sigue sirviendo. La lectura entera es inválida solo si
  su hora es imposible o no trae ningún dato.
- **Siempre se guarda.** Una lectura con un campo malo se guarda igual, con la marca. Descartarla
  perdería información útil (por ejemplo, para ver cuándo empezó a fallar un sensor).

**Calibración según el sensor que midió.** Antes de calcular el %, `ingreso` busca en
`historial_sensores` qué sonda estaba instalada **a la hora de la medición** y usa su calibración.
Si el nodo informa una sonda distinta a la registrada, el % queda vacío y se avisa al docente: nunca
se usa la calibración de otro sensor (sección 5).

---

### 4.5 La base de datos como garante

**El problema.** Con reenvíos del buffer y procesamiento *at-least-once*, los duplicados son
**esperables**, no excepcionales. ¿Dónde se evitan? En el código, revisando antes de insertar, hay
una carrera: dos solicitudes simultáneas pueden revisar «no existe» al mismo tiempo e insertar las
dos.

**La decisión.** Las garantías importantes las impone **la base**, con claves únicas. El código
intenta insertar y, si la base lo rechaza, interpreta el rechazo.

**Cómo funciona.**

- **`UNIQUE(cama_id, seq)` en `lecturas`.** Cuando el INSERT falla por duplicado,
  `_seq_repetido` mira la lectura existente:
  - misma hora → es un reenvío del buffer → `DUPLICADA` (`200`), no pasa nada;
  - otra hora → el contador del nodo volvió a cero (se borró su memoria) → `SEQ_REINICIADO`
    (`409`) y una **incidencia visible para el docente**. No se sobrescribe la lectura vieja ni se
    guarda la nueva en silencio.
- **Una sola alerta abierta por tipo, garantizada por la base.** En `alertas` hay una columna
  generada:

  ```sql
  clave_abierta TINYINT AS (IF(estado = 'abierta', 1, NULL)) PERSISTENT,
  UNIQUE KEY uq_alertas_una_abierta (cama_id, tipo, variable, clave_abierta)
  ```

  Truco: un `UNIQUE` permite muchos `NULL`. Mientras la alerta está abierta, la clave vale 1 y no
  puede haber otra igual; al resolverse pasa a `NULL` y deja lugar a una nueva. Resultado: **puede
  haber una sola alerta «suelo seco» abierta por cama** y todas las resueltas que se quiera. Es la
  garantía de «sin duplicar avisos» de HU-02, puesta en la base y no solo en el código.
- **Otras claves únicas** con el mismo propósito: un día de luz por cama y fecha, una instantánea de
  clima por hora y lugar, un riego por cama e inicio. Por eso **recalcular** cualquier cosa nunca
  duplica.

**Por qué MariaDB y no otra cosa.**
- *Frente a SQLite:* hay dos procesos escribiendo al mismo tiempo (web y procesador). SQLite
  bloquea el archivo entero al escribir; MariaDB maneja la concurrencia por filas.
- *Frente a una base de series de tiempo (InfluxDB, TimescaleDB):* el sistema no es solo series;
  tiene alertas con estados, configuración, historial de sensores, relaciones entre tablas. Y el
  volumen es pequeño (288 lecturas por cama al día). Una base relacional alcanza de sobra y la
  conoce todo el equipo.
- *Configuración pensada para una Pi:* `innodb-buffer-pool-size=128M` y todo en UTC
  (`default-time-zone=+00:00`). Las horas se guardan en UTC y se convierten a hora de Chile solo al
  mostrar, para que el cambio de horario de verano no desordene las lecturas.

**Costo.** La lógica queda repartida entre código y esquema: para entender cómo se evitan los
duplicados hay que leer los dos. Por eso el esquema está comentado y hay un
[diccionario de datos](diccionario_de_datos.md).

---

### 4.6 Datos crudos intocables, marcas aparte

**El problema.** Después de guardar una lectura, a veces se descubre que estaba mal: la sonda estaba
corroída, se movió la maceta, el sensor quedó «pegado» en un valor. ¿Qué se hace con esos datos?

**La decisión.** Las lecturas crudas **nunca se borran ni se modifican**. Lo que se sabe después se
guarda **aparte**, en `calidad_lecturas`, como marcas
([calidad.py](../central/comun/analitica/calidad.py)):

| Marca | Cuándo | Cómo se detecta |
| --- | --- | --- |
| `rango` | Valor fuera del rango físico | Al recibir la lectura |
| `salto` | Cambio imposible respecto de la anterior | Al recibir la lectura |
| `pegado` | El mismo valor exacto durante horas | Tarea de análisis |
| `hueco` | Faltaron varias lecturas seguidas antes de esta | Tarea de análisis (informativa) |
| `sensor_degradado` | La midió un sensor que se registró como dañado | `historial_sensores` |
| `sin_alimentacion` | La sonda no recibía corriente | `historial_sensores` |
| `manipulacion` | Cae en un tramo en que se movió la maceta o la sonda | `tramos_excluidos` |

Todas menos `hueco` **excluyen** el valor del estado, las alertas, los gráficos, los agregados, los
riegos y la tendencia. El valor crudo sigue en la base y en las exportaciones, con su marca.

**Por qué.**
- **Evidencia.** La corrosión de la YL-69 se pudo explicar **porque** estaban los datos de la deriva
  (sección 5). Si se hubieran borrado, solo quedaría «hubo un problema».
- **Reversibilidad.** Si una marca se puso mal, se quita y todo se recalcula desde los crudos
  (`python -m comun.analitica.recalcular`). Si se hubiera borrado el dato, no habría vuelta atrás.
- **Se guardan los mV, no solo el %.** El % depende de una calibración que puede cambiar. Con los mV
  crudos, una calibración nueva se aplica a toda la historia.
- **Valor pedagógico.** Los estudiantes pueden ver una falla real de un sensor en los datos.

**Costo.** Cada consulta que muestra datos tiene que excluir lo marcado; olvidarlo en una consulta
nueva mostraría datos malos. Por eso la lista de marcas que excluyen (`EXCLUYEN`) está en un solo
lugar del código.

---

### 4.7 Las reglas de negocio que se decidieron explícitamente

Ante cada ambigüedad del diseño se preguntó, y las respuestas quedaron fijas. Lo interesante es el
*por qué* de cada una: casi todas buscan **no dar falsas alarmas (CQ-05) sin dejar de detectar las
reales**.

| Tema | Decisión | Por qué |
| --- | --- | --- |
| Cama sin cultivo | Estado neutro «sin configurar» (LED azul), no rojo | No hay rango con qué comparar: marcarla en rojo sería una alarma falsa |
| Nodo desconocido | Crea la cama sin cultivo | Conectar un nodo nuevo no requiere tocar la base a mano, y sus lecturas no se pierden |
| Saltos del suelo | Solo se rechazan **bajadas** de más de 10 pts/min | Un riego sube la humedad de golpe y es real; el suelo no se seca 10 puntos en un minuto |
| Saltos del aire | Temperatura > 3 °C/min, humedad > 15 pts/min, en los dos sentidos | No hay un evento normal que los produzca |
| Saltos de luz | Sin control | Una nube cambia la luz en segundos |
| Calor | Alerta solo tras más de 30 min seguidos sobre el máximo, calculado desde la base | Un rato de sol directo no daña la planta; el calor sostenido sí. Se calcula desde la base para que un reinicio del procesador no reinicie la cuenta |
| Helada | Alerta inmediata | Una helada daña en minutos |
| Histéresis | 2 puntos en suelo, 1 °C en temperatura | Si el suelo oscila entre 29,9 % y 30,1 %, sin histéresis la alerta se abriría y cerraría cada 5 minutos |
| Contador reiniciado | Incidencia visible, no se descarta en silencio | El docente tiene que saber que hay lecturas que no se están guardando |
| Día de luz incompleto | Con menos del 75 % de las horas de sol con datos, el día no cuenta como «poca luz» | Un hueco de datos no es falta de luz |
| Gris | Una tarea cada minuto revisa si un sensor lleva más de 2 h sin datos válidos | Un sensor muerto **no envía** nada: si el gris dependiera de que llegue una lectura, nunca se activaría (CQ-06) |

---

### 4.8 Tiempo real con Server-Sent Events

**El problema.** CQ-03 pide que una medición aparezca en pantalla en 10 segundos o menos. La
pantalla del huerto queda abierta todo el día y nadie la va a recargar.

**La decisión.** El navegador abre una conexión a `/api/eventos` y el servidor le **empuja** cada
cambio con **Server-Sent Events** (SSE).

**Cómo funciona** ([difusor.py](../central/web/web/difusor.py)):
- La web tiene **un solo** cliente MQTT, suscrito a `huerto/tablero/#`. Cada tarjeta que publica el
  procesador llega ahí.
- Cada navegador abierto tiene una cola. El difusor copia cada tarjeta a todas las colas, y cada
  conexión SSE la envía a su navegador.
- El difusor guarda en memoria la última tarjeta de cada cama, así una pantalla nueva se dibuja al
  instante.
- Si un navegador es demasiado lento y su cola se llena (200 eventos), pierde eventos pero no
  frena a los demás; se pone al día con su recarga periódica de 60 s.

**Por qué SSE.**
- *Frente a recargar cada X segundos (polling):* para cumplir 10 s habría que preguntar cada pocos
  segundos, casi siempre para nada.
- *Frente a WebSocket:* WebSocket es de dos sentidos, y aquí el flujo es de uno solo (servidor →
  pantalla). SSE funciona sobre HTTP normal, pasa por nginx sin configuración especial y **el
  navegador se reconecta solo** si se corta.
- *Frente a que el navegador se conecte directo al broker MQTT (por WebSocket):* habría que exponer
  el broker a internet y darle credenciales al navegador.

**Una consecuencia en el despliegue.** El difusor vive **en la memoria** del proceso web. Si
gunicorn levantara varios procesos, cada uno tendría su propio difusor y su propio cliente MQTT. Por
eso la web corre con **1 proceso y 32 hilos** ([Dockerfile](../central/web/Dockerfile)): cada
pantalla abierta ocupa un hilo con su conexión SSE.

**Costo.** Un máximo práctico de ~30 pantallas abiertas a la vez. Para un huerto escolar sobra;
para muchas más habría que cambiar a un servidor asíncrono o sacar el difusor a un proceso aparte.

---

### 4.9 Migraciones reversibles y configuración en la base

**Migraciones.** Cada cambio de esquema es un archivo numerado (`001_api_nodos.sql` … `011_…`) con
su `.down.sql`. `python -m comun.migrar` aplica las que faltan y anota cada una en la tabla
`migraciones`; `--revertir` deshace la última.

- **Por qué:** el sistema ya tiene datos reales en un servidor. Un cambio manual al esquema no deja
  rastro y no se puede repetir igual en otra máquina (el PC, la futura Pi). Con migraciones, las tres
  bases quedan idénticas.
- **Regla:** ninguna reversión toca `lecturas`. Deshacer un cambio nunca borra mediciones.
- **Orden en el servidor:** las migraciones viajan **dentro de la imagen web**. Por eso el orden es
  construir, levantar la web, migrar y recién ahí reiniciar el procesador. Si el procesador nuevo
  arranca antes de migrar, busca columnas que todavía no existen.

**Configuración.** Cultivos, rangos por zona climática, umbrales y calibraciones viven en la base
(tabla clave/valor `configuracion_huerto` y tablas propias) y se editan en `/configuracion` con PIN.
El `.env` trae solo los valores por defecto.

- **Por qué:** el docente tiene que poder ajustar el rango de la cama o recalibrar la sonda sin
  tocar código ni entrar al servidor. Cuando cambia algo, la web avisa al procesador por MQTT
  (`huerto/central/configuracion`) y la cama se reevalúa al instante.

---

### 4.10 Tendencia: regresión lineal en Python puro

**El problema.** HU-02 pide, además de la alerta, una tendencia: «se está secando, llegaría al
mínimo en unas 3 horas». Hay que estimar sin tener todavía muchos datos.

**La decisión.** Una **regresión lineal** sobre el **tramo de secado actual**, en Python puro
([prediccion.py](../central/comun/analitica/prediccion.py)):
1. Se toman solo los datos **desde el último riego** (un salto brusco hacia arriba). Mezclar antes y
   después de un riego daría una pendiente sin sentido.
2. Dentro del tramo, las últimas 6 horas.
3. Se ajusta una recta. **Solo hay estimación si** hay al menos 12 puntos, la pendiente es negativa
   (se está secando) y el ajuste es aceptable (R² ≥ 0,6). Si no: «Sin tendencia clara».
4. Horas hasta el mínimo = (mínimo − valor actual) / pendiente, con un máximo de 6 horas.

**Por qué así.**
- **Pocos datos.** Con días de historia, un modelo complejo no tiene con qué aprender y daría
  números que parecen precisos sin serlo. Las condiciones (12 puntos, R²) hacen que el sistema
  **prefiera decir «no sé»** a dar una estimación mala.
- **Explicable.** Un estudiante entiende «una recta sobre las últimas horas».
- **Validación honesta (CQ-12).** La función nunca usa datos posteriores a «ahora»: detecta los
  riegos con lo recibido hasta ese momento. Así se puede evaluar «retrocediendo en el tiempo»
  (`tools/evaluar_tendencia.py`) contra una regla ingenua (CQ-11), sin trampa.
- **Sin numpy.** Las imágenes Docker son más livianas y arrancan más rápido; el VPS anda justo de
  memoria y el destino previsto es una Raspberry Pi. Una regresión lineal son unas pocas sumas.

**Dónde va lo pesado.** Parquet, pandas y el cuaderno exploratorio viven en `tools/` y `analisis/`,
**fuera** de Docker. Los datos sintéticos para practicar se escriben solo en archivos, nunca en la
base, para que no se mezclen con mediciones reales.

**Costo.** La recta no captura el ciclo del día (de día se seca más rápido que de noche). Por eso el
horizonte es corto (6 h) y el texto siempre dice que es una estimación.

---

### 4.11 Seguridad proporcional

**El principio.** Proteger lo que importa en este sistema: que nadie **inyecte lecturas falsas**,
**cambie la configuración** o **llegue a la base**. No hay datos personales, así que no hace falta
un sistema de cuentas.

| Amenaza | Medida | Dónde |
| --- | --- | --- |
| Alguien envía lecturas falsas | Token por nodo, guardado como hash SHA-256; `403` si el token es de otro nodo | [nodos.py](../central/web/web/nodos.py), [rutas_api.py](../central/web/web/rutas_api.py) |
| Mensajes gigantes para saturar | Límite de 4 KB | `rutas_api.py` |
| Alguien escucha el token en la red | HTTPS; el ESP32 verifica el certificado | `ca_letsencrypt.h`, nginx + certbot |
| Un nodo escribe en otra cama (MQTT) | Usuario por nodo y ACL `%u` | [acl](../central/mosquitto/config/acl) |
| Alguien cambia la configuración | PIN docente, bloqueo tras 5 intentos, token CSRF | `/configuracion` |
| Acceso directo a la base o al broker | Puertos solo en `127.0.0.1`, no estándar (13306, 11883) | `.env` y `docker-compose.yml` |
| Scripts de terceros en la página | CSP: solo recursos del mismo servidor; Chart.js y three.js locales | `static/vendor/` |
| Claves en el repositorio | `.env`, `passwd` y `config.h` fuera de git | `.gitignore` |

**Por qué sin CDN.** Además de seguridad (un CDN comprometido podría inyectar código), cargar todo
desde el propio servidor permite que el tablero funcione en una red del colegio **sin internet**.

**Costo.** El PIN es compartido entre docentes: no hay registro de *quién* cambió algo. Es una
consecuencia aceptada de no tener cuentas.

---

### 4.12 Clima exterior: referencia, no dependencia

**La decisión.** El central consulta Open-Meteo (DMC y OpenWeather opcionales) y muestra el clima de
la zona junto a cada cama. Es **referencia**, no pronóstico.

**Por qué.**
- **Separa causas.** Una cama 5 °C más caliente que el exterior indica un problema del lugar (falta
  de sombra); una cama tan caliente como el exterior indica un día caluroso.
- **Nada depende del clima.** Las alertas y el estado no lo usan. Sin internet, el tablero muestra
  «Clima exterior no disponible» y todo lo demás sigue igual.
- **No se comparan cosas distintas.** El % de la cama es una escala de la sonda; el % de suelo de
  Open-Meteo es contenido volumétrico de una celda de kilómetros. Restarlos daría un número sin
  significado: se muestran lado a lado.
- **Diferencias menores al error del sensor se muestran como «similar».** El DHT11 tiene ±2 °C; una
  diferencia de 1 °C no significa nada.
- **Solo el servidor llama a la API externa**, con caché de 20 minutos: las claves nunca llegan al
  navegador y no se gasta la cuota.

---

### 4.13 Docker y portabilidad

**La decisión.** Cuatro contenedores (`web`, `procesador`, `mosquitto`, `mariadb`) con el mismo
[docker-compose.yml](../central/docker-compose.yml) para el PC de desarrollo, el servidor y la
Raspberry Pi prevista.

**Por qué.** El destino cambió dos veces (PC → servidor → colegio). Con Docker, mover el sistema es
copiar el `.env` y levantar el `compose`, no reinstalar Python, MariaDB y Mosquitto en cada máquina.
Las imágenes base (`python:3.12-slim`, `mariadb:11.4`, `eclipse-mosquitto:2`) existen para las dos
arquitecturas (amd64 en el PC y el servidor, arm64 en la Pi), así que el mismo `compose` se construye
en cualquiera de ellas.

**Detalles pensados para la Pi y el VPS:** los registros de cada contenedor se limitan a 3 archivos
de 10 MB (no llenar la tarjeta SD), la base usa poca memoria, y los servicios se reinician solos
(`restart: unless-stopped`). Un mismo archivo sirve para la casa (puertos abiertos en la red local)
y para el servidor (puertos solo en `127.0.0.1`), cambiando solo variables del `.env`.

---

### 4.14 Diseño de las pantallas

- **Lenguaje simple, para estudiantes.** «Cama A seca: 22 % (ideal 30 % a 70 %)», «No riegues hoy».
  CQ-09 pide que el 80 % de los estudiantes entienda una cama sin explicación.
- **Semáforo de tres colores** (verde, rojo, gris) más el neutro «sin configurar». El LED del nodo
  usa el mismo código.
- **Modo kiosco** (`/tablero?kiosco=1`) para la pantalla del huerto.
- **El sitio público solo dice cosas confirmadas.** Lo que todavía no existe se presenta como meta.
  Sin fotos de primeros planos de estudiantes, coherente con la promesa de cero datos personales.

---

### 4.15 Iteración 2: preparada, no construida

**La decisión.** La nube, el historial remoto y las alertas al celular no se construyeron. Solo se
dejó el enganche:
- la interfaz [`Sincronizador`](../central/procesador/procesador/sincronizador.py), que el procesador
  ya llama en cada ciclo; hoy usa `SincronizadorNulo`, que no hace nada;
- la columna `sincronizado` en `lecturas`, `alertas` y `luz_diaria`.

En la iteración 2 bastará con escribir una clase que suba las filas con `sincronizado = 0` y las
marque con 1.

**Por qué.** Construir la nube antes de validar el nodo y las reglas habría sido trabajo sobre
supuestos (la corrosión mostró cuánto cambia todo al llegar al hardware real). Pero agregar la
columna después habría obligado a migrar tablas llenas y a decidir qué hacer con lo ya guardado.

---

## 5. Lo que nos enseñó el hardware

El cambio que más modificó el diseño no vino del software, sino de una sonda.

**Qué pasó.** La YL-69 estuvo alimentada todo el tiempo desde el 27-11. Con corriente continua, un
electrodo se corroyó por electrólisis en unos 3 días. Los iones liberados hicieron que la tierra
conduzca mejor, la lectura derivó hacia «mojado» sin riego y el sistema dio un **aviso falso** de
exceso de agua. Además, parte del tiempo el puente de voltaje estaba en 5 V y la sonda saturaba el
ADC ([hallazgo_corrosion_y_voltaje.md](hallazgo_corrosion_y_voltaje.md)).

**Lo que revela sobre la arquitectura.** El software hizo exactamente lo que debía con los datos que
recibió: la falla estaba **antes** del software. La lección es que un sistema de medición tiene que
poder representar **«este dato no es confiable»** y **«este sensor cambió»**, no solo «este es el
valor».

**Qué cambió por eso:**

| Antes | Después | Por qué |
| --- | --- | --- |
| Una calibración por nodo | **Historial de sensores**: cada período tiene su sonda, su calibración y su forma de alimentación | El % de una lectura vieja se calcula con la sonda que la midió, nunca con la de otra |
| Calibración en un sentido (más agua = menos mV) | Calibración **en los dos sentidos** | La DFRobot V2 da más mV con agua; la YL-69, menos |
| Datos malos se habrían borrado | Marcas `sensor_degradado`, `sin_alimentacion`, `manipulacion` y **tramos excluidos** | Conservar la evidencia sin que contamine alertas ni tendencias |
| La lectura no decía qué sonda midió | `suelo_sensor` en cada lectura | Separar períodos en las exportaciones y detectar cambios no registrados |
| Sonda siempre encendida | `SUELO_ALIM_GPIO`: encender solo al medir, y aviso al arrancar si va fija | 200 ms cada 5 min es < 0,1 % del tiempo con corriente |
| Calibrar en un vaso con agua | Calibrar **en la tierra de la cama**, también desde la web | En la Cama A, la tierra saturada dio ~50 % más mV que el agua |
| Probar sensores montados en el ESP32 | **Banco de pruebas** en Arduino Leonardo y lista de verificación | Separar una falla del sensor de una falla del montaje |

**Conclusión para el piloto:** sonda **capacitiva** (sin electrólisis) o industrial. Y la regla
general, que vale para cualquier sensor: **guardar crudo, registrar cada cambio, marcar en vez de
borrar**.

---

## 6. Qué pasa cuando algo falla

Una forma de comprobar que la arquitectura está bien pensada es recorrer las fallas posibles:

| Falla | Qué pasa | Qué la cubre |
| --- | --- | --- |
| Se corta el WiFi 1 hora | El nodo sigue midiendo y mostrando; guarda ~12 lecturas y las envía en orden al volver | Buffer en flash (4.1) |
| Se corta la luz del nodo | Al volver, el buffer sigue ahí; el `seq` continúa desde la NVS | Buffer y `seq` persistentes (4.1) |
| El nodo envía, el servidor guarda, pero la respuesta se pierde | El nodo reenvía; la base responde `200` (duplicada) | `UNIQUE(cama_id, seq)` (4.5) |
| Se borra la memoria del nodo y el `seq` vuelve a 0 | Las lecturas nuevas chocan con las viejas: `409` e incidencia para el docente | Detección de contador reiniciado (4.5) |
| El procesador se cae a mitad de una lectura | No envió el ACK: el broker le reenvía el aviso al volver | Sesión persistente y ACK manual (4.3) |
| El procesador está caído una hora | La web sigue recibiendo y guardando; el broker acumula los avisos | Servicios separados (4.3) |
| MariaDB se reinicia | El procesador reintenta el mismo mensaje con espera creciente | Reintentos (4.3) |
| Un sensor deja de enviar datos | A las 2 h, la cama pasa a gris | Tarea de cada minuto (4.7) |
| El DHT11 da un valor absurdo | Solo esos campos quedan inválidos; el suelo sigue sirviendo | Validez por campo (4.4) |
| Una sonda se corroe | Se registra el cambio y se marca el período; los crudos quedan | Historial de sensores y marcas (4.6, 5) |
| Se cae internet en el servidor | Solo falta el clima exterior | Clima como referencia (4.12) |
| Se cae internet en el colegio | El nodo acumula hasta ~60 h; después descarta lo más antiguo | Buffer; meta: central local híbrido (7) |

---

## 7. Lo que sigue abierto

- **Despliegue en el colegio:** Raspberry Pi con funcionamiento híbrido (usa el internet del colegio
  y, si se corta, guarda los datos hasta volver a conectarse). La arquitectura ya lo permite: el
  procesador acepta MQTT directo y el `compose` es el mismo. Falta acordar energía, ubicación de la
  pantalla y calendario.
- **Sensores definitivos:** sonda capacitiva o de acero inoxidable encendida solo al medir; BH1750
  para luz (en camino; el firmware aún no lo lee); un sensor de aire que mida bajo 0 °C (BME280 o
  SHT31).
- **Mediciones pendientes:** CQ-01 (exactitud contra pesaje de muestras) y CQ-08 (7 días sin
  reinicios), con la sonda definitiva y sin manipular la maceta.
- **Iteración 2:** nube, historial remoto y alertas al celular: la respuesta prevista al problema de
  las vacaciones.

---

## 8. Resumen

### 8.1 Los principios detrás de todas las decisiones

1. **Nadie suelta un dato hasta que el siguiente lo guardó.** Nodo → API → base → procesador.
2. **La base garantiza, el código interpreta.** Las claves únicas evitan duplicados aunque el
   código se equivoque o haya carreras.
3. **Repetir no hace daño.** Reenviar, reprocesar o recalcular da el mismo resultado (idempotencia).
4. **Lo crudo es sagrado.** Se marca, no se borra.
5. **Cada pieza puede fallar sola.** El nodo sin red, la web sin procesador, el tablero sin clima.
6. **Mejor «no sé» que un dato falso.** Sin hora no se inventa una; sin buen ajuste no hay
   tendencia; sin calibración del sensor no hay %.

### 8.2 Las decisiones en una tabla

| Decisión | Alternativa descartada | Razón principal |
| --- | --- | --- |
| Nodo autónomo con buffer en flash | Nodo que solo envía / buffer en RAM | CQ-07 y lectura en el lugar sin red |
| HTTPS del nodo al central | MQTT expuesto a internet | Un solo puerto, certificado existente, una respuesta por lectura |
| MQTT entre web y procesador | Llamadas directas o polling | Aislar fallas y no perder avisos |
| Una sola validación | Validar en cada entrada | La misma lectura vale lo mismo por cualquier camino |
| Garantías en la base (`UNIQUE`) | Revisar en el código | Sin carreras; recalcular nunca duplica |
| MariaDB | SQLite / base de series de tiempo | Dos escritores; datos relacionales; volumen pequeño |
| Crudos intocables + marcas | Corregir o borrar | Evidencia y reversibilidad |
| SSE | Polling / WebSocket / MQTT en el navegador | Un sentido, simple detrás de nginx, sin exponer el broker |
| Migraciones reversibles | Cambios manuales | Tres bases idénticas y poder deshacer |
| Configuración en la base | Solo `.env` | El docente ajusta sin tocar código |
| Regresión lineal en Python puro | Modelo de ML / numpy | Pocos datos, explicable, liviano |
| Clima como referencia | Clima en las reglas | El huerto funciona sin internet |
| Docker | Instalación directa | El destino cambió dos veces |
| Sin cuentas de usuario | Login para estudiantes | Cero datos personales |
| Nube solo como interfaz | Construirla ya | Validar primero el nodo y las reglas |
