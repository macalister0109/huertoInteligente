# Hallazgo: corrosión de la sonda YL-69 y problemas de voltaje en la Cama A

**Fechas:** 27 al 30-11-2026  ·  **Nodo:** `cama-a`  ·  **Sensores afectados:** sonda resistiva
YL-69 + LM393 (corroída), DFRobot Moisture Sensor V2 (sin alimentación por el GPIO 25 y hoy
alimentada fija), fotorresistencia KY-018 (dañada)  ·  **Evidencia:** fotos en
[evidencias/](evidencias/)

## Resumen

1. **Corrosión.** La sonda resistiva **YL-69** estuvo **alimentada en forma continua** desde su
   instalación, el 27-11-2026. En unos **3 días**, uno de sus electrodos se corroyó por
   **electrólisis**: quedó verde y con la pista cortada. Sus lecturas derivaron hacia «mojado» sin
   riego y dieron un aviso falso de exceso de agua.
2. **Voltaje.** Parte de ese tiempo el **puente de voltaje de la placa base estaba en 5V**: la
   sonda daba hasta 3160 mV, el tope del ADC del ESP32, así que su calibración tampoco era válida.
3. **Reemplazo.** El 30-11-2026 se reemplazó por una **DFRobot Moisture Sensor V2** (también
   resistiva). El GPIO 25 no alcanzó a encenderla, así que **desde ~17:15 va alimentada fija**,
   como medida temporal. Al ser resistiva, se va a corroer igual que la YL-69: hay que vigilarla.
4. **Lo que queda en la base de datos:** cada período tiene su marca (`sensor_degradado`,
   `sin_alimentacion`) y los datos crudos se conservan.

Hasta hoy hay **un** sensor corroído (la YL-69). La DFRobot V2 está **en riesgo**: es resistiva y
va alimentada siempre.

## 1. La YL-69: corrosión por electrólisis

| Reverso: un electrodo limpio y el otro verde, con la pista cortada | Frente: la misma sonda junto a la maceta |
| --- | --- |
| ![Sonda YL-69 por el reverso con un electrodo corroído](evidencias/yl69_electrodo_corroido_reverso_2026-11-30.webp) | ![Sonda YL-69 por el frente](evidencias/yl69_electrodo_corroido_frente_2026-11-30.webp) |

### Qué pasó y por qué

La YL-69 mide la humedad haciendo pasar corriente por la tierra entre dos electrodos de metal: más
agua = menos resistencia = menos mV en la salida analógica. El problema es que la corriente era
**continua** y circulaba **todo el tiempo**:

- Con corriente continua, un electrodo trabaja siempre como **ánodo** (positivo). En contacto con
  la tierra húmeda, que tiene sales disueltas, el metal del ánodo se **oxida y se disuelve** en
  iones. Es electrólisis: la misma reacción que se usa para galvanizar, pero al revés.
- El color **verde** del electrodo corroído es típico de los compuestos de cobre que se forman
  cuando el recubrimiento delgado de las pistas se gasta y queda el cobre expuesto. En la foto se
  ve que **solo uno de los dos electrodos** se dañó: el que hacía de ánodo.
- Los iones que se liberan quedan alrededor de la sonda y hacen que la tierra **conduzca cada vez
  mejor**. La resistencia baja, los mV bajan, y en esta sonda menos mV significa «más húmedo». Por
  eso la sonda **derivó hacia «mojado» sin que nadie regara**.
- Alimentada las 24 horas, la sonda recibe corriente **cientos de veces más tiempo** que si se
  encendiera solo para medir: 200 ms cada 5 minutos es menos del 0,1 % del tiempo.

### Cómo se detectó

1. **Lecturas topadas en 100 %** con unos **1609 mV**. La placa calculaba el % con
   `SUELO_MV_MOJADO 2042`, que **no era una calibración real**: cualquier valor bajo 2042 mV daba
   100 %.
2. En el servidor, con una calibración provisional (seco 3160 mV, mojado 980 mV), la curva **subía
   sola** durante días, sin riego y sin el ciclo normal de secado de día.
3. El aviso de «exceso de agua: no riegues hoy» no coincidía con la tierra, que al tacto no estaba
   encharcada.
4. Inspección visual: un electrodo **oscuro, comido y verde** (fotos de arriba).

## 2. El puente de voltaje en 5V

