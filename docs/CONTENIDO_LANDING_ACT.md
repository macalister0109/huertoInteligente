# Contenido de la landing page (versión actualizada, 28-11-2026)

Texto exacto de la página principal después del rediseño de copy y orden (CRO), tal como está en
`central/web/web/templates/proyecto.html` y en el simulador de `central/web/web/static/js/landing.js`.
Las secciones van en el mismo orden que en la página. La versión anterior está en `CONTENIDO_LANDING.md`.

---

## Metadatos

- **Título de la pestaña:** smartYusChaMau · Huerto inteligente del Colegio Marista Marcelino Champagnat
- **Descripción (SEO):** Convierte nuestro huerto escolar en un laboratorio vivo sin sumar carga docente. Monitoreo de bajo costo con un semáforo visual que, si se corta el internet, guarda los datos hasta volver a conectarse.

## Cabecera

- **Marca:** smartYusChaMau — Colegio Marista Marcelino Champagnat
- **Menú (con submenús):**
  - **El proyecto ▾** — Inicio · El prototipo · Equipo
  - **Camas en vivo** (enlace directo)
  - **Configuración** (enlace directo)
  - *La «Pantalla del huerto» (modo kiosco) no está en el menú público: su enlace está en Configuración → Pantalla del huerto, porque solo debe abrirse en el monitor del huerto (mide las metas CQ-02 y CQ-03).*
- **Botón:** Quiero sumarme al piloto →

---

## 1. Portada (hero)

**Insignia:** Espacio Yuschamau · La Pintana, RM · Piloto educativo marista

# Cómo transformar el huerto de nuestro colegio en un laboratorio vivo sin sumar carga a los docentes (ni perder cosechas en verano)

**smartYusChaMau** traduce la humedad del suelo, la temperatura y las horas de luz en un semáforo digital simple que cualquier estudiante entiende en segundos. Evita el riego «a ojo», alivia el trabajo diario de los profesores y protege los cultivos frente a heladas y calor extremo.

- Botón principal: **Quiero sumarme al piloto del colegio →**
- Enlace secundario: **Ver las camas reales en vivo**

*Prototipo midiendo en una sala del colegio desde noviembre de 2026 · Con el acuerdo de los docentes de Gastronomía · Si se corta el WiFi, guarda las mediciones y las reenvía*

### Simulador: «Haz la prueba tú mismo: así toma decisiones un estudiante frente a la pantalla del huerto»

Selecciona un estado para ver cómo el sistema avisa antes de que sea tarde (simulación · ver las camas reales)

Tres pestañas: **Todo bien** · **Revisar ahora** · **Sin conexión**

| Estado | Cama | Cultivo | Mensaje | Humedad del suelo | Temperatura | Luz hoy | Pie |
|---|---|---|---|---|---|---|---|
| Verde | Cama A | Tomates · zona central | ✔ Todo bien: cultivo protegido | 54 % (ideal 30 a 70 %) | 24 °C | 6,8 h | Medido hace 1 min |
| Rojo | Cama B | Tomates · zona central | ! Revisar: Cama B seca (22 %) | 22 % (ideal 30 a 70 %) | 31 °C | 7,2 h | Aviso generado en menos de 5 min |
| Gris | Cama C | Lechugas · zona central | ? Sensor sin conexión | — (sin lecturas) | — | — | Última lectura hace más de 2 h |

Notas bajo la tarjeta:

- **Verde:** humedad, temperatura y luz están en rango óptimo. Nadie riega de más.
- **Rojo:** el calor de la tarde secó la cama. El aviso aparece una sola vez mientras siga seca, evitando alertas repetitivas.
- **Gris:** el sensor lleva más de 2 horas sin enviar datos. Así nadie toma decisiones a ciegas con lecturas viejas.

---

## 2. El problema

## El valor educativo de un huerto muere cuando las plantas no sobreviven al calendario escolar

Todos los huertos escolares parten con entusiasmo en primavera, pero chocan contra cuatro muros reales en nuestra comunidad:

### La trampa del riego «a ojo» — **33 %** y **32 %**
Regar por intuición falla por dos frentes: entre quienes perdieron plantas en la pandemia, el 33 % lo atribuye al exceso de agua y el 32 % a la falta de riego. Sin medir la humedad real de la tierra, cada riego es una apuesta.

*Fuente: Encuesta de Trees.com (enero de 2022) a 1.250 adultos de EE. UU., sobre plantas de interior que murieron durante la pandemia: evidencia indirecta para un huerto escolar.*

### Docentes con sobrecarga
Quien coordina el huerto lo suma a sus horas de clase, muchas veces sin formación agrícola previa. Revisar cama por cama todos los días es insostenible para un profesor solo.

### Heladas, calor extremo y enero vacío
En La Pintana y la Región Metropolitana, las heladas de invierno y el calor de verano golpean los cultivos. Las vacaciones de verano coinciden con la máxima demanda de riego, cuando no hay nadie en el colegio.

