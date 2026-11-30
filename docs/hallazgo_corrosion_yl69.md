# Hallazgo: corrosión de la sonda YL-69 de la Cama A

**Fecha del hallazgo:** 30-11-2026  ·  **Nodo:** `cama-a`  ·  **Sensor afectado:** sonda resistiva
YL-69 con módulo comparador LM393  ·  **Evidencia:** fotos en [evidencias/](evidencias/)

## Resumen

La sonda de humedad del suelo YL-69 de la Cama A estuvo **alimentada en forma continua** (3,3 V las
24 horas) desde su instalación, el 27-11-2026. En unos **3 días**, uno de sus dos electrodos se
corroyó por **electrólisis**: el metal se disolvió y quedó de color verde. Desde entonces sus
lecturas no son confiables. Se retiró la sonda, se reemplazó por una DFRobot Moisture Sensor V2
que se enciende solo al medir, y sus datos quedaron marcados `sensor_degradado` en la base de datos.

## Qué pasó y por qué

La YL-69 mide la humedad haciendo pasar corriente por la tierra entre dos electrodos de metal: más
agua = menos resistencia = menos mV en la salida analógica. El problema es que la corriente era
**continua** y circulaba **todo el tiempo**:

- Con corriente continua, un electrodo trabaja siempre como **ánodo** (positivo). En contacto con
  la tierra húmeda, que tiene sales disueltas, el metal del ánodo se **oxida y se disuelve** en
  iones. Es electrólisis: la misma reacción que se usa para galvanizar, pero al revés.
- El color **verde** del electrodo corroído es típico de los compuestos de cobre que se forman
  cuando el recubrimiento delgado de las pistas se gasta y queda el cobre expuesto.
- Los iones que se liberan quedan alrededor de la sonda y hacen que la tierra **conduzca cada vez
  mejor**. La resistencia baja, los mV bajan, y en esta sonda menos mV significa «más húmedo». Por
  eso la sonda **derivó hacia «mojado» sin que nadie regara**.
- Alimentada 24 h al día, la sonda recibía corriente unas **150 veces más tiempo** que si se
  encendiera solo para medir (200 ms cada 30 s ≈ 0,7 % del tiempo).

## Cuánto duró

| Momento | Qué pasó |
| --- | --- |
| 27-11-2026, ~17:18 (hora de Chile) | Instalación: primeras lecturas, con la sonda al aire y después enterrada. VCC fijo a 3,3 V (`SUELO_ALIM_GPIO -1`). |
| 28-11-2026 | La humedad sube de 67 % a 79 % en 24 h **sin riego** y sin ciclo de día y noche (de ~1700 a ~1422 mV). Aparece un aviso **falso** de «exceso de agua». Se sospecha de la sonda. |
| 30-11-2026 | Se saca la sonda: un electrodo está corroído y verde. La sonda marcaba 100 % con ~1609 mV. Se retira la YL-69 y el módulo LM393. |

En total, unos **3 días** de uso continuo bastaron para dañarla.

## Cómo se detectó

1. **Lecturas topadas en 100 %** con unos **1609 mV**. La placa calculaba el % con
   `SUELO_MV_MOJADO 2042`, que **no era una calibración real**: cualquier valor bajo 2042 mV daba
   100 %. Por eso la OLED mostraba 100 % aunque la tierra no estuviera saturada.
2. En el servidor, con una calibración provisional (seco 3160 mV, mojado 980 mV, donde 980 era
   solo el mínimo registrado), la curva **subía sola** durante días, sin riego y sin el ciclo
   normal de secado de día.
3. El aviso de «exceso de agua: no riegues hoy» no coincidía con la tierra, que al tacto no estaba
   encharcada.
4. Inspección visual: un electrodo **oscuro, comido y verde** (ver la foto en
   [evidencias/](evidencias/)).

## Medidas tomadas

- **Hardware:** se retiraron la YL-69 y el LM393. Se instaló una **DFRobot Moisture Sensor V2**
  (resistiva, electrodos dorados) con su cable rojo en el pin S del **GPIO 25**: el ESP32 la
  enciende ~200 ms en cada lectura y la deja apagada el resto del tiempo, también al arrancar y
  después de un reinicio. La señal sigue en el GPIO 34.
- **Firmware:** alimentación conmutada sin bloquear la pantalla ni el envío, `SUELO_TIPO`,
  `SUELO_SENSOR` (cada lectura informa qué sonda la tomó) y calibración en `-1` hasta medir la
  sonda nueva (la OLED muestra «Calibrar» y el % va vacío, nunca un 100 % inventado). Comandos
  `DIAG` y `VCC` para revisar si el GPIO alcanza a alimentar la sonda.
- **Base de datos (migración 009):**
  - tabla `historial_sensores`, con el período de la YL-69 (de la primera lectura de la Cama A al
    cambio) y la nota «Retirada por corrosión del electrodo (electrólisis por alimentación
    continua)», y el inicio de la DFRobot V2;
  - las lecturas de suelo de la YL-69 tienen la marca de calidad **`sensor_degradado`**. Sus
    valores crudos (mV y % del nodo) **no se borraron ni se cambiaron**, pero ya no cuentan para el
    estado de la cama, los avisos, los gráficos, los agregados, los riegos ni la tendencia;
  - la temperatura y la humedad del aire (DHT11) de esas mismas lecturas **siguen siendo válidas**;
  - el % de cada lectura se calcula siempre con la calibración de la sonda que la midió: la
    calibración de la DFRobot nunca se aplica a lecturas de la YL-69;
  - se cerraron los avisos de suelo que seguían abiertos, porque salieron de la sonda dañada.
- **Exportaciones:** las columnas `suelo_sensor` y `suelo_calidad` permiten separar los dos
  períodos en cualquier análisis.

Para contar las lecturas afectadas en el servidor:

```sql
SELECT COUNT(*) FROM calidad_lecturas q JOIN camas c ON c.id = q.cama_id
 WHERE c.nodo_id = 'cama-a' AND q.marca = 'sensor_degradado';
```

## Por qué esto justifica sensores capacitivos para el piloto

- En una sonda **resistiva** los electrodos de metal están en contacto directo con la tierra y la
  corriente pasa a través de ella. Encenderla solo al medir **frena** la corrosión, pero no la
  elimina, y los electrodos dorados de la DFRobot la resisten mejor sin ser inmunes. En un piloto
  de meses, esa deriva lenta volvería a dar datos falsos.
- En una sonda **capacitiva** los electrodos están **aislados** bajo una capa protectora: no pasa
  corriente continua por la tierra, así que no hay electrólisis. Puede quedar alimentada siempre y
  su lectura deriva mucho menos. Igual hay que calibrarla y **sellar los bordes** de la placa, que
  absorben agua en los modelos baratos.
- Para un piloto que necesite más precisión o durabilidad, una sonda **industrial** con salida
  **4-20 mA** o **RS485 (Modbus)** viene sellada y calibrada de fábrica, pero necesita otro circuito
  de entrada y más presupuesto.
- Lo aprendido para cualquier sensor: **registrar cada cambio de sensor** (`historial_sensores`),
  **guardar siempre los datos crudos** (mV) y **marcar los períodos dudosos** en vez de borrarlos.

El firmware ya está preparado para la sonda capacitiva (`SUELO_TIPO CAPACITIVO`,
`SUELO_ALIM_GPIO -1`). El hardware del prototipo y el previsto para el piloto se comparan en el
[README, sección 1](../README.md#hardware-del-prototipo-y-del-piloto).
