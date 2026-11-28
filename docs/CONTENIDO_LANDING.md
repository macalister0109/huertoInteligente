# Contenido de la landing page (huerto.mjvirtual.cl)

Texto exacto de la página principal, tal como está en
`central/web/web/templates/proyecto.html` y en el simulador de
`central/web/web/static/js/landing.js`. Las secciones van en el mismo orden que en la página.

---

## Metadatos

- **Título de la pestaña:** smartYusChaMau · Huerto inteligente del Colegio Marista Marcelino Champagnat
- **Descripción (SEO):** Monitoreo de bajo costo de humedad del suelo, temperatura y luz para el huerto escolar del Colegio Marista Marcelino Champagnat, La Pintana.

## Cabecera

- **Marca:** smartYusChaMau — Colegio Marista Marcelino Champagnat
- **Menú:** Inicio · El prototipo · Equipo · Camas en vivo · Pantalla del huerto · Configuración
- **Botón:** Quiero sumarme

---

## 1. Portada (hero)

**Insignia:** Colegio Marista Marcelino Champagnat · La Pintana, RM · IoT educativo

# Deja de regar «a ojo» en La Pintana: transforma nuestro huerto escolar en un laboratorio vivo con datos en tiempo real.

**smartYusChaMau** traduce la humedad del suelo, la temperatura y las horas de luz en alertas simples que nuestros estudiantes entienden en segundos, alivia la carga de los docentes y protege los cultivos frente al clima extremo de la Región Metropolitana.

- Botón principal: **Quiero sumarme al piloto del colegio →**
- Enlace secundario: **Ver las camas en vivo**

*Tecnología de bajo costo · Sencillez marista al servicio del aprendizaje*

### Simulador: «Así se ve una cama en la pantalla del huerto» (simulación · ver las camas reales)

Tres pestañas: **Todo bien** · **Revisar** · **Sin conexión**

| Estado | Cama | Cultivo | Mensaje | Humedad del suelo | Temperatura | Luz hoy | Pie |
|---|---|---|---|---|---|---|---|
| Verde | Cama A | Tomates · zona central | ✔ Todo bien | 54 % (ideal 30 a 70 %) | 24 °C | 6,8 h | Medido hace 1 min |
| Rojo | Cama B | Tomates · zona central | ! Revisar: humedad 22 % | 22 % (ideal 30 a 70 %) | 31 °C | 7,2 h | Aviso generado en menos de 5 min |
| Gris | Cama C | Lechugas · zona central | ? Sensor sin conexión | — (sin lecturas) | — | — | Última lectura hace más de 2 h |

Notas bajo la tarjeta:

- **Verde:** la humedad, la temperatura y la luz están dentro del rango del cultivo.
- **Rojo:** el calor de la tarde secó la cama. Aparece el aviso «Cama B seca: 22 % (ideal 30 % a 70 %)», una sola vez mientras siga seca.
- **Gris:** el sensor lleva más de 2 horas sin enviar datos. Así nadie toma decisiones con lecturas viejas.

---

## 2. El problema

## El valor educativo de un huerto muere cuando las plantas no sobreviven

Los huertos escolares fallan por razones conocidas. Estas son las que el proyecto quiere resolver en nuestro colegio.

### La trampa del riego a ojo — **33 %** y **32 %**
Entre quienes empezaron a cuidar plantas en la pandemia y perdieron alguna, el 33 % lo atribuye al exceso de agua y el 32 % a la falta de riego. El error ocurre en los dos sentidos: solo medir la humedad real del suelo permite decidir.

*Fuente: Encuesta de Trees.com (enero de 2022) a 1.250 adultos de EE. UU., sobre plantas de interior que murieron durante la pandemia: evidencia indirecta para un huerto escolar.*

### Docentes con más carga
Quien coordina el huerto lo suma a su trabajo académico, a menudo sin formación agrícola previa, y tiene que revisar cada cama a diario.

### Heladas, calor y vacaciones
En la Región Metropolitana, las heladas de invierno y el calor de verano ponen en riesgo los cultivos. Las vacaciones de verano coinciden con la mayor demanda de riego, cuando no hay nadie en el colegio.

