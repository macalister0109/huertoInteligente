# Lista de verificación de montaje del nodo

Revísala **cada vez** que se arme, se cambie un sensor o se mueva el nodo. Cada punto sale de algo
que ya falló en el prototipo ([hallazgo_corrosion_y_voltaje.md](hallazgo_corrosion_y_voltaje.md)).

## Antes de enchufar

- [ ] **Puente de voltaje de la placa base en 3.3V.** En 5V, los sensores le mandan hasta 5 V a
      pines del ESP32 que aguantan 3,3 V, y el ADC satura (la YL-69 marcaba 3160 mV, el tope).
- [ ] **GND común:** el negro o «−» de **todos** los módulos va a una patita **G** de la placa base.
- [ ] **Cada sensor probado antes en el banco** (Arduino Leonardo,
      [banco_de_pruebas_leonardo.md](banco_de_pruebas_leonardo.md)).
- [ ] **Cables dupont revisados:** si una lectura es rara, primero se cambia el cable.
- [ ] Cada cable en su pin ([README, sección 1](../README.md#1-el-montaje-no-cambiar-los-cables)):
      DHT11 → GPIO 4 · sonda de suelo → S de P34 (GPIO 34) · luz → GPIO 35 · OLED → SDA 21 / SCL 22.

## Sondas de suelo

- [ ] **Una sonda resistiva nunca queda alimentada en forma continua** (YL-69, DFRobot V2, sonda
      inoxidable HD-38). Su VCC va a **S de P25** con `SUELO_ALIM_GPIO 25` en `config.h`, directo o
      con un transistor (README, sección 5.3). Si queda fija, el nodo avisa al arrancar: «Sensor
      resistivo alimentado fijo: se corroerá».
- [ ] Una sonda **capacitiva** va con VCC fijo en **V** y `SUELO_ALIM_GPIO -1`. Si es una v1.2,
      revisa que el chip sea **TLC555** (las con NE555 no funcionan a 3,3 V).
- [ ] `SUELO_SENSOR_ID` cambiado si se cambió la sonda, y calibración en `-1` hasta calibrar.

## Después de enchufar

- [ ] En el Monitor Serie (115200 baudios): `CAL` → `PINES` no muestra avisos.
- [ ] Calibrar con `CAL` (seco al aire y mojado). Después, **en la tierra de la cama**: la tierra
      saturada puede marcar bastante distinto que un vaso con agua (en la Cama A, 2154 mV contra
      1408 mV).
- [ ] Registrar el cambio en el equipo central (`python -m comun.sensores cambiar ...`, README 5.4).
- [ ] Si se movió la maceta o la sonda, excluir ese tramo
      (`python -m comun.sensores excluir cama-a "<desde>" "<hasta>" --motivo "..."`).
- [ ] Mirar el gráfico al día siguiente: la humedad no debe **subir sin riego**. Si sube, revisar los
      electrodos (corrosión).
