# Caja del nodo y protector solar

Piezas para imprimir en 3D. El nodo (ESP32 en su placa base) va en la caja, montada en un tubo o
estaca de **20 mm**. Bajo la caja, en el mismo tubo, va el **protector solar**, una pila de platos
blancos con el sensor de aire (DHT11) adentro, para que el sol no caliente el sensor y la
temperatura sea la del aire.

![Render del conjunto: caja, protector solar y tubo](render_caja_protector_tubo.webp)

Para verlos en 3D, girarlos y ver la vista explosionada: página **Modelos 3D** del sitio
(`/modelos`).

## Piezas

Medidas sacadas de los STL (mm, largo × ancho × alto del archivo, en la orientación de impresión).

| Archivo | Pieza | Medidas | Cantidad | Material sugerido |
| --- | --- | --- | --- | --- |
| `caja_base.stl` | Base de la caja, con la abrazadera del tubo | 83 × 143,6 × 53 | 1 | PETG o ASA |
| `caja_tapa.stl` | Tapa | 83 × 118 × 5,2 | 1 | PETG o ASA |
| `escudo_sombrero.stl` | Sombrero del protector, con el brazo al tubo | 121,6 × 80 × 38 | 1 | PETG o ASA blanco |
| `escudo_plato.stl` | Plato del protector | 80 × 80 × 20 | **3 (por confirmar)** | PETG o ASA blanco |

- **Material:** el PLA se ablanda con el sol de verano (desde ~55 °C) y se deforma. PETG o ASA
  aguantan el sol y la humedad. El protector en **blanco**, para que refleje el sol.
- **Cantidad de platos:** la saqué del render. Confírmala y ajústala en `../modelos.json`.
- Los cuatro STL son **sólidos cerrados**: se pueden laminar e imprimir tal cual.
- **Sin fuente editable:** solo están los STL. No hay archivo de CAD ni un generador paramétrico
  (`generar_caja.py`) en el repositorio. Para cambiar una medida hay que editar la malla o volver a
  dibujar la pieza. Si existe la fuente, conviene agregarla a esta carpeta.

## Detalle de cada pieza (medido en los STL)

**Base (`caja_base.stl`):**
- Interior útil de ~**75 × 110 × 50 mm**: paredes de 4 mm y fondo de 3 mm.
- **Abrazadera cerrada** para el tubo: agujero de ~**20,6 mm** con pared de 4 mm y el mismo alto de
  la caja (53 mm). Está centrada en el ancho de la caja, a ~11 mm de la pared trasera.
- En el costado izquierdo (x = 0), a 20 mm del fondo: **3 agujeros de 12,5 mm** y **1 de 15,5 mm**
  para prensaestopas. Tamaños típicos: PG7 o M12 para cables de 3 a 6,5 mm, y PG9 o M16 para cables
  de 4 a 8 mm.
- 4 columnas en las esquinas, desde el fondo hasta 39 mm de alto.

**Tapa (`caja_tapa.stl`):** viene dada vuelta para imprimir.
- 4 agujeros en las esquinas, a 8 mm de los bordes.
- 4 postes en un cuadrado de ~24 × 23 mm (coinciden con los agujeros de una OLED de 0,96").
- Un rebaje redondo de 8 mm y la ventana rectangular que se ve en el render.

**Sombrero (`escudo_sombrero.stl`):**
- Plato de 80 mm con techo cónico y un perno en la punta.
- Un brazo que sale 82 mm desde el centro y termina en la abrazadera del tubo. Su centro queda a
  ~63 mm del centro del plato, y el agujero mide ~21 mm.

**Plato (`escudo_plato.stl`):** plato de 80 mm, cónico, con un separador de 20 mm (anillo de 36 a
40 mm) para apilar el siguiente.

## Compatibilidad entre las piezas (revisión)

| Punto | Resultado |
| --- | --- |
| Tubo de 20 mm en la base | ✅ Agujero de ~20,6 mm: 0,3 mm de juego por lado. ⚠️ Las impresoras suelen dejar los agujeros 0,2–0,4 mm más chicos: **imprime primero una prueba** o repásalo con una lija o una broca de 20,5 mm |
| Tubo de 20 mm en el protector | ✅ Agujero de ~21 mm, con más juego que la base |
| Cómo se fijan al tubo | ⚠️ La abrazadera de la base es un **anillo cerrado sin tornillo**: se pasa por la punta del tubo y no queda trabada. Primero va el protector (abajo) y después la caja. Para que no se deslice: una abrazadera metálica, una vuelta de cinta bajo la caja o un tornillo prisionero (habría que agregarlo al modelo) |
| Caja sobre el protector | ✅ Los dos van al mismo tubo. El centro del protector queda ~7 mm más cerca del tubo que el centro de la caja, y el protector (80 mm) es más angosto que la caja (83 × 118): queda bajo la caja, protegido |
| Tapa sobre la base | ⚠️ Las columnas de la base llegan a **39 mm** y el borde a 53 mm: quedan **14 mm** entre la columna y la tapa. Revisa si los tornillos de la tapa alcanzan (harían falta de ~20–25 mm) o si las columnas son para afirmar la placa |
| Placa del nodo dentro de la caja | ❓ Interior de 75 × 110 × 50 mm. **Mide la placa base morada con el ESP32 y la protoboard** para confirmar que caben con los cables |
| Cable USB de alimentación | ⚠️ Un enchufe USB-C no pasa por un prensaestopas PG7: hay que pasar el cable por el agujero de 15,5 mm **antes** de poner el prensaestopas, o usar un cable sin enchufe en ese extremo |
| Cable de la sonda de suelo | ✅ Sale por un prensaestopas del costado. La sonda inoxidable que viene trae 120 cm de cable |
| Ventana de la OLED en la tapa | ⚠️ Para usarla a la intemperie hay que sellarla (acrílico delgado pegado con silicona) |
| Cama del huerto | ❓ **No hay modelo 3D de la cama**: no se puede revisar dónde va la estaca en la cama, por dónde pasa el cable de la sonda ni a qué profundidad queda la sonda. Ver `../README.md` |

## Para imprimir

1. Abre los STL en el laminador (Cura, PrusaSlicer, Bambu Studio…). Vienen apoyados sobre la cama
   (la base con el fondo abajo y la tapa dada vuelta); revisa en el laminador si los platos
   necesitan soportes.
2. PETG: boquilla ~235 °C, cama ~80 °C. ASA: ~250 °C y cama ~100 °C, con la impresora cerrada.
   Relleno de 20–30 %, 3 perímetros o más (las paredes de la base son de 4 mm).
3. Imprime primero **una sola abrazadera de prueba** si no sabes cuánto achica tu impresora los
   agujeros.
