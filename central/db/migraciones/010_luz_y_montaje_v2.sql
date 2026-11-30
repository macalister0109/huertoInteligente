-- =============================================================
-- 010 — Montaje v2: sensor de luz KY-018, calibración en ambos sentidos
--       y los hallazgos del 30-11-2026
--
-- * lecturas.luz_pct / luz_mv / luz_sensor: luz RELATIVA (0–100 %) de la
--   fotorresistencia KY-018. El % se calcula en el servidor con la
--   calibración del período (historial_sensores.cal_oscuro_mv /
--   cal_sol_mv); sin calibrar queda NULL. `lux` sigue siendo para un
--   sensor de lux real (BH1750, piloto).
-- * historial_sensores: variable «luz», puntos de calibración de luz y una
--   marca nueva, «sin_alimentacion» (la sonda no recibía corriente: sus
--   lecturas no miden nada).
-- * Calibración en AMBOS sentidos: la YL-69 daba MENOS mV con agua; la
--   DFRobot V2 da MÁS. Los CHECK seco > mojado pasan a seco <> mojado (la
--   fórmula % = (seco - mV) * 100 / (seco - mojado) sirve en los dos).
-- * camas.umbral_luz_pct: % de luz desde el que se cuenta «luz directa»
--   (horas de luz, HU-04). Por defecto 70.
-- * calidad_lecturas.marca: nuevo valor «sin_alimentacion».
--
-- Datos de la Cama A (cama-a), según las pruebas en placa del 30-11-2026:
--   - YL-69: se completa la nota (además de la corrosión, el puente de
--     voltaje de la placa base estaba en 5V y el ADC saturaba: seco 3160 mV).
--   - DHT11: funcionó a 5 V (dentro de su rango, 3,3–5,5 V). Se anota y NO
--     se marca.
--   - DFRobot V2 con VCC en el GPIO 25: el pin no alcanza a dar su
--     corriente, la sonda no se encendía (siempre ~142 mV = 0 V). Ese
--     período se cierra con la marca «sin_alimentacion».
--   - DFRobot V2 con VCC fijo (pin V) desde la primera lectura con señal
--     (> 200 mV), calibrada: seco 142 mV (al aire), mojado 1408 mV (en agua).
--     Si la fecha no calza, se corrige con:
--         python -m comun.sensores corregir-cambio cama-a "2026-11-30 15:40"
--   - KY-018: dañado al instalarlo (da 0 V incluso en un Arduino Leonardo).
--     Período con la marca «sensor_degradado» (sus lecturas no cuentan para
--     las horas de luz). Al reemplazarlo se registra el nuevo con
--         python -m comun.sensores cambiar cama-a ky018_ldr "<fecha>" --variable luz --alimentacion "fija 3,3 V"
--
-- Revertir con:  python -m comun.migrar --revertir 010_luz_y_montaje_v2.sql
-- =============================================================

-- ---------------------------------------------------------- Estructura
ALTER TABLE lecturas
    ADD COLUMN IF NOT EXISTS luz_pct DOUBLE NULL
        COMMENT '% de luz relativa (calibración del período en historial_sensores)' AFTER suelo_sensor;

ALTER TABLE lecturas
    ADD COLUMN IF NOT EXISTS luz_mv INT NULL
        COMMENT 'mV crudos del sensor de luz (fotorresistencia)' AFTER luz_pct;

ALTER TABLE lecturas
    ADD COLUMN IF NOT EXISTS luz_sensor VARCHAR(40) NULL
        COMMENT 'sensor que midió la luz (del nodo o según historial_sensores)' AFTER luz_mv;

ALTER TABLE historial_sensores
    MODIFY variable ENUM('suelo','temp_aire','hum_aire','luz') NOT NULL;

ALTER TABLE historial_sensores
    MODIFY marca_calidad ENUM('sensor_degradado','sin_alimentacion') NULL
        COMMENT 'marca que reciben las lecturas del período';

ALTER TABLE historial_sensores
    ADD COLUMN IF NOT EXISTS cal_oscuro_mv SMALLINT UNSIGNED NULL
        COMMENT 'luz: mV con el sensor tapado (0 %)' AFTER cal_mojado_mv;