### Datos que se pierden
Sin un registro de humedad, temperatura y luz, el huerto se vuelve una tarea mecánica en vez de un espacio para observar, medir y formular hipótesis.

---

## 3. La solución

## Tecnología de bajo costo con pedagogía de la sencillez

Con el espíritu de familia y el amor al trabajo de San Marcelino Champagnat, **smartYusChaMau** pone un pequeño equipo **ESP32** en cada cama de cultivo. Mide el suelo, el aire y la luz, y muestra el estado de cada cama en una pantalla en el huerto, con colores y frases que cualquier estudiante entiende.

*Nota técnica:* El prototipo 1 usa una sonda de humedad de suelo calibrada y un sensor DHT11 de temperatura y humedad del aire. Son sensores básicos, pensados para aprender. Para una versión más profesional queremos sumar un sensor de aire **BME280** y uno de luz **BH1750**, y alimentar los nodos con **paneles solares** para no depender de la red eléctrica.

### Humedad del suelo — *Prioridad máxima · HU-01 y HU-02*
La última lectura de cada cama, con su hora. Si el suelo se seca o se encharca, el aviso aparece en menos de 5 minutos y no se repite mientras la condición siga.

### Temperatura extrema — *HU-03*
Riesgo de helada en la mañana o calor excesivo en verano (por ejemplo, más de 36 °C por más de 30 minutos), con una instrucción clara: «Cubre la planta» o «Dale sombra».

### Horas de luz directa — *HU-04*
Las horas de luz de cada día comparadas con lo que necesita el cultivo (por ejemplo, 6 h para el tomate), para decidir el mejor lugar del patio.

---

## 4. Hoja de ruta

## Cómo crece el proyecto: dos iteraciones

### 1. Visualización local en el huerto
**Hoy, en el prototipo mínimo viable:** un nodo ESP32 en una maceta de tomates envía sus mediciones cada 30 segundos por WiFi a un servidor en internet. El sitio las muestra en «Camas en vivo» y en la pantalla del huerto, con tarjetas de colores (ver cómo lo construimos).

**Meta para el colegio:** un nodo en cada cama y un equipo central en el mismo colegio (Raspberry Pi con broker MQTT), para que la pantalla del huerto **funcione sin internet** en el trabajo diario de los estudiantes en clases.

*Ya funciona en el prototipo:* tendencia de secado y estimación del tiempo hasta el próximo riego (regresión lineal), y comparación con el clima de la zona.

### 2. Nube, historial y alertas móviles
Sincronización en la nube con respaldo, historial para analizar datos en ciencias y matemáticas, y alertas en el celular del docente para cuidar el huerto los fines de semana y en las vacaciones de verano.

---

## 5. El prototipo (#prototipo)

## Así construimos el primer prototipo

El prototipo mínimo viable (PMV) se armó el 27 de noviembre de 2026 con piezas de bajo costo. Como es un piloto, no partimos por una cama completa: usamos una maceta de tomates del huerto del colegio, que hoy está en una sala. Estos son los pasos, incluido lo que tuvimos que corregir.

1. **Armado sobre la mesa** — Una placa ESP32 conectada a una protoboard con el sensor DHT11 (temperatura y humedad del aire) y el módulo de la sonda de suelo YL-69. Todo con piezas de bajo costo. *(foto: prototipo-1-armado.webp)*
2. **Primera prueba: la sonda al aire** — Con la pantalla OLED conectada, el nodo muestra 24 °C, 61 % de humedad del aire y el suelo en 0 % «SECO». Así medimos el punto «seco» de la calibración. *(foto: prototipo-2-sonda-al-aire.webp)*
3. **A la maceta de tomates** — Tomamos una maceta del huerto del colegio y enterramos la sonda junto a las plantas de tomate. La pantalla pasó a 100 % «AGUA» (más abajo contamos por qué). *(foto: prototipo-3-maceta.webp)*
4. **Conectado a internet** — «WiFi OK» y la hora tomada de internet. Cada 30 segundos el nodo envía su medición al sitio por una conexión segura (HTTPS). *(foto: prototipo-4-wifi.webp)*
5. **Sin perder mediciones** — «Pend» cuenta las mediciones que el nodo guardó en su memoria mientras esperan ser enviadas. Si se corta el WiFi, las reenvía después. *(foto: prototipo-5-pendientes.webp)*
6. **Instalado en una sala del colegio** — El prototipo quedó en una sala del colegio, conectado a un cargador USB. Mide de día y de noche, y sus datos se ven en «Camas en vivo». *(foto: prototipo-6-sala.webp)*

