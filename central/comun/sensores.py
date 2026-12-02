"""Historial de sensores por nodo (tabla historial_sensores, migraciones 009 y 010).

Cada sensor instalado en un nodo tiene un período [fecha_inicio, fecha_fin)
(fecha_fin NULL = el instalado hoy), con su calibración (suelo: seco/mojado;
luz: oscuro/sol), cómo se alimenta y, si corresponde, una marca de calidad
para sus lecturas.

Reglas:
* El % de humedad del suelo y el % de luz se calculan SIEMPRE con la
  calibración del sensor vigente cuando se midió la lectura. Si ese sensor no
  está calibrado, el % queda NULL: nunca se usa la calibración de otro sensor
  ni el % del nodo.
* La calibración sirve en los dos sentidos (la YL-69 da menos mV con agua, la
  DFRobot V2 más; en la luz depende del divisor del módulo).
* Un nodo SIN historial sigue como antes (calibración de la cama o % del nodo).
* Las lecturas de suelo de un período con marca_calidad («sensor_degradado» o
  «sin_alimentacion») la reciben en calidad_lecturas. Los valores crudos no se
  tocan, pero quedan fuera del estado, las alertas, los agregados, los riegos
  y las tendencias. La luz de un período marcado no cuenta para las horas de
  luz (se filtra por período, ver `luz_util`).

Uso desde la terminal (con la BD de central/.env):

    python -m comun.sensores listar [cama-a]
    python -m comun.sensores corregir-cambio cama-a "2026-11-30 10:15"     # hora de Chile
    python -m comun.sensores cambiar cama-a capacitivo_v1.2 "2026-12-15 09:00" \\
        --alimentacion "fija 3,3 V" --nota "Capacitiva v1.2"
    python -m comun.sensores cambiar cama-a ky018_ldr "2026-12-03 10:00" --variable luz \\
        --alimentacion "fija 3,3 V" --nota "KY-018 de reemplazo"
    python -m comun.sensores marcar cama-a dfrobot_v2 --marca sensor_degradado
    python -m comun.sensores excluir cama-a "2026-11-30 17:34" "2026-11-30 18:10" \\
        --motivo "Cambio de posición de la planta"
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from .calibracion import (MV_MAX, MV_MIN, Calibracion, CalibracionLuz, crear, crear_luz,
                          fuera_de_calibracion, sql_porcentaje_y_marca, sql_quitar_marca)

SUELO, TEMP_AIRE, HUM_AIRE, LUZ = "suelo", "temp_aire", "hum_aire", "luz"
VARIABLES = (SUELO, TEMP_AIRE, HUM_AIRE, LUZ)
SENSOR_DEGRADADO = "sensor_degradado"
SIN_ALIMENTACION = "sin_alimentacion"     # la sonda no recibía corriente (ej. GPIO 25 sin transistor)
MARCAS = (SENSOR_DEGRADADO, SIN_ALIMENTACION)   # marcas de un período de sensor
MANIPULACION = "manipulacion"   # tramo excluido a mano (tramos_excluidos, migración 011)
LARGO_MAX_MODELO = 40

# % de suelo «útil»: NULL si la lectura tiene una marca de sensor
# (sensor_degradado o sin_alimentacion) o cae en un tramo excluido por
# manipulación. Se usa en las consultas del estado, las alertas, la lectura
# actual y los gráficos. `{a}` es el alias de la tabla lecturas en la consulta.
_SUELO_UTIL = ("IF(EXISTS(SELECT 1 FROM calidad_lecturas q_sd WHERE q_sd.lectura_id = {a}.id "
               "AND q_sd.variable = 'suelo' AND q_sd.marca IN ('sensor_degradado', "
               "'sin_alimentacion', 'manipulacion')), NULL, {a}.suelo_prom)")

# Marca del sensor de luz vigente cuando se midió la lectura (NULL si no
# hay o si la lectura no trae luz). `{a}` = alias de lecturas. Solo con la
# migración 010.
_LUZ_MARCA = ("(SELECT h_lu.marca_calidad FROM historial_sensores h_lu "
              "WHERE h_lu.nodo_id = (SELECT c_lu.nodo_id FROM camas c_lu WHERE c_lu.id = {a}.cama_id) "
              "AND h_lu.variable = 'luz' AND {a}.medido_en >= h_lu.fecha_inicio "
              "AND (h_lu.fecha_fin IS NULL OR {a}.medido_en < h_lu.fecha_fin) "
              "AND ({a}.luz_mv IS NOT NULL OR {a}.luz_pct IS NOT NULL) "
              "ORDER BY h_lu.fecha_inicio DESC LIMIT 1)")


def suelo_util(alias: str = "lecturas") -> str:
    """Expresión SQL del % de suelo sin las lecturas de un sensor marcado."""
    return _SUELO_UTIL.format(a=alias)


def luz_marca(alias: str = "lecturas") -> str:
    """Expresión SQL de la marca del sensor de luz de la lectura (o NULL)."""
    return _LUZ_MARCA.format(a=alias)


def luz_util(alias: str = "lecturas") -> str:
    """Expresión SQL del % de luz sin las lecturas de un sensor de luz marcado
    (ej. el KY-018 dañado): no cuentan para las horas de luz."""
    return f"IF({luz_marca(alias)} IS NULL, {alias}.luz_pct, NULL)"


@dataclass(frozen=True)
class Periodo:
    id: int
    nodo_id: str
    variable: str
    modelo: str
    fecha_inicio: datetime
    fecha_fin: Optional[datetime]
    cal_seco_mv: Optional[int]
    cal_mojado_mv: Optional[int]
    alimentacion: str
    marca_calidad: Optional[str]
    nota: Optional[str]
    cal_oscuro_mv: Optional[int] = None
    cal_sol_mv: Optional[int] = None

    @property
    def calibracion(self) -> Optional[Calibracion]:
        """Suelo: seco y mojado, en cualquier sentido (None si falta o son iguales)."""
        return crear(self.cal_seco_mv, self.cal_mojado_mv)

    @property
    def calibracion_luz(self) -> Optional[CalibracionLuz]:
        """Luz: oscuro y sol, en cualquier sentido (None si falta o son iguales)."""
        return crear_luz(self.cal_oscuro_mv, self.cal_sol_mv)

    def contiene(self, t: datetime) -> bool:
        return t >= self.fecha_inicio and (self.fecha_fin is None or t < self.fecha_fin)


def _periodo(f: dict) -> Periodo:
    return Periodo(f["id"], f["nodo_id"], f["variable"], f["modelo"], f["fecha_inicio"],
                   f["fecha_fin"], f["cal_seco_mv"], f["cal_mojado_mv"], f["alimentacion"],
                   f["marca_calidad"], f["nota"], f.get("cal_oscuro_mv"), f.get("cal_sol_mv"))


def disponible(conn) -> bool:
    """¿La BD tiene la migración 009?"""
    return _tabla_existe(conn)


def con_luz(conn) -> bool:
    """¿La BD tiene la migración 010 (columnas de luz en lecturas)?"""
    with conn.cursor() as cur:
        cur.execute("""SELECT 1 FROM information_schema.columns
                        WHERE table_schema = DATABASE() AND table_name = 'lecturas'
                          AND column_name = 'luz_pct'""")
        return cur.fetchone() is not None


def _tabla_existe(conn) -> bool:
    """La BD podría no tener la migración 009 (servidor sin actualizar)."""
    with conn.cursor() as cur:
        cur.execute("""SELECT 1 FROM information_schema.tables
                        WHERE table_schema = DATABASE() AND table_name = 'historial_sensores'""")
        return cur.fetchone() is not None


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------

def periodos(conn, nodo_id: Optional[str] = None, variable: Optional[str] = None) -> list[Periodo]:
    condiciones, args = [], []
    if nodo_id is not None:
        condiciones.append("nodo_id = %s")
        args.append(nodo_id)
    if variable is not None:
        condiciones.append("variable = %s")
        args.append(variable)
    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM historial_sensores{where} "
                    "ORDER BY nodo_id, variable, fecha_inicio, id", args)
        return [_periodo(f) for f in cur.fetchall()]


def periodo_vigente(conn, nodo_id: str, variable: str, momento: datetime) -> Optional[Periodo]:
    """El sensor que medía `variable` en el nodo en ese momento (o None)."""
    with conn.cursor() as cur:
        cur.execute("""SELECT * FROM historial_sensores
                        WHERE nodo_id = %s AND variable = %s AND fecha_inicio <= %s
                          AND (fecha_fin IS NULL OR fecha_fin > %s)
                        ORDER BY fecha_inicio DESC, id DESC LIMIT 1""",
                    (nodo_id, variable, momento, momento))
        f = cur.fetchone()
    return _periodo(f) if f else None


def periodo_actual(conn, nodo_id: str, variable: str = SUELO) -> Optional[Periodo]:
    """El sensor instalado hoy (fecha_fin NULL), o None."""
    with conn.cursor() as cur:
        cur.execute("""SELECT * FROM historial_sensores
                        WHERE nodo_id = %s AND variable = %s AND fecha_fin IS NULL
                        ORDER BY fecha_inicio DESC, id DESC LIMIT 1""", (nodo_id, variable))
        f = cur.fetchone()
    return _periodo(f) if f else None


def tiene_historial(conn, nodo_id: str, variable: str = SUELO) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM historial_sensores WHERE nodo_id = %s AND variable = %s LIMIT 1",
                    (nodo_id, variable))
        return cur.fetchone() is not None


def tramos_marcados(conn, nodo_id: str, variable: str = SUELO) -> list[Periodo]:
    """Períodos con marca de calidad (para calcular las marcas de sus lecturas)."""
    return [p for p in periodos(conn, nodo_id, variable) if p.marca_calidad]


def cambios_de_sensor(conn, nodo_id: str, variable: str, desde: datetime,
                      hasta: datetime) -> list[dict]:
    """Cambios de sensor (inicio de un período que reemplaza a otro) en [desde, hasta]."""
    lista = periodos(conn, nodo_id, variable)
    cambios = []
    for anterior, nuevo in zip(lista, lista[1:]):
        # El mismo sensor con otra alimentación o calibración no es un cambio de sensor
        if anterior.modelo == nuevo.modelo:
            continue
        if desde <= nuevo.fecha_inicio <= hasta:
            cambios.append({"en": nuevo.fecha_inicio, "anterior": anterior.modelo,
                            "nuevo": nuevo.modelo, "variable": variable})
    return cambios


def calibracion_para(conn, nodo_id: str, momento: datetime,
                     modelo_informado: Optional[str] = None) -> tuple[bool, Optional[Calibracion], Optional[Periodo]]:
    """Calibración que corresponde a una lectura de suelo.

    Devuelve (con_historial, calibración, período):
    * con_historial False: el nodo no tiene historial, el que llama decide (como antes).
    * con_historial True: se usa SOLO la calibración del período (None = sin
      calibrar, el % queda NULL). Si el nodo informa otro modelo que el del
      período, tampoco hay calibración: no se mezclan sensores.
    """
    con_historial, p, coincide = _periodo_para(conn, nodo_id, SUELO, momento, modelo_informado)
    return con_historial, (p.calibracion if p is not None and coincide else None), p


def calibracion_luz_para(conn, nodo_id: str, momento: datetime,
                         modelo_informado: Optional[str] = None
                         ) -> tuple[bool, Optional[CalibracionLuz], Optional[Periodo]]:
    """Como `calibracion_para`, para la luz relativa (KY-018)."""
    con_historial, p, coincide = _periodo_para(conn, nodo_id, LUZ, momento, modelo_informado)
    return con_historial, (p.calibracion_luz if p is not None and coincide else None), p


def _periodo_para(conn, nodo_id: str, variable: str, momento: datetime,
                  modelo_informado: Optional[str]) -> tuple[bool, Optional[Periodo], bool]:
    """(con_historial, período vigente, el modelo informado coincide)."""
    if not _tabla_existe(conn) or not tiene_historial(conn, nodo_id, variable):
        return False, None, False
    p = periodo_vigente(conn, nodo_id, variable, momento)
    if p is None:
        return True, None, False
    return True, p, not modelo_informado or modelo_informado == p.modelo


CALIBRAR = "Calibrar"
CALIBRAR_LUZ = "Calibrar luz"
REVISAR_SONDA = "Revisar sonda"
DEGRADADO = "Sensor dañado"
SIN_CORRIENTE = "Sin alimentación"
TEXTO_MARCA = {SENSOR_DEGRADADO: DEGRADADO, SIN_ALIMENTACION: SIN_CORRIENTE}


def aviso_suelo(conn, nodo_id: str, lectura: Optional[dict]) -> Optional[str]:
    """Texto para mostrar en lugar del % cuando la lectura actual no lo tiene:
    «Calibrar» si la sonda midió (hay mV) pero su sensor no está calibrado,
    «Sensor dañado» si es de un período marcado, «Revisar sonda» si los mV
    quedan fuera de la calibración. None en los demás casos."""
    if not lectura or lectura.get("suelo_prom") is not None or lectura.get("suelo_mv") is None:
        return None
    if not _tabla_existe(conn):
        return None
    p = periodo_vigente(conn, nodo_id, SUELO, lectura["medido_en"])
    if p is None:
        return None
    if p.marca_calidad:
        return TEXTO_MARCA.get(p.marca_calidad, DEGRADADO)
    if p.calibracion is None:
        return CALIBRAR
    if fuera_de_calibracion(lectura["suelo_mv"], p.calibracion):
        return REVISAR_SONDA
    return None


def aviso_luz(conn, nodo_id: str, lectura: Optional[dict]) -> Optional[str]:
    """Como `aviso_suelo`, para la luz: «Calibrar luz» o «Sensor dañado»."""
    if not lectura or lectura.get("luz_pct") is not None or lectura.get("luz_mv") is None:
        return None
    if not _tabla_existe(conn):
        return None
    p = periodo_vigente(conn, nodo_id, LUZ, lectura["medido_en"])
    if p is None:
        return None
    if p.marca_calidad:
        return TEXTO_MARCA.get(p.marca_calidad, DEGRADADO)
    if p.calibracion_luz is None:
        return CALIBRAR_LUZ
    return None


# ---------------------------------------------------------------------------
# Cambios (los usa /configuracion y la terminal). Sin commit.
# ---------------------------------------------------------------------------

def guardar_calibracion(conn, periodo_id: int, cal: Optional[Calibracion]) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE historial_sensores SET cal_seco_mv = %s, cal_mojado_mv = %s WHERE id = %s",
                    (cal.seco_mv if cal else None, cal.mojado_mv if cal else None, periodo_id))


def guardar_calibracion_luz(conn, periodo_id: int, cal: Optional[CalibracionLuz]) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE historial_sensores SET cal_oscuro_mv = %s, cal_sol_mv = %s WHERE id = %s",
                    (cal.oscuro_mv if cal else None, cal.sol_mv if cal else None, periodo_id))


def _rango_periodo(p: Periodo) -> tuple[str, list[Any]]:
    if p.fecha_fin is None:
        return "", []
    return " AND medido_en < %s", [p.fecha_fin]


def recalcular_periodo_luz(conn, cama_id: int, p: Periodo) -> int:
    """Recalcula el % de luz de las lecturas del período con SU calibración
    (NULL si no tiene). Los mV no se tocan. Devuelve cuántas cambiaron."""
    cal = p.calibracion_luz
    if cal is None:
        valor, args_valor = "NULL", []
    else:
        valor = "ROUND(LEAST(100, GREATEST(0, (luz_mv - %s) * 100.0 / (%s - %s))), 1)"
        args_valor = [cal.oscuro_mv, cal.sol_mv, cal.oscuro_mv]
    extra, args_extra = _rango_periodo(p)
    sql = f"""UPDATE lecturas SET luz_pct = {valor}
               WHERE cama_id = %s AND medido_en >= %s AND luz_mv BETWEEN %s AND %s
                 AND (campos_invalidos IS NULL OR JSON_EXISTS(campos_invalidos, '$.luz_mv') = 0)
                 {extra}"""
    with conn.cursor() as cur:
        return cur.execute(sql, [*args_valor, cama_id, p.fecha_inicio, MV_MIN, MV_MAX, *args_extra])


def asignar_sensor_luz(conn, cama_id: int, p: Periodo) -> int:
    """luz_sensor de las lecturas del período que no lo traían del nodo."""
    extra, args_extra = _rango_periodo(p)
    with conn.cursor() as cur:
        return cur.execute(f"""UPDATE lecturas SET luz_sensor = %s
                                WHERE cama_id = %s AND medido_en >= %s
                                  AND (luz_mv IS NOT NULL OR luz_pct IS NOT NULL)
                                  AND (luz_sensor IS NULL OR luz_sensor <> %s){extra}""",
                           [p.modelo, cama_id, p.fecha_inicio, p.modelo, *args_extra])


def recalcular_periodo(conn, cama_id: int, p: Periodo) -> int:
    """Recalcula el % de suelo de las lecturas del período con SU calibración
    (NULL si no tiene; en cualquier sentido, la fórmula no supone seco >
    mojado). Los mV y el % original del nodo no se tocan, y las
    lecturas de otros sensores tampoco. No revive un % descartado por salto
    o rango. Las lecturas con mV fuera de la calibración quedan en NULL y
    marcadas (comun/calibracion.py). Devuelve cuántas lecturas cambiaron."""
    cal = p.calibracion
    if cal is None:
        asignacion, args_asignacion = f"suelo_prom = NULL, {sql_quitar_marca()}", []
    else:
        # Las lecturas fuera de la calibración quedan en NULL y marcadas (y se desmarcan si ahora caben)
        asignacion, args_asignacion = sql_porcentaje_y_marca(cal)
    sql = f"""UPDATE lecturas SET {asignacion}
               WHERE cama_id = %s AND medido_en >= %s AND suelo_mv BETWEEN %s AND %s
                 AND (campos_invalidos IS NULL OR JSON_EXISTS(campos_invalidos, '$.suelo') = 0)"""
    args: list[Any] = [*args_asignacion, cama_id, p.fecha_inicio, MV_MIN, MV_MAX]
    if p.fecha_fin is not None:
        sql += " AND medido_en < %s"
        args.append(p.fecha_fin)
    with conn.cursor() as cur:
        return cur.execute(sql, args)


def asignar_sensor(conn, cama_id: int, p: Periodo) -> int:
    """suelo_sensor de las lecturas del período que no lo traían del nodo."""
    sql = """UPDATE lecturas SET suelo_sensor = %s
              WHERE cama_id = %s AND medido_en >= %s
                AND (suelo_mv IS NOT NULL OR suelo_prom IS NOT NULL)
                AND (suelo_sensor IS NULL OR suelo_sensor <> %s)"""
    args: list[Any] = [p.modelo, cama_id, p.fecha_inicio, p.modelo]
    if p.fecha_fin is not None:
        sql += " AND medido_en < %s"
        args.append(p.fecha_fin)
    with conn.cursor() as cur:
        return cur.execute(sql, args)


def marcar_periodos(conn, cama_id: int, nodo_id: str, ahora: datetime) -> int:
    """Vuelve a escribir las marcas de los períodos de suelo con marca_calidad
    (idempotente). La luz no se marca en calidad_lecturas: se filtra por
    período (`luz_util`)."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM calidad_lecturas WHERE cama_id = %s AND marca IN (%s, %s)",
                    (cama_id, *MARCAS))
        return cur.execute(
            """INSERT IGNORE INTO calidad_lecturas
                   (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
               SELECT l.id, l.cama_id, l.medido_en, 'suelo', h.marca_calidad,
                      LEFT(CONCAT(h.modelo, ': ', COALESCE(h.nota, h.marca_calidad)), 255), %s
                 FROM lecturas l
                 JOIN historial_sensores h
                   ON h.nodo_id = %s AND h.variable = 'suelo' AND h.marca_calidad IS NOT NULL
                  AND l.medido_en >= h.fecha_inicio
                  AND (h.fecha_fin IS NULL OR l.medido_en < h.fecha_fin)
                WHERE l.cama_id = %s AND (l.suelo_mv IS NOT NULL OR l.suelo_prom IS NOT NULL)""",
            (ahora, nodo_id, cama_id))