### Datos que se pierden en el cuaderno
Sin un registro continuo de humedad, temperatura y luz, el huerto se reduce a una tarea mecánica en vez de un espacio científico para observar, medir y formular hipótesis.

> ### ¿Por qué no comprar una estación meteorológica comercial?
> Una estación básica de temperatura interior y exterior cuesta **$71.990**, y una estación ultrasónica como la Ambient Weather WS-5050 llega a **$743.990**. Ambas miden el aire, no la humedad del suelo de cada cama, y muestran pantallas pensadas para adultos, no para un curso. Necesitábamos una solución sencilla, de bajo costo, replicable y pensada para la sala de clases.
>
> *Precios publicados en Lider.cl el 28 de noviembre de 2026 (Estación meteorológica DreamSky con termómetro interior y exterior; Ambient Weather WS-5050, agotada en esa fecha).*

---

## 3. La solución

## Tecnología de bajo costo con pedagogía de la sencillez marista

Inspirados en el espíritu de familia y el amor al trabajo de San Marcelino Champagnat, **smartYusChaMau** instala un pequeño nodo **ESP32** en cada cama de cultivo. Vigila el suelo, el aire y la luz, y traduce los datos en colores e instrucciones directas que cualquier estudiante entiende sin manuales.

### Humedad del suelo en tiempo real — *Prioridad máxima · HU-01 y HU-02*
Adiós al riego por intuición. Muestra la última lectura de cada cama con su hora exacta. Si el suelo se seca o se encharca, alerta en menos de 5 minutos y no repite el aviso mientras la condición continúe.

### Escudo contra temperatura extrema — *HU-03*
Detecta riesgo de helada matinal o calor peligroso en verano (por ejemplo, más de 36 °C por más de 30 minutos) y entrega una orden clara al curso: «Cubre la planta» o «Dale sombra».

### Horas de luz directa por cultivo — *HU-04*
Compara las horas de sol recibidas cada día con lo que exige cada especie (por ejemplo, 6 h para el tomate), ayudando a decidir la mejor ubicación del patio.

**Nota técnica:** el prototipo 1 utiliza una sonda de humedad de suelo calibrada y un sensor DHT11 de temperatura y humedad del aire (ideales para aprender). Para la versión escalable queremos incorporar un sensor de aire **BME280**, uno de luz **BH1750** y alimentación con **paneles solares** para no depender de la red eléctrica.

---

## 4. Hoja de ruta

## Cómo crece y se implementa el proyecto: dos etapas claras

### 1. Visualización local en el huerto
**Hoy, en el prototipo activo:** un nodo ESP32 en una maceta de tomates envía mediciones cada 30 segundos por WiFi a nuestro servidor. El sitio las despliega en «Camas en vivo» y en la pantalla del huerto con tarjetas de colores (ver cómo lo construimos).

**Meta para la implementación en el colegio:** un nodo en cada cama de cultivo y un equipo central en el mismo colegio (Raspberry Pi con broker MQTT), funcionando de forma **híbrida**: usa el internet del colegio y, si la conexión se corta, guarda los datos hasta volver a conectarse.

*Ya funciona en el prototipo:* tendencia de secado y tiempo estimado hasta el próximo riego (regresión lineal), y contraste con el clima de la zona.

### 2. Nube, historial pedagógico y alertas móviles
Sincronización en la nube con respaldo automático, historial de datos para las clases de Ciencias y Matemáticas, y alertas en el celular del docente para cuidar el huerto los fines de semana y durante las vacaciones de verano.

---

## 5. Montaje del prototipo (#prototipo)

## No es una idea en papel: ya está midiendo dentro del colegio

El prototipo mínimo viable (PMV) se armó el 27 de noviembre de 2026 con piezas de bajo costo. Como todo buen piloto, partimos validando en una maceta de tomates del huerto del colegio, que hoy mide día y noche en una sala. Así lo construimos y corregimos:

1. **Armado sobre la mesa** — Una placa ESP32 conectada a una protoboard con el sensor DHT11 (temperatura y humedad del aire) y el módulo de la sonda de suelo YL-69. Todo con piezas de bajo costo. *(foto: prototipo-1-armado.webp)*
2. **Primera prueba: la sonda al aire** — La pantalla OLED muestra 24 °C, 61 % de humedad del aire y el suelo en 0 % «SECO». Así medimos el punto «seco» de la calibración. *(foto: prototipo-2-sonda-al-aire.webp)*
3. **A la maceta de tomates** — Enterramos la sonda junto a las plantas de tomate de una maceta del huerto del colegio. La pantalla saltó a 100 % «AGUA» (más abajo contamos por qué). *(foto: prototipo-3-maceta.webp)*
4. **Conectado a internet** — «WiFi OK» y la hora tomada de internet. Cada 30 segundos el nodo envía su medición al sitio por una conexión segura (HTTPS). *(foto: prototipo-4-wifi.webp)*
5. **Sin perder mediciones** — «Pend» cuenta las mediciones que el nodo guarda en su memoria mientras esperan ser enviadas. Si se corta el WiFi, las reenvía al volver la conexión. *(foto: prototipo-5-pendientes.webp)*
6. **Instalado en una sala del colegio** — Conectado a un cargador USB, el prototipo mide de día y de noche, y sus datos se ven en «Camas en vivo». *(foto: prototipo-6-sala.webp)*

