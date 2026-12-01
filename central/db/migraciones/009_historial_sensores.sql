-- =============================================================
-- 009 — Historial de sensores por nodo y marca «sensor_degradado»
--
-- * historial_sensores: qué sensor midió cada variable de cada nodo y
--   cuándo, con su calibración (suelo) y cómo se alimentaba. Un período
--   [fecha_inicio, fecha_fin) por sensor; fecha_fin NULL = el instalado hoy.
--   El % de humedad del suelo se calcula SIEMPRE con la calibración del
--   período en que se midió la lectura (comun/sensores.py). Si ese sensor
--   aún no está calibrado, el % queda NULL: nunca se usa la calibración de
--   otro sensor ni el % del nodo.
--   marca_calidad: marca que reciben en calidad_lecturas las lecturas de
--   suelo del período (ej. sensor_degradado). Así quedan fuera del estado,
--   las alertas, los agregados, los riegos y las tendencias, sin tocar sus
--   valores crudos.
-- * lecturas.suelo_sensor: sensor que midió el suelo (lo envía el nodo
--   desde el firmware de la DFRobot V2; para las anteriores se asigna según
--   historial_sensores).
-- * calidad_lecturas.marca: nuevo valor «sensor_degradado».
--
-- Datos de la Cama A (cama-a):
--   - YL-69 + LM393 desde la primera lectura hasta el cambio, marcada
--     sensor_degradado: el electrodo se corroyó por electrólisis
--     (docs/hallazgo_corrosion_y_voltaje.md).
--   - DFRobot Moisture Sensor V2 desde el cambio, sin calibrar.
--   - DHT11 (temperatura y humedad del aire) desde la primera lectura: sigue
--     siendo válido, no se marca.
--   Fecha del cambio: la primera lectura del 30-11-2026 (hora de Chile)
--   que llegó con mV pero sin % del nodo (el firmware nuevo no calibrado) o
--   con suelo_sensor = dfrobot_v2. Si todavía no hay ninguna, la hora en que
--   se aplica la migración. Se corrige con:
--       python -m comun.sensores corregir-cambio cama-a "2026-11-30 10:15"
--
-- Revertir con:  python -m comun.migrar --revertir 009_historial_sensores.sql
-- =============================================================

CREATE TABLE IF NOT EXISTS historial_sensores (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    nodo_id        VARCHAR(40)  NOT NULL,
    variable       ENUM('suelo','temp_aire','hum_aire') NOT NULL,
    modelo         VARCHAR(40)  NOT NULL COMMENT 'mismo texto que suelo_sensor del nodo, ej. dfrobot_v2',
    fecha_inicio   DATETIME     NOT NULL COMMENT 'UTC, incluida',
    fecha_fin      DATETIME     NULL COMMENT 'UTC, excluida. NULL = sensor instalado hoy',
    cal_seco_mv    SMALLINT UNSIGNED NULL COMMENT 'suelo: mV al aire o en suelo seco (0 %)',
    cal_mojado_mv  SMALLINT UNSIGNED NULL COMMENT 'suelo: mV en agua o suelo saturado (100 %)',
    alimentacion   VARCHAR(60)  NOT NULL COMMENT 'ej. fija 3,3 V · GPIO 25 solo al medir · 4-20 mA',
    marca_calidad  ENUM('sensor_degradado') NULL COMMENT 'marca que reciben las lecturas del período',
    nota           VARCHAR(500) NULL,
    creado_en      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_historial_nodo (nodo_id, variable, fecha_inicio),
    CONSTRAINT ck_historial_fechas CHECK (fecha_fin IS NULL OR fecha_fin > fecha_inicio),
    CONSTRAINT ck_historial_calibracion
        CHECK (cal_seco_mv IS NULL OR cal_mojado_mv IS NULL OR cal_seco_mv > cal_mojado_mv)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE lecturas
    ADD COLUMN IF NOT EXISTS suelo_sensor VARCHAR(40) NULL
        COMMENT 'sensor que midió el suelo (del nodo o según historial_sensores)' AFTER suelo_mv;

ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco','sensor_degradado') NOT NULL;

-- ------------------------------------------------------------- Cama A
SET @cama_a := (SELECT id FROM camas WHERE nodo_id = 'cama-a');

SET @inicio := (SELECT MIN(medido_en) FROM lecturas WHERE cama_id = @cama_a);

SET @cambio := COALESCE(
    (SELECT MIN(medido_en) FROM lecturas
      WHERE cama_id = @cama_a AND medido_en >= '2026-11-30 03:00:00'
        AND (suelo_sensor = 'dfrobot_v2' OR (suelo_mv IS NOT NULL AND suelo_detalle IS NULL))),
    UTC_TIMESTAMP());

INSERT INTO historial_sensores
       (nodo_id, variable, modelo, fecha_inicio, fecha_fin, cal_seco_mv, cal_mojado_mv,
        alimentacion, marca_calidad, nota)
SELECT 'cama-a', 'suelo', 'yl69_lm393', @inicio, @cambio, c.cal_seco_mv, c.cal_mojado_mv,
       'fija 3,3 V (pin V, continua)', 'sensor_degradado',
       'Retirada por corrosión del electrodo (electrólisis por alimentación continua). La calibración era provisional: el mojado era el mínimo registrado, no una medición en agua.'
  FROM camas c
 WHERE c.id = @cama_a AND @inicio IS NOT NULL AND @inicio < @cambio
   AND NOT EXISTS (SELECT 1 FROM historial_sensores
                    WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'yl69_lm393');

INSERT INTO historial_sensores
       (nodo_id, variable, modelo, fecha_inicio, alimentacion, nota)
SELECT 'cama-a', 'suelo', 'dfrobot_v2', @cambio, 'GPIO 25 (solo al medir)',
       'DFRobot Moisture Sensor V2 (resistiva, electrodos dorados). El ESP32 la enciende solo para medir, para frenar la corrosión. Sin calibrar al instalarla.'
  FROM DUAL
 WHERE @cama_a IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM historial_sensores
                    WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2');

INSERT INTO historial_sensores
       (nodo_id, variable, modelo, fecha_inicio, alimentacion, nota)
SELECT 'cama-a', v.variable, 'dht11', @inicio, 'fija 3,3 V', 'DHT11 (KY-015): sigue siendo válido.'
  FROM (SELECT 'temp_aire' AS variable UNION ALL SELECT 'hum_aire') v
 WHERE @inicio IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM historial_sensores h
                    WHERE h.nodo_id = 'cama-a' AND h.variable = v.variable);