def marcar_lectura(conn, lectura_id: int, cama_id: int, medido_en: datetime, p: Periodo,
                   ahora: datetime) -> None:
    """Marca una lectura recién llegada de un período marcado."""
    detalle = f"{p.modelo}: {p.nota or p.marca_calidad}"[:255]
    with conn.cursor() as cur:
        cur.execute("""INSERT IGNORE INTO calidad_lecturas
                           (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
                       VALUES (%s, %s, %s, 'suelo', %s, %s, %s)""",
                    (lectura_id, cama_id, medido_en, p.marca_calidad, detalle, ahora))


def _cama_id(conn, nodo_id: str) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM camas WHERE nodo_id = %s", (nodo_id,))
        f = cur.fetchone()
    if f is None:
        raise ValueError(f"No existe una cama con el nodo {nodo_id}")
    return f["id"]


def _sincronizar_cama(conn, cama_id: int, nodo_id: str, ahora: datetime) -> None:
    """camas.cal_* (lo que muestra /configuracion) = calibración del sensor actual."""
    p = periodo_actual(conn, nodo_id, SUELO)
    if p is None:
        return
    with conn.cursor() as cur:
        cur.execute("""UPDATE camas SET cal_seco_mv = %s, cal_mojado_mv = %s, cal_actualizada_en = %s
                        WHERE id = %s""", (p.cal_seco_mv, p.cal_mojado_mv, ahora, cama_id))


