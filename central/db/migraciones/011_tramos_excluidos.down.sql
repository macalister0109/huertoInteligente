-- Revierte 011: borra los tramos excluidos y sus marcas «manipulacion».
-- La tabla `lecturas` no se toca. Después, recalcular los días afectados
-- (python -m comun.analitica.recalcular) para rehacer riegos y agregados.
DELETE FROM calidad_lecturas WHERE marca = 'manipulacion';
ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco','sensor_degradado','sin_alimentacion') NOT NULL;
DROP TABLE IF EXISTS tramos_excluidos;
