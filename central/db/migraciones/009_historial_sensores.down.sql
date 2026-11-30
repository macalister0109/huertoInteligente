-- Revierte 009: borra el historial de sensores y las marcas «sensor_degradado».
-- Como en las demás reversiones, la tabla `lecturas` no se toca: la columna
-- suelo_sensor queda (vacía de sentido, pero sin perder lo que enviaron los
-- nodos) y al volver a aplicar la 009 se reutiliza.
-- Ojo: la calibración de la cama (camas.cal_*) queda como esté; la de la
-- YL-69 no se restaura, porque ya no corresponde a la sonda instalada.
DELETE FROM calidad_lecturas WHERE marca = 'sensor_degradado';
ALTER TABLE calidad_lecturas
    MODIFY marca ENUM('rango','salto','pegado','hueco') NOT NULL;
DROP TABLE IF EXISTS historial_sensores;