def corregir_cambio(conn, nodo_id: str, nueva_fecha: datetime, ahora: datetime,
                    variable: str = SUELO) -> dict:
    """Mueve la fecha del ÚLTIMO cambio de sensor (fin del anterior = inicio del actual).

    Después reasigna el sensor de las lecturas, recalcula el % de cada
    período con su propia calibración y vuelve a escribir las marcas.
    """
    lista = periodos(conn, nodo_id, variable)
    if len(lista) < 2:
        raise ValueError(f"{nodo_id} ({variable}) no tiene un cambio de sensor que corregir")
    anterior, actual = lista[-2], lista[-1]
    if not anterior.fecha_inicio < nueva_fecha:
        raise ValueError("La fecha nueva debe ser posterior al inicio del sensor anterior")
    if actual.fecha_fin is not None and not nueva_fecha < actual.fecha_fin:
        raise ValueError("La fecha nueva debe ser anterior al fin del sensor actual")
    with conn.cursor() as cur:
        cur.execute("UPDATE historial_sensores SET fecha_fin = %s WHERE id = %s", (nueva_fecha, anterior.id))
        cur.execute("UPDATE historial_sensores SET fecha_inicio = %s WHERE id = %s", (nueva_fecha, actual.id))
    resumen = {"anterior": anterior.modelo, "actual": actual.modelo, "lecturas_recalculadas": 0,
               "marcas": 0}
    if variable == SUELO:
        cama_id = _cama_id(conn, nodo_id)
        for p in periodos(conn, nodo_id, SUELO)[-2:]:
            asignar_sensor(conn, cama_id, p)
            resumen["lecturas_recalculadas"] += recalcular_periodo(conn, cama_id, p)
        resumen["marcas"] = marcar_periodos(conn, cama_id, nodo_id, ahora)
        _sincronizar_cama(conn, cama_id, nodo_id, ahora)
    elif variable == LUZ:
        cama_id = _cama_id(conn, nodo_id)
        for p in periodos(conn, nodo_id, LUZ)[-2:]:
            asignar_sensor_luz(conn, cama_id, p)
            resumen["lecturas_recalculadas"] += recalcular_periodo_luz(conn, cama_id, p)
    return resumen