-- La calibración de la cama era la de la YL-69: no sirve para la sonda nueva
UPDATE camas SET cal_seco_mv = NULL, cal_mojado_mv = NULL, cal_actualizada_en = UTC_TIMESTAMP()
 WHERE id = @cama_a AND (cal_seco_mv IS NOT NULL OR cal_mojado_mv IS NOT NULL)
   AND EXISTS (SELECT 1 FROM historial_sensores
                WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND modelo = 'dfrobot_v2'
                  AND fecha_fin IS NULL AND cal_seco_mv IS NULL AND cal_mojado_mv IS NULL);

-- Sensor de cada lectura de suelo según el período (los mV y el % no se tocan)
UPDATE lecturas l
  JOIN historial_sensores h
    ON h.nodo_id = 'cama-a' AND h.variable = 'suelo'
   AND l.medido_en >= h.fecha_inicio AND (h.fecha_fin IS NULL OR l.medido_en < h.fecha_fin)
   SET l.suelo_sensor = h.modelo
 WHERE l.cama_id = @cama_a AND l.suelo_sensor IS NULL
   AND (l.suelo_mv IS NOT NULL OR l.suelo_prom IS NOT NULL);

-- Lecturas de la DFRobot que el servidor alcanzó a calcular con la calibración
-- de la YL-69: sin calibración propia, su % queda NULL (los mV no se tocan)
UPDATE lecturas l
  JOIN historial_sensores h
    ON h.nodo_id = 'cama-a' AND h.variable = 'suelo' AND h.modelo = 'dfrobot_v2'
   AND h.cal_seco_mv IS NULL AND l.medido_en >= h.fecha_inicio
   SET l.suelo_prom = NULL
 WHERE l.cama_id = @cama_a AND l.suelo_mv IS NOT NULL AND l.suelo_prom IS NOT NULL;

-- Marca sensor_degradado (la misma que escribe el recálculo de la capa de análisis)
INSERT IGNORE INTO calidad_lecturas
       (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
SELECT l.id, l.cama_id, l.medido_en, 'suelo', 'sensor_degradado',
       LEFT(CONCAT(h.modelo, ': ', COALESCE(h.nota, 'sensor degradado')), 255), UTC_TIMESTAMP()
  FROM lecturas l
  JOIN camas c ON c.id = l.cama_id
  JOIN historial_sensores h
    ON h.nodo_id = c.nodo_id AND h.variable = 'suelo' AND h.marca_calidad = 'sensor_degradado'
   AND l.medido_en >= h.fecha_inicio AND (h.fecha_fin IS NULL OR l.medido_en < h.fecha_fin)
 WHERE l.suelo_mv IS NOT NULL OR l.suelo_prom IS NOT NULL;

-- Los avisos de suelo abiertos salieron de la sonda dañada (ej. el «exceso
-- de agua» falso): se cierran. Los de «sensor sin datos» siguen su curso.
UPDATE alertas
   SET estado = 'resuelta', resuelta_en = UTC_TIMESTAMP(), actualizada_en = UTC_TIMESTAMP()
 WHERE cama_id = @cama_a AND estado = 'abierta' AND variable = 'suelo'
   AND tipo <> 'sensor_sin_datos'
   AND EXISTS (SELECT 1 FROM historial_sensores
                WHERE nodo_id = 'cama-a' AND variable = 'suelo' AND marca_calidad = 'sensor_degradado');
