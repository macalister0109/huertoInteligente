# Contenido de la landing page (versión actualizada, 28-11-2026)

Texto exacto de la página principal después del segundo ajuste de copy y orden (CRO), tal como está en
`central/web/web/templates/proyecto.html` y en el simulador de `central/web/web/static/js/landing.js`.
Las secciones van en el mismo orden que en la página. Al final está el microcopy de «Camas en vivo»
(`tablero.html` y `tablero.js`). La versión anterior está en `CONTENIDO_LANDING.md`.

Regla: todo lo que dice la página es verificable en el proyecto. Lo que todavía no existe se marca como
meta o próxima etapa.

---

## Metadatos

- **Título de la pestaña:** smartYusChaMau · Huerto inteligente del Colegio Marista Marcelino Champagnat
- **Descripción (SEO):** Convierte nuestro huerto escolar en un laboratorio vivo sin sumar carga docente. Monitoreo de bajo costo con un semáforo visual que, si se corta el internet, guarda los datos hasta volver a conectarse.

## Cabecera

- **Marca:** smartYusChaMau — Colegio Marista Marcelino Champagnat
- **Menú (submenús, para no abrumar al visitante):**
  - **El proyecto ▾**: cada opción lleva una línea de ayuda.
    - Inicio: «Qué es smartYusChaMau»
    - Cómo funciona: «Suelo y temperatura en un semáforo» (#solucion)
    - El prototipo: «Cómo lo armamos, paso a paso y con fotos» (#prototipo)
    - Hoja de ruta: «Lo que funciona hoy y la próxima etapa» (#ruta)
    - Equipo: «Quiénes lo desarrollamos» (#equipo)
  - **Camas en vivo** (enlace directo: la acción principal para ver los datos)
  - **🔒 Configuración** (al final y más discreta, porque es para el equipo del proyecto, con PIN)
  - *La «Pantalla del huerto» (modo kiosco) no está en el menú: su enlace está en Configuración → Pantalla del huerto, porque solo debe abrirse en el monitor del huerto (mide las metas de reacción y lectura instantánea).*
- **Botón:** Sumarme al piloto →

---

## 1. Portada (hero)

**Insignia:** Espacio Yuschamau · La Pintana · Prototipo activo desde noviembre de 2026

# Cómo convertir el huerto de nuestro colegio en un laboratorio vivo sin sumar carga a los docentes (ni perder las plantas en enero)

**smartYusChaMau** mide la humedad del suelo y la temperatura (y, en la próxima etapa, las horas de sol) y las traduce en un semáforo digital que cualquier estudiante entiende sin manuales. Si se corta el WiFi, guarda las mediciones y las reenvía. Adiós al riego «a ojo».

- Botón principal: **Quiero participar en el piloto →**
- Enlace secundario: **Ver las mediciones reales en vivo →**

*Prototipo activo en el colegio · Con el acuerdo de los docentes de Gastronomía · Formulario de 4 campos, uno opcional*

### Simulador: «Simulación interactiva: así decide un estudiante frente a la pantalla del huerto»

Elige un estado y mira qué le indica la tarjeta. Son datos de ejemplo; las mediciones reales están en Camas en vivo.

Tres pestañas: **Todo bien** · **Revisar ahora** · **Sin conexión**

| Estado | Cama | Cultivo | Etiqueta | Acción | Humedad del suelo | Temperatura | Horas de luz hoy | Pie |
|---|---|---|---|---|---|---|---|---|
| Verde | Cama A | Tomates · zona central | TODO BIEN · CULTIVO PROTEGIDO | ✔ No hace falta regar ahora | 54 % (ideal 30–70 %) | 24 °C | 6,8 h | Medido hace 1 min |
| Rojo | Cama B | Tomates · zona central | ACCIÓN NECESARIA · CAMA B SECA (22 %) | ! Regar esta cama ahora | 22 % (ideal 30–70 %) | 31 °C | 7,2 h | Aviso generado en menos de 5 min |
| Gris | Cama C | Lechugas · zona central | SIN LECTURA RECIENTE | ? Revisar el sensor o el WiFi antes de regar | — (sin lecturas) | — | — | Última lectura hace más de 2 h |

Notas bajo la tarjeta:

- **Verde:** humedad, temperatura y luz están en rango óptimo. Nadie riega de más.
- **Rojo:** el calor de la tarde secó la cama. El aviso aparece una sola vez mientras siga seca, evitando alertas repetitivas.
- **Gris:** el sensor lleva más de 2 horas sin enviar datos. Así nadie toma decisiones a ciegas con lecturas viejas.

---

## 2. El problema

## El valor educativo de un huerto muere cuando las plantas no sobreviven al calendario escolar

Todos los huertos escolares parten con entusiasmo en primavera, pero chocan contra cuatro muros reales en nuestra comunidad:

### Heladas, calor extremo y enero vacío
En La Pintana y la Región Metropolitana, las heladas de invierno y el calor de verano golpean los cultivos. Las vacaciones de verano coinciden con la máxima demanda de riego, cuando no hay nadie en el colegio.

### Docentes con sobrecarga
Quien coordina el huerto lo suma a sus horas de clase, muchas veces sin formación agrícola previa. Revisar cama por cama todos los días es insostenible para un profesor solo.

### El riesgo del riego «a ojo» — **33 %** y **32 %**
Regar por intuición falla por dos frentes: entre quienes perdieron plantas en la pandemia, el 33 % lo atribuye al exceso de agua y el 32 % a la falta de riego. Sin medir la humedad real de la tierra, cada riego es una apuesta.

*Fuente: Encuesta de Trees.com (enero de 2022) a 1.250 adultos de EE. UU., sobre plantas de interior que murieron durante la pandemia: evidencia indirecta para un huerto escolar.*

### Datos que se pierden en el cuaderno
Sin un registro continuo de humedad, temperatura y luz, el huerto se reduce a una tarea mecánica en vez de un espacio científico para observar, medir y formular hipótesis.

> ### ¿Por qué no comprar una estación meteorológica comercial?
> Una estación básica de temperatura interior y exterior cuesta **$71.990**, y una estación ultrasónica como la Ambient Weather WS-5050 llega a **$743.990**. Ambas miden el aire, no la humedad del suelo de cada cama, y muestran pantallas pensadas para adultos, no para un curso. Necesitábamos una solución sencilla, de bajo costo, replicable y pensada para la sala de clases.
>
> *Precios publicados en Lider.cl el 28 de noviembre de 2026 (Estación meteorológica DreamSky con termómetro interior y exterior; Ambient Weather WS-5050, agotada en esa fecha).*

---

## 3. La solución (#solucion)

## Tecnología de bajo costo con pedagogía de la sencillez marista

Inspirados en el espíritu de familia y el amor al trabajo de San Marcelino Champagnat, **smartYusChaMau** pone un pequeño nodo **ESP32** en cada cama de cultivo: vigila el suelo y el aire, y traduce los datos en colores e instrucciones directas que cualquier estudiante entiende sin manuales. Lo que gana el aula:

### Humedad real del suelo — *Ya funciona en el prototipo*
Se acabó regar por intuición: cada cama muestra su humedad con la hora exacta de la medición. Si el suelo se seca o se encharca, aparece un aviso (meta: en menos de 5 minutos) que no se repite mientras la condición continúe.

### Escudo térmico — *Ya funciona en el prototipo*
Ante riesgo de helada matinal o calor peligroso en verano (por ejemplo, más de 36 °C por más de 30 minutos), la tarjeta le da al curso una orden clara: «Cubre la planta» o «Dale sombra».

### Horas de sol por especie — *Programado · falta el sensor de luz*
Compara las horas de sol de cada día con lo que necesita cada especie (por ejemplo, 6 h para el tomate), para elegir el mejor lugar del patio. Se activa al instalar el sensor de luz de la próxima etapa.

---

## 4. Montaje del prototipo (#prototipo)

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

## 5. Hoja de ruta (#ruta)

## Cómo crece y se implementa el proyecto: dos etapas claras

### 1. Hoy: prototipo 1 activo
- ✔ Un nodo **ESP32** con una sonda de humedad de suelo y un sensor **DHT11** (temperatura y humedad del aire), en una maceta de tomates.
- ✔ Envía una medición cada 30 segundos por **HTTPS** a nuestro servidor. Si se corta el WiFi, las guarda en una cola local y las reenvía al volver la conexión.
- ✔ Tarjetas de colores en «Camas en vivo», con gráficos e historial descargable para las clases.
- ✔ Tendencia de secado y tiempo estimado hasta el próximo riego (**regresión lineal**), y contraste con el clima de la zona.

### 2. Próxima etapa en el colegio
- → Un nodo en cada cama de cultivo.
- → Un equipo central en el mismo colegio (**Raspberry Pi** con broker MQTT), funcionando de forma **híbrida**: usa el internet del colegio y, si la conexión se corta, guarda los datos hasta volver a conectarse.
- → Sensores **BME280** (aire) y **BH1750** (luz), y alimentación con **paneles solares** para no depender de la red eléctrica.
- → Respaldo en la nube y alertas en el celular del docente para cuidar el huerto los fines de semana y en las vacaciones de verano.

---

## 6. Metas de calidad

## Compromisos de calidad que se miden, no se prometen

Cada meta tiene una prueba definida en la documentación de ingeniería del proyecto:

| Etiqueta visible | Valor | Descripción | Meta interna (no se muestra) |
|---|---|---|---|
| Reacción en clase | **< 5 min** | desde una lectura fuera de rango hasta el aviso en pantalla: **a tiempo para actuar en la misma clase** | CQ-02 |
| Lectura instantánea | **≤ 10 s** | desde la medición del sensor hasta la pantalla del huerto: **lo que ven los estudiantes es lo que pasa ahora** | CQ-03 |
| Cero manuales | **≥ 80 %** | de comprensión: los estudiantes entienden el estado de una cama sin explicación previa: **sin manuales ni capacitación** | CQ-09 |
| Privacidad total | **0** | datos personales: el sistema solo mide variables ambientales, sin cuentas de estudiantes: **nada que resguardar sobre los alumnos** | — |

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

Ya construimos el prototipo y la plataforma web. Ahora necesitamos tu mirada para llevarlo a las camas reales del huerto. Según tu rol, sumarte significa:

- **Docentes:** usar los datos del huerto en sus clases.
- **Directivos:** apoyar que el sistema crezca a más camas del huerto.
- **Estudiantes y apoderados:** proponer cultivos e ideas.

Campos:
- Nombre completo
- Estamento en la comunidad: Docente · Directivo · Estudiante · Apoderado
- Correo electrónico
- Comentario, idea o propuesta de cultivo *(opcional)*

Botón: **Quiero ser parte del piloto smartYusChaMau →**

*🔒 Tus datos van en un correo directo al equipo del piloto, solo para coordinar contigo. Este sitio no guarda datos personales.*

Mensaje de confirmación: **¡Gracias por sumarte!** Recibimos tu solicitud. El equipo del proyecto te escribirá pronto a [correo del visitante]. Si tienes dudas, escríbenos a [correo del piloto].

---

## Pie de página (sin menú)

**smartYusChaMau** — Monitoreo de bajo costo de humedad del suelo, temperatura y luz para el huerto escolar.

- **Piloto:** Espacio Yuschamau · Colegio Marista Marcelino Champagnat · La Pintana, Región Metropolitana, Chile
- **Proyecto académico:** Proyecto Integrador de Ingeniería de Software · Magíster en Ingeniería en Informática, Universidad Andrés Bello · 2026
- **Equipo:** Macarena Jamett, Juan Pablo Moreno, Mayron Orellana y Gastón Escanilla

---

## Anexo: microcopy de «Camas en vivo» (/tablero)

### Encabezado

# Camas en vivo · Huerto del colegio

Lecturas directas de los sensores de cada cama. Si una tarjeta pasa a rojo, actúa según la indicación; si está en verde, las plantas están protegidas.

**Indicador de conexión** (según la medición más reciente de todas las camas):

| Situación | Texto |
|---|---|
| Última medición hace 5 min o menos | ● En vivo · Actualizado hace [tiempo] (el nodo envía cada 30 s) |
| Entre 5 min y 2 h | ● Con retraso · Última medición hace [tiempo] |
| Más de 2 h | ● Sin señal reciente · Última medición hace [tiempo]. Si el nodo perdió el WiFi, guarda las mediciones y las envía al reconectarse |

### Tarjetas

Los colores y mensajes los calcula el procesador; la página solo agrega la etiqueta y la acción.

| Color | Etiqueta | Línea principal | Acción |
|---|---|---|---|
| Verde | TODO BIEN · CULTIVO PROTEGIDO | ✔ No hace falta regar ahora | — |
| Rojo | ACCIÓN NECESARIA | ! Mensaje del procesador (p. ej. «Revisar: humedad 22 %») | Según el aviso abierto: seco → «Regar esta cama ahora»; exceso de agua → «No regar hoy: la tierra tiene exceso de agua»; helada → «Cubre la planta»; calor → «Dale sombra y revisa la humedad»; poca luz → «Considera moverla a un lugar con más sol». Debajo: «Este aviso no se repite mientras la condición continúe.» |
| Gris | SIN LECTURA RECIENTE | ? «Sin lecturas» o «Sensor de … sin conexión» | Revisa el sensor o la conexión WiFi antes de regar (no decidas a ciegas) |
| Azul | FALTA CONFIGURAR EL CULTIVO | ⚙ Configura un cultivo para activar las alertas | — |

- **Valores:** Humedad del suelo · Temperatura · Horas de luz hoy, cada uno con su rango ideal debajo (p. ej. «ideal 30–70 %», «mín. 6,0 h»).
- **Tendencia** (si hay datos): «↘ Suelo: Secándose lento» y la estimación hasta el mínimo.
- **Pie:** «Medido hace 1 min (14:32)»; en gris, «Último dato válido: hace 3 h (11:20)». Luego «Equipo desconectado» si corresponde, y «Ver gráficos».

### Leyenda (al pie)

- ✔ **Verde:** todo en rango; nadie riega de más.
- ! **Rojo:** hay que actuar hoy; la tarjeta dice qué hacer.
- ? **Gris:** más de 2 h sin datos; revisar a mano antes de decidir.