def cambiar_sensor(conn, nodo_id: str, variable: str, modelo: str, desde: datetime,
                   alimentacion: str, nota: Optional[str], ahora: datetime,
                   marca_calidad_anterior: Optional[str] = None) -> int:
    """Registra un sensor nuevo desde `desde`: cierra el período vigente y abre otro
    (sin calibrar). `marca_calidad_anterior` marca el período que se cierra."""
    modelo = modelo.strip()
    if not modelo or len(modelo) > LARGO_MAX_MODELO:
        raise ValueError(f"El modelo debe tener entre 1 y {LARGO_MAX_MODELO} caracteres")
    if variable not in VARIABLES:
        raise ValueError(f"Variable desconocida: {variable}")
    vigente = periodo_actual(conn, nodo_id, variable)
    with conn.cursor() as cur:
        if vigente is not None:
            if not vigente.fecha_inicio < desde:
                raise ValueError("El cambio debe ser posterior al inicio del sensor actual")
            cur.execute("""UPDATE historial_sensores
                              SET fecha_fin = %s, marca_calidad = COALESCE(%s, marca_calidad)
                            WHERE id = %s""", (desde, marca_calidad_anterior, vigente.id))
        cur.execute("""INSERT INTO historial_sensores
                           (nodo_id, variable, modelo, fecha_inicio, alimentacion, nota)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (nodo_id, variable, modelo, desde, alimentacion[:60], nota))
        nuevo_id = cur.lastrowid
    if variable == SUELO:
        cama_id = _cama_id(conn, nodo_id)
        _sincronizar_cama(conn, cama_id, nodo_id, ahora)
        nuevo = periodo_actual(conn, nodo_id, SUELO)
        asignar_sensor(conn, cama_id, nuevo)
        recalcular_periodo(conn, cama_id, nuevo)
        marcar_periodos(conn, cama_id, nodo_id, ahora)
    elif variable == LUZ:
        cama_id = _cama_id(conn, nodo_id)
        nuevo = periodo_actual(conn, nodo_id, LUZ)
        asignar_sensor_luz(conn, cama_id, nuevo)
        recalcular_periodo_luz(conn, cama_id, nuevo)
    return nuevo_id


def marcar_periodo(conn, nodo_id: str, variable: str, modelo: str, marca: Optional[str],
                   ahora: datetime) -> Periodo:
    """Pone (o quita, con `marca=None`) la marca de calidad del último período de
    `modelo`, aunque ya esté cerrado. En el suelo vuelve a escribir las marcas de
    las lecturas; después hay que recalcular la capa de análisis de esos días."""
    if marca is not None and marca not in MARCAS:
        raise ValueError(f"Marca desconocida: {marca} (usa {' o '.join(MARCAS)})")
    candidatos = [p for p in periodos(conn, nodo_id, variable) if p.modelo == modelo.strip()]
    if not candidatos:
        raise ValueError(f"{nodo_id} no tiene un sensor «{modelo}» de {variable} en historial_sensores")
    p = candidatos[-1]
    with conn.cursor() as cur:
        cur.execute("UPDATE historial_sensores SET marca_calidad = %s WHERE id = %s", (marca, p.id))
    if variable == SUELO:
        marcar_periodos(conn, _cama_id(conn, nodo_id), nodo_id, ahora)
    return p


# ---------------------------------------------------------------------------
# Tramos excluidos por manipulación (tabla tramos_excluidos, migración 011)
# ---------------------------------------------------------------------------

LARGO_MAX_MOTIVO = 255


def tramos_excluidos(conn, nodo_id: Optional[str] = None) -> list[dict]:
    """Tramos excluidos (todos o de un nodo), en orden. Sin la 011, ninguno."""
    with conn.cursor() as cur:
        cur.execute("""SELECT 1 FROM information_schema.tables
                        WHERE table_schema = DATABASE() AND table_name = 'tramos_excluidos'""")
        if cur.fetchone() is None:
            return []
        if nodo_id is None:
            cur.execute("SELECT * FROM tramos_excluidos ORDER BY nodo_id, fecha_inicio, id")
        else:
            cur.execute("SELECT * FROM tramos_excluidos WHERE nodo_id = %s ORDER BY fecha_inicio, id",
                        (nodo_id,))
        return list(cur.fetchall())


def excluir_tramo(conn, nodo_id: str, desde: datetime, hasta: datetime, motivo: str,
                  ahora: datetime) -> int:
    """Registra un tramo [desde, hasta) en que se manipuló la maceta o la sonda y
    marca «manipulacion» el suelo de sus lecturas (los valores crudos no se
    tocan). Devuelve cuántas lecturas quedaron marcadas. La capa de análisis
    (riegos, agregados) se rehace con comun.analitica.recalcular."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("Falta el motivo (ej. «se cambió la planta de lugar»)")
    if len(motivo) > LARGO_MAX_MOTIVO:
        raise ValueError(f"El motivo debe tener como máximo {LARGO_MAX_MOTIVO} caracteres")
    if not desde < hasta:
        raise ValueError("El fin del tramo debe ser posterior al inicio")
    if hasta - desde > timedelta(days=2):
        raise ValueError("Un tramo de manipulación no debería durar más de 2 días: si la sonda "
                         "estuvo mal más tiempo, regístralo como cambio o sensor degradado")
    cama_id = _cama_id(conn, nodo_id)
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO tramos_excluidos (nodo_id, variable, fecha_inicio, fecha_fin, motivo)
                       VALUES (%s, 'suelo', %s, %s, %s)""", (nodo_id, desde, hasta, motivo))
        return cur.execute(
            """INSERT IGNORE INTO calidad_lecturas
                   (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
               SELECT id, cama_id, medido_en, 'suelo', %s, %s, %s
                 FROM lecturas
                WHERE cama_id = %s AND medido_en >= %s AND medido_en < %s
                  AND (suelo_mv IS NOT NULL OR suelo_prom IS NOT NULL)""",
            (MANIPULACION, motivo, ahora, cama_id, desde, hasta))


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------

def _fecha_local(texto: str, zona: ZoneInfo) -> datetime:
    """'2026-11-30 10:15' (hora de Chile) -> UTC ingenuo."""
    t = datetime.fromisoformat(texto)
    if t.tzinfo is None:
        t = t.replace(tzinfo=zona)
    return t.astimezone(timezone.utc).replace(tzinfo=None)


def _texto_local(t: Optional[datetime], zona: ZoneInfo) -> str:
    if t is None:
        return "hoy"
    return t.replace(tzinfo=timezone.utc).astimezone(zona).strftime("%d-%m-%Y %H:%M")


def main(argv: list[str] | None = None) -> int:
    from .config import Config, cargar_env
    from .db import ahora_utc, conectar

    a = argparse.ArgumentParser(prog="python -m comun.sensores",
                                description="Historial de sensores de los nodos")
    sub = a.add_subparsers(dest="orden", required=True)
    l = sub.add_parser("listar", help="muestra los períodos de cada sensor")
    l.add_argument("nodo", nargs="?")
    c = sub.add_parser("corregir-cambio", help="mueve la fecha del último cambio de sensor")
    c.add_argument("nodo")
    c.add_argument("fecha", help='hora de Chile, ej. "2026-11-30 10:15"')
    c.add_argument("--variable", default=SUELO, choices=VARIABLES)
    n = sub.add_parser("cambiar", help="registra un sensor nuevo")
    n.add_argument("nodo")
    n.add_argument("modelo", help="igual que SUELO_SENSOR_ID o LUZ_SENSOR_ID del firmware, "
                                  "ej. capacitivo_v1.2 o ky018_ldr")
    n.add_argument("fecha", help='hora de Chile, ej. "2026-12-15 09:00"')
    n.add_argument("--variable", default=SUELO, choices=VARIABLES)
    n.add_argument("--alimentacion", required=True)
    n.add_argument("--nota")
    n.add_argument("--degradado", action="store_true",
                   help="marca como sensor_degradado las lecturas del sensor que se retira")
    m = sub.add_parser("marcar", help="marca (o desmarca) un sensor ya registrado, aunque esté retirado")
    m.add_argument("nodo")
    m.add_argument("modelo", help="como aparece en «listar», ej. dfrobot_v2")
    m.add_argument("--variable", default=SUELO, choices=VARIABLES)
    grupo = m.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--marca", choices=MARCAS)
    grupo.add_argument("--quitar", action="store_true", help="quita la marca")
    e = sub.add_parser("excluir", help="excluye un tramo en que se movió la maceta o la sonda")
    e.add_argument("nodo")
    e.add_argument("desde", help='hora de Chile, ej. "2026-11-30 17:34"')
    e.add_argument("hasta", help='hora de Chile (excluida), ej. "2026-11-30 18:10"')
    e.add_argument("--motivo", required=True)
    args = a.parse_args(argv)

    cargar_env()
    cfg = Config.desde_entorno()
    zona = ZoneInfo(cfg.zona_horaria)
    conn = conectar(cfg)
    try:
        if args.orden == "listar":
            for p in periodos(conn, args.nodo):
                if p.variable == SUELO:
                    cal = p.calibracion
                    texto_cal = (f"seco {cal.seco_mv} / mojado {cal.mojado_mv} mV" if cal
                                 else "sin calibrar")
                elif p.variable == LUZ:
                    cal_luz = p.calibracion_luz
                    texto_cal = (f"oscuro {cal_luz.oscuro_mv} / sol {cal_luz.sol_mv} mV" if cal_luz
                                 else "sin calibrar")
                else:
                    texto_cal = ""
                print(f"{p.nodo_id:8} {p.variable:9} {p.modelo:16} {_texto_local(p.fecha_inicio, zona)}"
                      f" → {_texto_local(p.fecha_fin, zona):16} {p.alimentacion:28} "
                      f"{texto_cal:28} {p.marca_calidad or ''}")
            for t in tramos_excluidos(conn, args.nodo):
                print(f"{t['nodo_id']:8} {t['variable']:9} {'excluido':16} "
                      f"{_texto_local(t['fecha_inicio'], zona)} → {_texto_local(t['fecha_fin'], zona):16} "
                      f"{t['motivo']}")
            return 0
        ahora = ahora_utc()
        if args.orden == "excluir":
            desde, hasta = _fecha_local(args.desde, zona), _fecha_local(args.hasta, zona)
            n = excluir_tramo(conn, args.nodo, desde, hasta, args.motivo, ahora)
            conn.commit()
            dia_desde = desde.replace(tzinfo=timezone.utc).astimezone(zona).date()
            dia_hasta = hasta.replace(tzinfo=timezone.utc).astimezone(zona).date()
            print(f"Tramo {args.desde} → {args.hasta} excluido en {args.nodo}: {n} lecturas marcadas. "
                  "Rehaz los riegos y agregados con: python -m comun.analitica.recalcular "
                  f"--desde {dia_desde} --hasta {dia_hasta}")
            return 0
        if args.orden == "marcar":
            p = marcar_periodo(conn, args.nodo, args.variable, args.modelo,
                               None if args.quitar else args.marca, ahora)
            conn.commit()
            dia_desde = p.fecha_inicio.replace(tzinfo=timezone.utc).astimezone(zona).date()
            dia_hasta = (p.fecha_fin or ahora).replace(tzinfo=timezone.utc).astimezone(zona).date()
            print(f"{args.modelo} ({args.variable}) en {args.nodo}, "
                  f"{_texto_local(p.fecha_inicio, zona)} → {_texto_local(p.fecha_fin, zona)}: "
                  f"{'sin marca' if args.quitar else args.marca}. Rehaz los riegos y agregados con: "
                  f"python -m comun.analitica.recalcular --desde {dia_desde} --hasta {dia_hasta}")
            return 0
        if args.orden == "corregir-cambio":
            r = corregir_cambio(conn, args.nodo, _fecha_local(args.fecha, zona), ahora, args.variable)
            conn.commit()
            print(f"Cambio {r['anterior']} → {r['actual']} movido a {args.fecha}. "
                  f"{r['lecturas_recalculadas']} lecturas recalculadas, {r['marcas']} marcas.")
        else:
            cambiar_sensor(conn, args.nodo, args.variable, args.modelo, _fecha_local(args.fecha, zona),
                           args.alimentacion, args.nota, ahora,
                           SENSOR_DEGRADADO if args.degradado else None)
            conn.commit()
            print(f"Registrado {args.modelo} ({args.variable}) en {args.nodo} desde {args.fecha} "
                  "(sin calibrar: calibra en /configuracion).")
        print("Recalcula la capa de análisis de esos días: "
              "python -m comun.analitica.recalcular --desde AAAA-MM-DD --hasta AAAA-MM-DD")
        return 0
    except ValueError as e:
        conn.rollback()
        print(f"No se hizo el cambio: {e}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