ALTER TABLE historial_sensores
    ADD COLUMN IF NOT EXISTS cal_sol_mv SMALLINT UNSIGNED NULL
        COMMENT 'luz: mV a pleno sol (100 %)' AFTER cal_oscuro_mv;

ALTER TABLE historial_sensores DROP CONSTRAINT IF EXISTS ck_historial_calibracion;

ALTER TABLE historial_sensores
    ADD CONSTRAINT IF NOT EXISTS ck_historial_calibracion
        CHECK (cal_seco_mv IS NULL OR cal_mojado_mv IS NULL OR cal_seco_mv <> cal_mojado_mv);

ALTER TABLE historial_sensores
    ADD CONSTRAINT IF NOT EXISTS ck_historial_calibracion_luz
        CHECK (cal_oscuro_mv IS NULL OR cal_sol_mv IS NULL OR cal_oscuro_mv <> cal_sol_mv);

ALTER TABLE camas DROP CONSTRAINT IF EXISTS ck_camas_calibracion;

ALTER TABLE camas
    ADD CONSTRAINT IF NOT EXISTS ck_camas_calibracion
        CHECK (cal_seco_mv IS NULL OR cal_mojado_mv IS NULL OR cal_seco_mv <> cal_mojado_mv);

ALTER TABLE camas
    ADD COLUMN IF NOT EXISTS umbral_luz_pct TINYINT UNSIGNED NOT NULL DEFAULT 70
        COMMENT '% de luz desde el que se cuenta luz directa (HU-04)' AFTER horas_luz_min;

ALTER TABLE camas
    ADD CONSTRAINT IF NOT EXISTS ck_camas_umbral_luz CHECK (umbral_luz_pct BETWEEN 1 AND 100);

ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco','sensor_degradado','sin_alimentacion') NOT NULL;

-- ------------------------------------------------------------- Cama A
SET @cama_a := (SELECT id FROM camas WHERE nodo_id = 'cama-a');

UPDATE historial_sensores
   -- CHAR(59) = «;» (comun/migrar.py separa las sentencias por «;»)
   SET nota = CONCAT('Retirada por corrosión (electrólisis por alimentación continua)', CHAR(59),
                     ' además, puente de voltaje en 5V con ADC saturado (seco 3160 mV = tope del ADC): su calibración no era válida.')
 WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'yl69_lm393';

UPDATE historial_sensores
   SET nota = 'DHT11 (KY-015): funcionó con el puente de la placa base en 5V hasta el 30-11-2026 (dentro de su rango, 3,3–5,5 V). Sus lecturas siguen siendo válidas: no se marcan.'
 WHERE nodo_id = 'cama-a' AND variable IN ('temp_aire', 'hum_aire') AND modelo = 'dht11';

-- DFRobot V2 alimentada por el GPIO 25 (período abierto de la 009)
SET @gpio_id := (SELECT id FROM historial_sensores
                  WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2'
                    AND fecha_fin IS NULL AND alimentacion LIKE 'GPIO 25%'
                  ORDER BY fecha_inicio DESC, id DESC LIMIT 1);

SET @gpio_inicio := (SELECT fecha_inicio FROM historial_sensores WHERE id = @gpio_id);

-- Desde la primera lectura con señal (la sonda por fin recibía corriente)
SET @fija := COALESCE(
    (SELECT MIN(medido_en) FROM lecturas
      WHERE cama_id = @cama_a AND medido_en > @gpio_inicio AND suelo_mv > 200),
    UTC_TIMESTAMP());

UPDATE historial_sensores
   SET fecha_fin = @fija, marca_calidad = 'sin_alimentacion',
       nota = 'DFRobot V2 con VCC en el GPIO 25: el pin no alcanza a dar su corriente y la sonda no se encendía (señal fija en ~142 mV = 0 V). Sus lecturas no miden nada.'
 WHERE id = @gpio_id AND @fija > fecha_inicio;

INSERT INTO historial_sensores
       (nodo_id, variable, modelo, fecha_inicio, cal_seco_mv, cal_mojado_mv, alimentacion, nota)