> ### Lo que aprendimos: calibrar con la tierra real
> Calibramos la sonda con un vaso de agua, pero la tierra húmeda de la maceta dio una señal todavía más «mojada» que el agua sola. Resultado: la pantalla marcaba siempre 100 %. Ahora el sitio permite recalibrar la sonda desde la web, sin desconectar la placa, y recalcular las mediciones ya guardadas. La calibración definitiva la haremos con la tierra de la maceta saturada de agua.

Botón: **Ver las mediciones en vivo →**

---

## 6. Equipo (#equipo)

## Quiénes somos

Somos estudiantes del **Magíster en Ingeniería en Informática de la Universidad Andrés Bello**, y este prototipo es nuestro trabajo para la asignatura **Proyecto Integrador de Ingeniería de Software**. Una persona se encarga de la parte IoT (los sensores y el nodo que mide en la sala) y tres, de la gestión y el análisis de los datos y sus tendencias.

| Persona | Rol | Descripción |
|---|---|---|
| Macarena Jamett | Internet de las cosas (IoT) | Sensores, nodo ESP32 y su conexión con el sitio. |
| Juan Pablo Moreno | Gestión y análisis de datos | Datos del huerto, tendencias y su uso para decidir. |
| Mayron Orellana | Gestión y análisis de datos | Datos del huerto, tendencias y su uso para decidir. |
| Gastón Escanilla | Gestión y análisis de datos | Datos del huerto, tendencias y su uso para decidir. |

### Con el colegio
Los profesores de la especialidad de Gastronomía del colegio están de acuerdo con el proyecto. Además, este año hay un proyecto interespecialidad para mejorar el espacio Yuschamau, y smartYusChaMau busca aportar a esa mejora.

### ¿Por qué «smartYusChaMau»?
El proyecto partió como «Huerto inteligente» y después fue «Huerto inteligente educacional ambiental». Al final quedó como **smartYusChaMau**: «YusChaMau» por el espacio del colegio, que se llama Yuschamau, y «smart» por inteligente.

---

## 7. Metas de calidad

## Metas de calidad que se miden, no se prometen

Cada meta tiene una prueba definida en la documentación del proyecto.

| Meta | Valor | Descripción |
|---|---|---|
| CQ-02 | **< 5 min** | desde una lectura fuera de rango hasta el aviso en pantalla |
| CQ-03 | **≤ 10 s** | desde la medición del sensor hasta la pantalla del huerto |
| CQ-09 | **≥ 80 %** | de los estudiantes entiende el estado de una cama sin explicación previa |
| Privacidad | **0** | datos personales: el sistema solo mide variables ambientales, sin cuentas de estudiantes |

---

## 8. Formulario (#sumate)

## Hagamos que el huerto del Marcelino Champagnat florezca con ciencia y comunidad

Validemos juntos el prototipo piloto, ajustado al clima de La Pintana, a nuestro calendario escolar y a los cultivos de nuestros estudiantes.

Campos:
- Nombre completo
- Estamento: Docente · Directivo · Estudiante · Apoderado
- Correo electrónico
- Comentario o propuesta de cultivo *(opcional)*

Botón: **Unirme al proyecto piloto smartYusChaMau**

*Tus datos se envían solo por correo al equipo del piloto para contactarte. Este sitio no los guarda.*

Mensaje de confirmación: **¡Gracias por sumarte!** Recibimos tu solicitud. El equipo del proyecto te escribirá a [correo del visitante]. Si tienes dudas, escribe a [correo del piloto].

---

## Pie de página

**smartYusChaMau** · Colegio Marista Marcelino Champagnat · La Pintana, Región Metropolitana, Chile