> ### Lo que aprendimos en terreno: calibrar con la tierra real
> Calibramos la sonda primero con un vaso de agua, pero la tierra húmeda de la maceta dio una señal todavía más «mojada» que el agua sola, y la pantalla marcaba siempre 100 %. En lugar de detenernos, programamos la recalibración desde la web, sin desconectar la placa y recalculando las mediciones ya guardadas. La calibración definitiva la haremos con la tierra de la maceta saturada de agua.

Botón: **Ver las mediciones reales en vivo →**

---

## 6. Metas de calidad

## Compromisos de calidad que se miden, no se prometen

Cada meta tiene una prueba definida en la documentación de ingeniería del proyecto:

| Meta | Valor | Descripción |
|---|---|---|
| CQ-02 | **< 5 min** | desde una lectura fuera de rango hasta el aviso en pantalla: **a tiempo para actuar en la misma clase** |
| CQ-03 | **≤ 10 s** | desde la medición del sensor hasta la pantalla del huerto: **lo que ven los estudiantes es lo que pasa ahora** |
| CQ-09 | **≥ 80 %** | de los estudiantes entiende el estado de una cama sin explicación previa: **sin manuales ni capacitación** |
| Privacidad | **0** | datos personales: el sistema solo mide variables ambientales, sin cuentas de estudiantes: **nada que resguardar sobre los alumnos** |

---

## 7. Equipo (#equipo)

## El equipo detrás del código y los sensores

Somos estudiantes del **Magíster en Ingeniería en Informática de la Universidad Andrés Bello**, perfeccionando nuestro oficio como futuros maestros de la informática. Este sistema nació como nuestro **Proyecto Integrador de Ingeniería de Software**, pero lo diseñamos con una convicción clara: poner lo que aprendemos en posgrado al servicio real del colegio, con piezas de bajo costo y un diseño que cualquier comunidad escolar pueda replicar.

| Personas | Rol | Descripción |
|---|---|---|
| Macarena Jamett | Internet de las cosas (IoT) | Sensores, nodo ESP32 y su conexión con el sitio. |
| Juan Pablo Moreno, Mayron Orellana y Gastón Escanilla | Gestión y análisis de datos | Datos del huerto, tendencias y su uso para decidir. |

### Articulación con el colegio
Los docentes de la especialidad de Gastronomía están de acuerdo con la iniciativa. Además, este año hay un proyecto interespecialidad para potenciar el espacio Yuschamau, y smartYusChaMau busca aportar a esa mejora.

### ¿Por qué «smartYusChaMau»?
Partió como «Huerto inteligente», pasó a «Huerto inteligente educacional ambiental» y evolucionó a **smartYusChaMau**: «YusChaMau» por el espacio del colegio, que se llama Yuschamau, y «smart» por la inteligencia aplicada al aprendizaje.

---

## 8. Formulario (#sumate)

## Hagamos que el espacio Yuschamau florezca con ciencia y comunidad

Ya construimos el prototipo y la plataforma web. Ahora necesitamos tu mirada desde el aula, la gestión directiva o la familia para llevarlo a las camas reales del huerto.

Campos:
- Nombre completo
- Estamento en la comunidad: Docente · Directivo · Estudiante · Apoderado
- Correo electrónico
- Comentario, idea o propuesta de cultivo *(opcional)*

Botón: **Quiero sumarme al piloto smartYusChaMau →**

*Tus datos se envían únicamente por correo al equipo del piloto para coordinar contigo. Este sitio no los guarda.*

Mensaje de confirmación: **¡Gracias por sumarte!** Recibimos tu solicitud. El equipo del proyecto te escribirá pronto a [correo del visitante]. Si tienes dudas, escríbenos a [correo del piloto].

---

## Pie de página (sin menú)

**smartYusChaMau** — Monitoreo de bajo costo de humedad del suelo, temperatura y luz para el huerto escolar.

- **Piloto:** Espacio Yuschamau · Colegio Marista Marcelino Champagnat · La Pintana, Región Metropolitana, Chile
- **Proyecto académico:** Proyecto Integrador de Ingeniería de Software · Magíster en Ingeniería en Informática, Universidad Andrés Bello · 2026
- **Equipo:** Macarena Jamett, Juan Pablo Moreno, Mayron Orellana y Gastón Escanilla
