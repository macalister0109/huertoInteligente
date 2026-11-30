-- Revierte 010: vuelve el historial de sensores y las restricciones a como
-- las dejó la 009.
-- Como en las demás reversiones, la tabla `lecturas` no se toca: las columnas
-- luz_pct, luz_mv y luz_sensor quedan (sin perder lo que enviaron los nodos)
-- y al volver a aplicar la 010 se reutilizan. El % de suelo ya calculado con
-- la calibración de la DFRobot también queda: se recalcula con
-- python -m comun.sensores o al volver a aplicar la 010.
-- Una calibración con seco < mojado (ej. la DFRobot, más agua = más mV) no
-- cabe en la restricción de la 009: se borra (queda «sin calibrar»).

-- Marcas «sin_alimentacion»
DELETE FROM calidad_lecturas WHERE marca = 'sin_alimentacion';
ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco','sensor_degradado') NOT NULL;

-- Cama A: la DFRobot vuelve a ser un solo período (GPIO 25, sin calibrar)
SET @fija_id := (SELECT id FROM historial_sensores
                  WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2'
                    AND alimentacion LIKE 'fija%'
                  ORDER BY fecha_inicio, id LIMIT 1);
SET @fija_fin := (SELECT fecha_fin FROM historial_sensores WHERE id = @fija_id);
DELETE FROM historial_sensores WHERE id = @fija_id;
UPDATE historial_sensores
   SET fecha_fin = @fija_fin, marca_calidad = NULL,
       nota = 'DFRobot Moisture Sensor V2 (resistiva, electrodos dorados). El ESP32 la enciende solo para medir, para frenar la corrosión. Sin calibrar al instalarla.'
 WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2'
   AND marca_calidad = 'sin_alimentacion';
UPDATE historial_sensores SET marca_calidad = NULL WHERE marca_calidad = 'sin_alimentacion';

UPDATE historial_sensores
   SET nota = 'Retirada por corrosión del electrodo (electrólisis por alimentación continua). La calibración era provisional: el mojado era el mínimo registrado, no una medición en agua.'
 WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'yl69_lm393';
UPDATE historial_sensores SET nota = 'DHT11 (KY-015): sigue siendo válido.'
 WHERE nodo_id = 'cama-a' AND variable IN ('temp_aire', 'hum_aire') AND modelo = 'dht11';

-- Sensores de luz
DELETE FROM historial_sensores WHERE variable = 'luz';

-- Restricciones y columnas de la 009
UPDATE historial_sensores SET cal_seco_mv = NULL, cal_mojado_mv = NULL
 WHERE cal_seco_mv IS NOT NULL AND cal_mojado_mv IS NOT NULL AND cal_seco_mv < cal_mojado_mv;
ALTER TABLE historial_sensores DROP CONSTRAINT IF EXISTS ck_historial_calibracion_luz;
ALTER TABLE historial_sensores DROP CONSTRAINT IF EXISTS ck_historial_calibracion;
ALTER TABLE historial_sensores
    ADD CONSTRAINT IF NOT EXISTS ck_historial_calibracion
        CHECK (cal_seco_mv IS NULL OR cal_mojado_mv IS NULL OR cal_seco_mv > cal_mojado_mv);
ALTER TABLE historial_sensores DROP COLUMN IF EXISTS cal_sol_mv;
ALTER TABLE historial_sensores DROP COLUMN IF EXISTS cal_oscuro_mv;
ALTER TABLE historial_sensores
    MODIFY marca_calidad ENUM('sensor_degradado') NULL COMMENT 'marca que reciben las lecturas del período';
ALTER TABLE historial_sensores
    MODIFY variable ENUM('suelo','temp_aire','hum_aire') NOT NULL;

UPDATE camas SET cal_seco_mv = NULL, cal_mojado_mv = NULL, cal_actualizada_en = UTC_TIMESTAMP()
 WHERE cal_seco_mv IS NOT NULL AND cal_mojado_mv IS NOT NULL AND cal_seco_mv < cal_mojado_mv;
ALTER TABLE camas DROP CONSTRAINT IF EXISTS ck_camas_calibracion;
ALTER TABLE camas
    ADD CONSTRAINT IF NOT EXISTS ck_camas_calibracion
        CHECK (cal_seco_mv IS NULL OR cal_mojado_mv IS NULL OR cal_seco_mv > cal_mojado_mv);
ALTER TABLE camas DROP CONSTRAINT IF EXISTS ck_camas_umbral_luz;
ALTER TABLE camas DROP COLUMN IF EXISTS umbral_luz_pct;