La placa base morada tiene un puente que elige el voltaje de las patitas **V**: 3.3V o 5V. Parte
del tiempo estuvo en **5V**:

- La YL-69 entregaba hasta **3160 mV**, que es el **tope** del ADC del ESP32 con atenuación de
  11 dB (~3,1 V). Una lectura en el tope no dice cuánto más seca está la tierra: la calibración
  «seco 3160 mV» medía el límite del ADC, no la sonda.
- Una señal de 5 V en un pin del ESP32 puede **dañarlo**: sus pines aguantan 3,3 V.
- El **DHT11** funcionó bien a 5 V (su rango es de 3,3 a 5,5 V): sus lecturas siguen siendo válidas
  y no se marcan.

Desde el 30-11-2026 el puente está en **3.3V**:

![Placa base con el puente de voltaje en 3.3V, DHT11 y OLED](evidencias/placa_puente_3v3_dht11_oled_2026-11-30.webp)

## 3. La DFRobot V2: el GPIO 25 no la enciende

| Electrodos dorados, con manchas marrones en una punta | Manchas en la base de un electrodo |
| --- | --- |
| ![DFRobot V2 con manchas en la punta](evidencias/dfrobot_v2_puntas_manchadas_2026-11-30.webp) | ![DFRobot V2 de frente](evidencias/dfrobot_v2_frente_2026-11-30.webp) |

Lo que pasó el 30-11-2026, en orden:

1. **Con el cable rojo en el GPIO 25** (encendida solo al medir), la señal quedaba fija en
   **~142 mV**, lo mismo que con la sonda apagada: el pin no alcanzaba a darle la corriente que
   necesita. Esas lecturas tienen la marca `sin_alimentacion` (no miden nada).
2. Varias «fallas» de la sonda resultaron ser **cables dupont defectuosos**. Para descartar la
   sonda, se probó en un **Arduino Leonardo**, donde respondió bien
   ([banco de pruebas](banco_de_pruebas_leonardo.md)).
3. **Con el cable rojo en V** (3,3 V fijos), la sonda midió bien. Se calibró en el banco: **seco
   142 mV** al aire y **mojado 1408 mV** en un vaso con agua. Al revés que la YL-69, en la DFRobot
   **más agua = MÁS mV**.
4. **~17:15:** se instaló en la maceta de la Cama A y se **llenó la maceta de agua**, para ver
   cuánto marca la tierra saturada:

   ![Sonda DFRobot enterrada en la maceta](evidencias/maceta_sonda_enterrada_2026-11-30.webp)

   La tierra saturada dio **2040–2290 mV**, bastante más que el agua de la llave (1408 mV): la
   tierra mojada conduce mejor porque tiene sales y nutrientes disueltos. Con el mojado en 1408 mV,
   todo quedaba topado en 100 %. Se recalibró en la web con la tierra saturada: **seco 142 /
   mojado 2154 mV**.
5. **17:34 a 18:10:** se cambió la planta de posición. Con la sonda movida, el suelo cayó a
   204–554 mV con la tierra saturada. Ese tramo quedó **excluido** (marca `manipulacion`,
   migración 011): no es un dato de la tierra.

   ![La maceta de la Cama A junto a la ventana, con el nodo en el alféizar](evidencias/maceta_montaje_v2_2026-11-30.webp)

**Riesgo:** la DFRobot es resistiva y **va alimentada siempre**. Las manchas marrones de las fotos
pueden ser el comienzo de la corrosión: hay que mirarlas cada vez que se saque la sonda y fijarse
si la curva sube sin riego, como pasó con la YL-69. El nodo avisa al arrancar (Monitor Serie y
OLED): «Sensor resistivo alimentado fijo: se corroerá».

## 4. La fotorresistencia KY-018 (luz)

La KY-018 se dañó al instalarla: da 0 V incluso probada en el Arduino Leonardo, y el GPIO 35 está
bien. Hoy **no está conectada**: el pin queda «al aire» y sus mV saltan entre ~150 y ~3000 sin
relación con la luz. Su período tiene la marca `sensor_degradado`, así que esas lecturas no cuentan
para las horas de luz. Se esperan sensores **BH1750** (miden lux de verdad, por I2C) para
reemplazarla.

## Línea de tiempo