SELECT 'cama-a', 'suelo', 'dfrobot_v2', @fija, 142, 1408, 'fija 3,3 V (pin V, continua)',
       'DFRobot V2 alimentada siempre (sin transistor el GPIO 25 no la enciende). Calibrada el 30-11-2026: seco 142 mV al aire, mojado 1408 mV en agua (más agua = MÁS mV). Alimentada siempre se corroe: volver al GPIO 25 con un transistor NPN.'
  FROM DUAL
 WHERE @gpio_id IS NOT NULL
   AND EXISTS (SELECT 1 FROM historial_sensores WHERE id = @gpio_id AND fecha_fin = @fija)
   AND NOT EXISTS (SELECT 1 FROM historial_sensores
                    WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2'
                      AND alimentacion LIKE 'fija%');

-- La calibración que muestra /configuracion = la del sensor instalado hoy
UPDATE camas c
  JOIN historial_sensores h
    ON h.nodo_id = c.nodo_id AND h.variable = 'suelo' AND h.fecha_fin IS NULL
   SET c.cal_seco_mv = h.cal_seco_mv, c.cal_mojado_mv = h.cal_mojado_mv,
       c.cal_actualizada_en = UTC_TIMESTAMP()
 WHERE c.id = @cama_a AND h.modelo = 'dfrobot_v2' AND h.cal_seco_mv IS NOT NULL
   AND (c.cal_seco_mv IS NULL OR c.cal_seco_mv <> h.cal_seco_mv
        OR c.cal_mojado_mv IS NULL OR c.cal_mojado_mv <> h.cal_mojado_mv);

-- % de las lecturas del período con VCC fijo, con SU calibración (los mV y
-- el % original del nodo no se tocan; un % descartado por salto o rango no
-- se revive). CAST: las columnas de calibración son UNSIGNED y con la
-- DFRobot (seco < mojado) la resta es negativa.
UPDATE lecturas l
  JOIN historial_sensores h
    ON h.nodo_id = 'cama-a' AND h.variable = 'suelo' AND h.modelo = 'dfrobot_v2'
   AND h.cal_seco_mv IS NOT NULL AND h.cal_mojado_mv IS NOT NULL AND h.cal_seco_mv <> h.cal_mojado_mv
   AND l.medido_en >= h.fecha_inicio AND (h.fecha_fin IS NULL OR l.medido_en < h.fecha_fin)
   SET l.suelo_prom = ROUND(LEAST(100, GREATEST(0,
           (CAST(h.cal_seco_mv AS SIGNED) - l.suelo_mv) * 100.0
           / (CAST(h.cal_seco_mv AS SIGNED) - CAST(h.cal_mojado_mv AS SIGNED)))), 1)
 WHERE l.cama_id = @cama_a AND l.suelo_mv BETWEEN 0 AND 3600
   AND (l.campos_invalidos IS NULL OR JSON_EXISTS(l.campos_invalidos, '$.suelo') = 0);

-- Marca de las lecturas sin alimentación (como la escribe el recálculo)
INSERT IGNORE INTO calidad_lecturas
       (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
SELECT l.id, l.cama_id, l.medido_en, 'suelo', h.marca_calidad,
       LEFT(CONCAT(h.modelo, ': ', COALESCE(h.nota, 'sin alimentación')), 255), UTC_TIMESTAMP()
  FROM lecturas l
  JOIN camas c ON c.id = l.cama_id
  JOIN historial_sensores h
    ON h.nodo_id = c.nodo_id AND h.variable = 'suelo' AND h.marca_calidad = 'sin_alimentacion'
   AND l.medido_en >= h.fecha_inicio AND (h.fecha_fin IS NULL OR l.medido_en < h.fecha_fin)
 WHERE l.suelo_mv IS NOT NULL OR l.suelo_prom IS NOT NULL;

-- KY-018 (luz): dañado al instalarlo
INSERT INTO historial_sensores
       (nodo_id, variable, modelo, fecha_inicio, alimentacion, marca_calidad, nota)
SELECT 'cama-a', 'luz', 'ky018_ldr', @gpio_inicio, 'fija 3,3 V', 'sensor_degradado',
       'KY-018 (fotorresistencia) dañado al instalarlo: da 0 V incluso probado en un Arduino Leonardo (30-11-2026). Al reemplazarlo, registrar el nuevo con python -m comun.sensores cambiar ... --variable luz'
  FROM DUAL
 WHERE @gpio_inicio IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM historial_sensores WHERE nodo_id = 'cama-a' AND variable = 'luz');
