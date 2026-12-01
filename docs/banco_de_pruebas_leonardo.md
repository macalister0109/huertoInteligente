# Banco de pruebas con Arduino Leonardo

## Para qué se usa

Antes de montar un sensor en el nodo ESP32, se prueba **solo** en un Arduino Leonardo. Así se
separan dos preguntas que en el nodo se mezclan:

- **¿Funciona el sensor?** Si en el Leonardo no responde, el problema es el sensor.
- **¿Funciona el montaje?** Si en el Leonardo responde y en el nodo no, el problema está en el
  montaje: cables, pines, voltaje del puente o código.

Así se usó el 30-11-2026:
- **DFRobot Moisture Sensor V2:** en el nodo no daba resultados. En el Leonardo respondió bien,
  así que la sonda estaba buena. Las fallas eran **cables dupont defectuosos** y el GPIO 25, que no
  alcanzaba a encenderla.
- **KY-018 (luz):** daba 0 V también en el Leonardo, así que el sensor estaba dañado y el GPIO 35
  del ESP32 estaba bien.

Ver [hallazgo_corrosion_y_voltaje.md](hallazgo_corrosion_y_voltaje.md).

## Diferencias importantes con el ESP32

| | Arduino Leonardo | ESP32 (nodo) |
| --- | --- | --- |
| Voltaje de trabajo | **5 V** | **3,3 V** |
| ADC | **10 bits**: 0 a 1023 | **12 bits**: 0 a 4095, y **no es lineal**: el nodo usa `analogReadMilliVolts` |
| Rango de entrada analógica | 0 a 5 V | ~0,15 a ~3,1 V (atenuación de 11 dB) |
| Lo que se anota | valor crudo (0–1023) o voltaje calculado | mV |

Por eso:

- **Las calibraciones del Leonardo no se copian al ESP32.** Solo sirven para saber si el sensor
  responde y en qué **sentido** cambia (por ejemplo, si con agua sube o baja). La calibración del
  nodo se hace en el nodo, con el modo `CAL`, y en la tierra de la cama.
- **Un sensor probado a 5 V en el Leonardo no se conecta con señal de 5 V al ESP32:** sus pines
  aguantan 3,3 V. En el nodo, el puente de la placa base va en **3.3V** antes de enchufar.

## Procedimiento de prueba (paso a paso)

Lo puede seguir cualquier estudiante. Hace falta: el Leonardo, su cable USB, el sensor, cables
dupont **revisados** (si una lectura es rara, primero se cambia el cable), un vaso con agua y un
poco de tierra seca y mojada.

1. **Desconecta el Leonardo del USB** antes de cablear.
2. Conecta el sensor:
   - **VCC** (rojo o «+») → **5V** del Leonardo (o 3.3V si el sensor lo pide);
   - **GND** (negro o «−») → **GND**;
   - **señal analógica** (azul, «A», «AO» o «S») → **A0**. En un sensor digital, como el DHT11,
     la señal va a un pin digital, por ejemplo el **D2**.
3. En el Arduino IDE, elige la placa **Arduino Leonardo** y su puerto.
4. Carga un programa que lea el pin y lo muestre cada segundo en el Monitor Serie. Para un sensor
   analógico basta con los ejemplos del IDE: *Archivo → Ejemplos → 01.Basics → AnalogReadSerial*.
   Para el DHT11 sirve el ejemplo de la librería «DHT sensor library».
5. Abre el Monitor Serie (9600 baudios en el ejemplo) y anota el valor en cada condición:
   - **Suelo:** sonda **al aire** (seca y limpia), en **tierra seca**, en **tierra mojada** y en
     un **vaso con agua** (solo hasta la línea de los electrodos).
   - **Luz:** sensor **tapado** con el dedo, con la **luz de la sala** y al **sol**.
   - **DHT11:** temperatura y humedad del aire de la sala; después, sopla cerca: la humedad debe
     subir.
6. **¿Responde?** Los valores deben **cambiar** entre condiciones y repetirse si vuelves a la
   misma. Un valor que no cambia nunca (0, 1023 o siempre igual) es un sensor dañado o un cable
   malo: cambia el cable y repite antes de culpar al sensor.
7. Anota los resultados en la tabla de abajo, con la fecha y el sensor.
8. **Desconecta el USB** antes de sacar el sensor. Seca y limpia las sondas de suelo.
9. Si el sensor pasó, se monta en el nodo siguiendo la
   [lista de verificación de montaje](lista_verificacion_montaje.md) y se calibra con `CAL`
   (README, sección 5).

**Las sondas resistivas de suelo** (YL-69, DFRobot V2, HD-38) también se corroen en el banco si
quedan alimentadas: desconéctalas al terminar la prueba.

## Resultados

Valores crudos del Leonardo (0–1023). Las celdas vacías se completan en la próxima prueba.

| Fecha | Sensor | Condición | Valor crudo | Observaciones |
| --- | --- | --- | --- | --- |
| 30-11-2026 | DFRobot Moisture Sensor V2 | al aire | | Respondió bien: la sonda estaba buena; las fallas en el nodo eran cables dupont |
| 30-11-2026 | DFRobot Moisture Sensor V2 | en agua | | |
| 30-11-2026 | KY-018 (fotorresistencia) | tapada / con luz | 0 / 0 | Da 0 V siempre: **dañada** |
| | DHT11 (KY-015) | sala | | |
| | Sonda inoxidable + HD-38 | al aire | | Pendiente: aún no llega |
| | Sonda inoxidable + HD-38 | tierra seca | | |
| | Sonda inoxidable + HD-38 | tierra mojada | | |
| | Sonda inoxidable + HD-38 | en agua | | |
| | BH1750 (luz, I2C) | tapado / sala / sol | | Pendiente: aún no llega. Se lee por I2C, no por A0: en el Leonardo SDA = D2 y SCL = D3 |
| | | | | |