| Momento (hora de Chile) | Qué pasó |
| --- | --- |
| 27-11-2026, ~17:18 | Instalación de la YL-69 con VCC fijo (`SUELO_ALIM_GPIO -1`). Parte del tiempo, puente en 5V. |
| 28-11-2026 | La humedad sube de 67 % a 79 % en 24 h **sin riego** (~1700 → ~1422 mV). Aviso **falso** de «exceso de agua». |
| 30-11-2026, ~10:12 | El lunes, al llegar, se encuentra la YL-69 con un electrodo corroído y verde. La sonda quedó sin supervisión desde el viernes: no se sabe en qué momento del fin de semana se dañó; los datos muestran la deriva desde el 28-11. Se reemplaza por la DFRobot V2 en el GPIO 25: no enciende (~142 mV). |
| 30-11-2026, ~11:22 en adelante | Cables dupont defectuosos; prueba en el Leonardo; DFRobot con VCC fijo; calibrada en el banco (142 / 1408 mV). KY-018 dañada. Puente en 3.3V. |
| 30-11-2026, ~17:15 | DFRobot instalada en la maceta; maceta llenada de agua (riego detectado 17:21). |
| 30-11-2026, 17:34–18:10 | Cambio de posición de la planta: tramo excluido. |
| 30-11-2026, noche | Recalibración en la web con la tierra saturada: seco 142 / mojado 2154 mV. |

## Medidas tomadas

- **Hardware:** YL-69 y LM393 retirados; DFRobot V2 con VCC fijo (temporal); puente en 3.3V.
- **Firmware:**
  - `SUELO_TIPO`, `SUELO_ALIM_GPIO` y `SUELO_SENSOR_ID` (cada lectura informa qué sonda la tomó);
  - calibración en los dos sentidos;
  - modo `CAL` con `DIAG`, `VCC` y `PINES` para revisar la alimentación y los cables;
  - aviso al arrancar si una sonda resistiva va alimentada fija.
- **Base de datos (migraciones 009, 010 y 011):**
  - `historial_sensores`: un período por sensor, con su calibración, su alimentación y una nota;
  - marcas de calidad `sensor_degradado` (YL-69, KY-018), `sin_alimentacion` (DFRobot en el
    GPIO 25) y `manipulacion` (cambio de posición de la planta). Los valores crudos **no se
    borraron ni se cambiaron**, pero esas lecturas no cuentan para el estado, los avisos, los
    gráficos, los agregados, los riegos ni la tendencia;
  - el % de cada lectura se calcula siempre con la calibración de la sonda que la midió;
  - la temperatura y la humedad del aire (DHT11) siguen siendo válidas.
- **Exportaciones:** las columnas `suelo_sensor` y `suelo_calidad` separan los períodos.

## Por qué esto justifica una sonda capacitiva para el piloto

- En una sonda **resistiva** los electrodos de metal tocan la tierra y la corriente pasa por ella.
  Encenderla solo al medir **frena** la corrosión, pero no la elimina. Los electrodos dorados de la
  DFRobot y las varillas de **acero inoxidable** de la sonda pedida («resistente a la corrosión»,
  con módulo HD-38) la resisten mejor, pero **siguen siendo resistivas**.
- En una sonda **capacitiva** los electrodos están **aislados** bajo una capa protectora: no pasa
  corriente continua por la tierra, así que no hay electrólisis. Puede quedar alimentada siempre.
  Igual hay que calibrarla y **sellar los bordes** de la placa.
- Para más precisión o durabilidad, una sonda **industrial** con salida **4-20 mA** o **RS485
  (Modbus)** viene sellada y calibrada de fábrica, pero necesita otro circuito y más presupuesto.
- **La calibración se hace en la tierra, no en un vaso de agua:** en esta cama la tierra saturada
  marcó ~50 % más mV que el agua de la llave.
- Lo aprendido para cualquier sensor: **registrar cada cambio** (`historial_sensores`), **guardar
  siempre los datos crudos** (mV), **marcar los períodos dudosos en vez de borrarlos**, **probar
  cada sensor primero en el banco** y **revisar el puente de voltaje antes de enchufar**.

El procedimiento para cambiar de sonda está en el
[README, secciones 5.4 y 5.5](../README.md#55-pasar-a-la-sonda-de-acero-inoxidable-hd-38-o-a-una-capacitiva).
