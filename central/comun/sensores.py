"""Historial de sensores por nodo (tabla historial_sensores, migración 009).

Cada sensor instalado en un nodo tiene un período [fecha_inicio, fecha_fin)
(fecha_fin NULL = el instalado hoy), con su calibración (suelo), cómo se
alimenta y, si corresponde, una marca de calidad para sus lecturas.

Reglas:
* El % de humedad del suelo se calcula SIEMPRE con la calibración del sensor
  vigente cuando se midió la lectura. Si ese sensor no está calibrado, el %
  queda NULL: nunca se usa la calibración de otro sensor ni el % del nodo.
* Un nodo SIN historial sigue como antes (calibración de la cama o % del nodo).
* Las lecturas de un período con marca_calidad (ej. «sensor_degradado») la
  reciben en calidad_lecturas. Los valores crudos no se tocan, pero quedan
  fuera del estado, las alertas, los agregados, los riegos y las tendencias.

Uso desde la terminal (con la BD de central/.env):

    python -m comun.sensores listar [cama-a]
    python -m comun.sensores corregir-cambio cama-a "2026-11-30 10:15"     # hora de Chile
    python -m comun.sensores cambiar cama-a capacitivo_v1.2 "2026-12-15 09:00" \\
        --alimentacion "fija 3,3 V" --nota "Capacitiva v1.2"
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from .calibracion import MV_MAX, MV_MIN, Calibracion

SUELO, TEMP_AIRE, HUM_AIRE = "suelo", "temp_aire", "hum_aire"
VARIABLES = (SUELO, TEMP_AIRE, HUM_AIRE)
SENSOR_DEGRADADO = "sensor_degradado"
LARGO_MAX_MODELO = 40

# % de suelo «útil»: NULL si la lectura tiene la marca sensor_degradado.
# Se usa en las consultas del estado, las alertas, la lectura actual y los
# gráficos. `{a}` es el alias de la tabla lecturas en la consulta.
_SUELO_UTIL = ("IF(EXISTS(SELECT 1 FROM calidad_lecturas q_sd WHERE q_sd.lectura_id = {a}.id "
               "AND q_sd.variable = 'suelo' AND q_sd.marca = 'sensor_degradado'), NULL, "
               "{a}.suelo_prom)")


def suelo_util(alias: str = "lecturas") -> str:
    """Expresión SQL del % de suelo sin las lecturas degradadas."""
    return _SUELO_UTIL.format(a=alias)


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

    @property
    def calibracion(self) -> Optional[Calibracion]:
        if self.cal_seco_mv is None or self.cal_mojado_mv is None:
            return None
        if self.cal_seco_mv <= self.cal_mojado_mv:
            return None
        return Calibracion(int(self.cal_seco_mv), int(self.cal_mojado_mv))

    def contiene(self, t: datetime) -> bool:
        return t >= self.fecha_inicio and (self.fecha_fin is None or t < self.fecha_fin)


def _periodo(f: dict) -> Periodo:
    return Periodo(f["id"], f["nodo_id"], f["variable"], f["modelo"], f["fecha_inicio"],
                   f["fecha_fin"], f["cal_seco_mv"], f["cal_mojado_mv"], f["alimentacion"],
                   f["marca_calidad"], f["nota"])


def disponible(conn) -> bool:
    """¿La BD tiene la migración 009?"""
    return _tabla_existe(conn)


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
    if not _tabla_existe(conn) or not tiene_historial(conn, nodo_id, SUELO):
        return False, None, None
    p = periodo_vigente(conn, nodo_id, SUELO, momento)
    if p is None:
        return True, None, None
    if modelo_informado and modelo_informado != p.modelo:
        return True, None, p
    return True, p.calibracion, p


CALIBRAR = "Calibrar"
DEGRADADO = "Sensor dañado"


def aviso_suelo(conn, nodo_id: str, lectura: Optional[dict]) -> Optional[str]:
    """Texto para mostrar en lugar del % cuando la lectura actual no lo tiene:
    «Calibrar» si la sonda midió (hay mV) pero su sensor no está calibrado,
    «Sensor dañado» si es de un período marcado. None en los demás casos."""
    if not lectura or lectura.get("suelo_prom") is not None or lectura.get("suelo_mv") is None:
        return None
    if not _tabla_existe(conn):
        return None
    p = periodo_vigente(conn, nodo_id, SUELO, lectura["medido_en"])
    if p is None:
        return None
    if p.marca_calidad:
        return DEGRADADO
    if p.calibracion is None:
        return CALIBRAR
    return None


# ---------------------------------------------------------------------------
# Cambios (los usa /configuracion y la terminal). Sin commit.
# ---------------------------------------------------------------------------

def guardar_calibracion(conn, periodo_id: int, cal: Optional[Calibracion]) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE historial_sensores SET cal_seco_mv = %s, cal_mojado_mv = %s WHERE id = %s",
                    (cal.seco_mv if cal else None, cal.mojado_mv if cal else None, periodo_id))


def recalcular_periodo(conn, cama_id: int, p: Periodo) -> int:
    """Recalcula el % de suelo de las lecturas del período con SU calibración
    (NULL si no tiene). Los mV y el % original del nodo no se tocan, y las
    lecturas de otros sensores tampoco. No revive un % descartado por salto
    o rango. Devuelve cuántas lecturas cambiaron."""
    cal = p.calibracion
    if cal is None:
        valor, args_valor = "NULL", []
    else:
        valor = "ROUND(LEAST(100, GREATEST(0, (%s - suelo_mv) * 100.0 / (%s - %s))), 1)"
        args_valor = [cal.seco_mv, cal.seco_mv, cal.mojado_mv]
    sql = f"""UPDATE lecturas SET suelo_prom = {valor}
               WHERE cama_id = %s AND medido_en >= %s AND suelo_mv BETWEEN %s AND %s
                 AND (campos_invalidos IS NULL OR JSON_EXISTS(campos_invalidos, '$.suelo') = 0)"""
    args: list[Any] = [*args_valor, cama_id, p.fecha_inicio, MV_MIN, MV_MAX]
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
    """Vuelve a escribir las marcas de los períodos con marca_calidad (idempotente)."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM calidad_lecturas WHERE cama_id = %s AND marca = %s",
                    (cama_id, SENSOR_DEGRADADO))
        return cur.execute(
            """INSERT IGNORE INTO calidad_lecturas
                   (lectura_id, cama_id, medido_en, variable, marca, detalle, calculado_en)
               SELECT l.id, l.cama_id, l.medido_en, 'suelo', h.marca_calidad,
                      LEFT(CONCAT(h.modelo, ': ', COALESCE(h.nota, 'sensor degradado')), 255), %s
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
    detalle = f"{p.modelo}: {p.nota or 'sensor degradado'}"[:255]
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
    return nuevo_id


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
    n.add_argument("modelo", help="igual que SUELO_SENSOR del firmware, ej. capacitivo_v1.2")
    n.add_argument("fecha", help='hora de Chile, ej. "2026-12-15 09:00"')
    n.add_argument("--variable", default=SUELO, choices=VARIABLES)
    n.add_argument("--alimentacion", required=True)
    n.add_argument("--nota")
    n.add_argument("--degradado", action="store_true",
                   help="marca como sensor_degradado las lecturas del sensor que se retira")
    args = a.parse_args(argv)

    cargar_env()
    cfg = Config.desde_entorno()
    zona = ZoneInfo(cfg.zona_horaria)
    conn = conectar(cfg)
    try:
        if args.orden == "listar":
            for p in periodos(conn, args.nodo):
                cal = p.calibracion
                texto_cal = f"seco {cal.seco_mv} / mojado {cal.mojado_mv} mV" if cal else "sin calibrar"
                print(f"{p.nodo_id:8} {p.variable:9} {p.modelo:16} {_texto_local(p.fecha_inicio, zona)}"
                      f" → {_texto_local(p.fecha_fin, zona):16} {p.alimentacion:28} "
                      f"{texto_cal if p.variable == SUELO else '':28} {p.marca_calidad or ''}")
            return 0
        ahora = ahora_utc()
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
            print(f"Registrado {args.modelo} en {args.nodo} desde {args.fecha} (sin calibrar: "
                  "calibra en /configuracion).")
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
