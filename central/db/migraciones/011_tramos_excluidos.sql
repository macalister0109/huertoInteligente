-- =============================================================
-- 011 — Tramos excluidos por manipulación
--
-- * tramos_excluidos: intervalos [fecha_inicio, fecha_fin) de un nodo en
--   que las lecturas de suelo no reflejan la tierra porque alguien movió la
--   maceta, sacó la sonda o la estaba instalando. A diferencia de
--   historial_sensores, NO es un cambio de sensor: no corta el período ni
--   dibuja la línea «Cambio de sensor», y la calibración no cambia.
-- * calidad_lecturas.marca: nuevo valor «manipulacion». Las lecturas de suelo
--   del tramo la reciben y quedan fuera del estado, las alertas, los
--   gráficos, los agregados, los riegos y las tendencias. Los valores crudos
--   no se tocan. La capa de análisis la vuelve a escribir en cada recálculo.
--
-- Datos de la Cama A: el 30-11-2026, entre las 17:34 y las 18:10 (hora de
-- Chile), se cambió la planta de posición recién regada: el suelo cayó a
-- 204–554 mV con la tierra saturada y volvió a ~2180 mV al dejarla quieta.
--
-- Después de aplicarla, recalcular ese día (marcas, riegos y agregados):
--     python -m comun.analitica.recalcular --desde 2026-11-30 --hasta 2026-11-30
-- Nuevos tramos:
--     python -m comun.sensores excluir cama-a "2026-12-02 10:00" "2026-12-02 10:20" --motivo "..."
--
-- Revertir con:  python -m comun.migrar --revertir 011_tramos_excluidos.sql
-- =============================================================

CREATE TABLE IF NOT EXISTS tramos_excluidos (
    id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    nodo_id       VARCHAR(40)  NOT NULL,
    variable      ENUM('suelo') NOT NULL DEFAULT 'suelo',
    fecha_inicio  DATETIME     NOT NULL COMMENT 'UTC, incluida',
    fecha_fin     DATETIME     NOT NULL COMMENT 'UTC, excluida',
    motivo        VARCHAR(255) NOT NULL,
    creado_en     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_excluidos_nodo (nodo_id, variable, fecha_inicio),
    CONSTRAINT ck_excluidos_fechas CHECK (fecha_fin > fecha_inicio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco','sensor_degradado','sin_alimentacion',
                      'manipulacion') NOT NULL;

-- ------------------------------------------------------------- Cama A
INSERT INTO tramos_excluidos (nodo_id, variable, fecha_inicio, fecha_fin, motivo)
SELECT 'cama-a', 'suelo', '2026-11-30 20:34:00', '2026-11-30 21:10:00',
       'Cambio de posición de la planta recién regada (sonda movida)'
  FROM DUAL
 WHERE EXISTS (SELECT 1 FROM camas WHERE nodo_id = 'cama-a')
   AND NOT EXISTS (SELECT 1 FROM tramos_excluidos
                    WHERE nodo_id = 'cama-a' AND fecha_inicio = '2026-11-30 20:34:00');

-- Marca de las lecturas del tramo (la misma que escribe el recálculo)
INSERT IGNORE INTO calidad_lecturas
       (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
SELECT l.id, l.cama_id, l.medido_en, 'suelo', 'manipulacion', LEFT(t.motivo, 255), UTC_TIMESTAMP()
  FROM lecturas l
  JOIN camas c ON c.id = l.cama_id
  JOIN tramos_excluidos t
    ON t.nodo_id = c.nodo_id AND t.variable = 'suelo'
   AND l.medido_en >= t.fecha_inicio AND l.medido_en < t.fecha_fin
 WHERE l.suelo_mv IS NOT NULL OR l.suelo_prom IS NOT NULL;
