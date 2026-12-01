"""Calibración de la sonda de suelo por cama, calculada en el equipo central.

El nodo envía los mV crudos de la sonda (lecturas.suelo_mv). Si la cama tiene
sus dos puntos de calibración (camas.cal_seco_mv y camas.cal_mojado_mv), el %
de humedad se calcula aquí desde los mV, con la misma fórmula del firmware:

    % = (seco - mV) * 100 / (seco - mojado), acotado a 0–100

La fórmula sirve en los DOS sentidos: en la YL-69 más agua = menos mV (seco >
mojado) y en la DFRobot V2 más agua = MÁS mV (seco < mojado). Lo que importa
es qué valor es el 0 % y cuál el 100 %. Así el docente puede recalibrar desde
/configuracion sin conectar la placa, y aplicar la calibración nueva a las
lecturas ya guardadas con `recalcular_lecturas`.

Sin calibración en la cama se usa el % que envía el nodo, como antes.

La luz relativa (fotorresistencia KY-018) usa la misma idea con otros dos
puntos: oscuro (0 %) y sol (100 %), también en cualquier sentido.
"""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, NamedTuple, Optional

# Límites del ADC del ESP32 a 3,3 V (igual que la validación del procesador)
MV_MIN, MV_MAX = 0, 3600
# Con menos diferencia que esto entre seco y mojado, la escala no sirve
DIFERENCIA_MINIMA_MV = 100
# Una sonda bien conectada no mide más allá de sus puntos de calibración: seco
# es la sonda al aire y mojado, en un vaso de agua. Pasado ese límite con este
# margen (fracción de la escala seco–mojado), la lectura no es humedad real
# (GND suelto, cable dupont malo, sonda dañada): el % queda vacío y la tarjeta
# pide revisar la sonda, en vez de mostrar un 100 % o 0 % convincente.
# Caso real (01-12-2026): DFRobot V2 con seco 142 y mojado 1408 marcando 2182 mV.
MARGEN_FUERA_CALIBRACION = 0.25
# Clave en lecturas.campos_invalidos de una lectura de suelo fuera de calibración.
# Es distinta de «suelo» (descartes por salto o rango) para que al recalibrar
# estas lecturas se vuelvan a evaluar.
CLAVE_FUERA_CALIBRACION = "suelo_calibracion"
TIPO_FUERA_CALIBRACION = "fuera_calibracion"


class Calibracion(NamedTuple):
    seco_mv: int
    mojado_mv: int

    @property
    def mas_agua_mas_mv(self) -> bool:
        """True en sondas como la DFRobot V2 (más agua = MÁS mV)."""
        return self.mojado_mv > self.seco_mv


class CalibracionLuz(NamedTuple):
    oscuro_mv: int
    sol_mv: int

    @property
    def mas_luz_mas_mv(self) -> bool:
        return self.sol_mv > self.oscuro_mv


def crear(seco: Any, mojado: Any) -> Optional[Calibracion]:
    """Calibración de suelo con dos puntos distintos, o None."""
    if seco is None or mojado is None or int(seco) == int(mojado):
        return None
    return Calibracion(int(seco), int(mojado))


def crear_luz(oscuro: Any, sol: Any) -> Optional[CalibracionLuz]:
    """Calibración de luz con dos puntos distintos, o None."""
    if oscuro is None or sol is None or int(oscuro) == int(sol):
        return None
    return CalibracionLuz(int(oscuro), int(sol))


def de_cama(cama: Optional[dict]) -> Optional[Calibracion]:
    """La calibración de una fila de camas, o None si le falta algún punto."""
    if not cama:
        return None
    return crear(cama.get("cal_seco_mv"), cama.get("cal_mojado_mv"))


def _dos_puntos(mv: float, cero_mv: int, cien_mv: int) -> float:
    """% (1 decimal, 0–100) entre dos puntos, en cualquier sentido."""
    pct = (float(mv) - cero_mv) * 100.0 / (cien_mv - cero_mv)
    pct = min(100.0, max(0.0, pct))
    return float(Decimal(str(pct)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def limites_validos(cal: Calibracion) -> tuple[float, float]:
    """(mínimo, máximo) en mV que puede medir la sonda con esta calibración."""
    margen = abs(cal.mojado_mv - cal.seco_mv) * MARGEN_FUERA_CALIBRACION
    return (min(cal.seco_mv, cal.mojado_mv) - margen, max(cal.seco_mv, cal.mojado_mv) + margen)


def fuera_de_calibracion(mv: Optional[float], cal: Optional[Calibracion]) -> bool:
    """True si los mV quedan claramente fuera de los puntos seco y mojado."""
    if mv is None or cal is None:
        return False
    minimo, maximo = limites_validos(cal)
    return not minimo <= float(mv) <= maximo


def detalle_fuera_calibracion(mv: float, cal: Calibracion) -> str:
    return (f"suelo_mv {int(round(mv))} fuera de la calibración (seco {cal.seco_mv}, "
            f"mojado {cal.mojado_mv} mV): revisar la sonda")


def _sql_fuera(cal: Calibracion) -> tuple[str, list[Any]]:
    """Condición SQL «suelo_mv fuera de calibración» y sus argumentos."""
    minimo, maximo = limites_validos(cal)
    return "(suelo_mv < %s OR suelo_mv > %s)", [minimo, maximo]


def sql_porcentaje_y_marca(cal: Calibracion) -> tuple[str, list[Any]]:
    """Fragmento `SET` que recalcula suelo_prom con la calibración y marca (o
    desmarca) en campos_invalidos las lecturas fuera de calibración. Lo usan
    los recálculos de lecturas guardadas (aquí y en comun/sensores.py)."""
    fuera, args_fuera = _sql_fuera(cal)
    valor = "ROUND(LEAST(100, GREATEST(0, (%s - suelo_mv) * 100.0 / (%s - %s))), 1)"
    args_valor = [cal.seco_mv, cal.seco_mv, cal.mojado_mv]
    clave = f"'$.{CLAVE_FUERA_CALIBRACION}'"
    detalle = ("CONCAT('suelo_mv ', suelo_mv, ' fuera de la calibración (seco ', %s, ', mojado ', %s, "
               "' mV): revisar la sonda')")
    sql = (f"suelo_prom = IF({fuera}, NULL, {valor}), "
           f"campos_invalidos = IF({fuera}, "
           f"JSON_SET(COALESCE(campos_invalidos, '{{}}'), {clave}, "
           f"JSON_OBJECT('valor', suelo_mv, 'tipo', '{TIPO_FUERA_CALIBRACION}', 'detalle', {detalle})), "
           f"IF(campos_invalidos IS NULL, NULL, JSON_REMOVE(campos_invalidos, {clave})))")
    args = [*args_fuera, *args_valor, *args_fuera, cal.seco_mv, cal.mojado_mv]
    return sql, args


def sql_quitar_marca() -> str:
    """Fragmento `SET` que quita la marca de fuera de calibración (sin calibración no hay límites)."""
    return (f"campos_invalidos = IF(campos_invalidos IS NULL, NULL, "
            f"JSON_REMOVE(campos_invalidos, '$.{CLAVE_FUERA_CALIBRACION}'))")


def sql_marcada() -> str:
    """Condición SQL: la lectura está marcada como fuera de calibración."""
    return (f"(campos_invalidos IS NOT NULL AND "
            f"JSON_EXISTS(campos_invalidos, '$.{CLAVE_FUERA_CALIBRACION}') = 1)")


def porcentaje(mv: float, cal: Calibracion) -> float:
    """% de humedad (1 decimal, 0–100) para unos mV con esta calibración."""
    return _dos_puntos(mv, cal.seco_mv, cal.mojado_mv)


def porcentaje_luz(mv: float, cal: CalibracionLuz) -> float:
    """% de luz relativa (1 decimal, 0–100) para unos mV con esta calibración."""
    return _dos_puntos(mv, cal.oscuro_mv, cal.sol_mv)


def validar(seco: Any, mojado: Any) -> tuple[Optional[Calibracion], list[str]]:
    """Valida los dos valores de suelo de un formulario. Ambos vacíos = sin
    calibración. Sirve en los dos sentidos (seco mayor o menor que mojado)."""
    puntos, errores = _validar_puntos(seco, mojado, "Seco", "Mojado",
                                      "Escribe los dos valores (seco y mojado), o deja ambos "
                                      "vacíos para usar el % que calcula la placa.")
    if errores:
        return None, errores
    if puntos is None:
        return None, []
    seco_mv, mojado_mv = puntos
    if abs(seco_mv - mojado_mv) < DIFERENCIA_MINIMA_MV:
        return None, [f"Seco ({seco_mv} mV) y mojado ({mojado_mv} mV) deben diferir al menos "
                      f"{DIFERENCIA_MINIMA_MV} mV. El sentido da igual: la YL-69 da menos mV "
                      "con agua y la DFRobot V2, más."]
    return Calibracion(seco_mv, mojado_mv), []


def validar_luz(oscuro: Any, sol: Any) -> tuple[Optional[CalibracionLuz], list[str]]:
    """Valida los dos valores de luz de un formulario (oscuro y sol)."""
    puntos, errores = _validar_puntos(oscuro, sol, "Oscuro", "Sol",
                                      "Escribe los dos valores (oscuro y sol), o deja ambos "
                                      "vacíos (luz sin calibrar).")
    if errores:
        return None, errores
    if puntos is None:
        return None, []
    oscuro_mv, sol_mv = puntos
    if abs(oscuro_mv - sol_mv) < DIFERENCIA_MINIMA_MV:
        return None, [f"Oscuro ({oscuro_mv} mV) y sol ({sol_mv} mV) deben diferir al menos "
                      f"{DIFERENCIA_MINIMA_MV} mV: revisa que el sensor cambie al taparlo."]
    return CalibracionLuz(oscuro_mv, sol_mv), []


def _validar_puntos(a: Any, b: Any, nombre_a: str, nombre_b: str,
                    falta_uno: str) -> tuple[Optional[tuple[int, int]], list[str]]:
    """(a, b) en mV enteros dentro del rango del ADC. None si ambos vacíos."""
    errores: list[str] = []
    valores = []
    for texto, nombre in ((a, nombre_a), (b, nombre_b)):
        texto = ("" if texto is None else str(texto)).strip()
        if texto == "":
            valores.append(None)
            continue
        if not texto.isdigit():
            errores.append(f"{nombre}: «{texto}» debe ser un número entero de mV.")
            valores.append(None)
            continue
        valor = int(texto)
        if not MV_MIN <= valor <= MV_MAX:
            errores.append(f"{nombre}: debe estar entre {MV_MIN} y {MV_MAX} mV.")
        valores.append(valor)
    if errores:
        return None, errores
    if valores[0] is None and valores[1] is None:
        return None, []
    if valores[0] is None or valores[1] is None:
        return None, [falta_uno]
    return (valores[0], valores[1]), []


def guardar(conn, cama_id: int, cal: Optional[Calibracion], ahora: datetime) -> None:
    with conn.cursor() as cur:
        cur.execute("""UPDATE camas SET cal_seco_mv = %s, cal_mojado_mv = %s,
                              cal_actualizada_en = %s WHERE id = %s""",
                    (cal.seco_mv if cal else None, cal.mojado_mv if cal else None, ahora, cama_id))


def recalcular_lecturas(conn, cama_id: int, cal: Calibracion,
                        desde: Optional[datetime] = None) -> int:
    """Aplica la calibración a las lecturas guardadas que tienen mV.

    Sirve en los dos sentidos (la fórmula no supone seco > mojado).
    Solo cambia suelo_prom de las lecturas cuyo suelo NO fue descartado (las
    que tienen suelo_prom, o que estaban fuera de la calibración anterior). Las
    que quedan fuera de la calibración nueva pasan a NULL y se marcan. Los mV crudos y el % original del nodo
    (suelo_detalle) no se tocan, así que se puede repetir con otra
    calibración. Devuelve cuántas lecturas cambiaron.
    """
    asignacion, args_asignacion = sql_porcentaje_y_marca(cal)
    sql = [f"""UPDATE lecturas SET {asignacion}
               WHERE cama_id = %s AND suelo_mv IS NOT NULL
                 AND (suelo_prom IS NOT NULL OR {sql_marcada()})
                 AND suelo_mv BETWEEN %s AND %s"""]
    args: list[Any] = [*args_asignacion, cama_id, MV_MIN, MV_MAX]
    if desde is not None:
        sql.append("AND medido_en >= %s")
        args.append(desde)
    with conn.cursor() as cur:
        return cur.execute(" ".join(sql), args)


def restaurar_lecturas(conn, cama_id: int) -> int:
    """Al quitar la calibración: suelo_prom vuelve al % que envió el nodo."""
    with conn.cursor() as cur:
        return cur.execute(f"""UPDATE lecturas
                                  SET suelo_prom = ROUND(JSON_VALUE(suelo_detalle, '$[0]'), 1),
                                      {sql_quitar_marca()}
                                WHERE cama_id = %s AND suelo_mv IS NOT NULL
                                  AND (suelo_prom IS NOT NULL OR {sql_marcada()})
                                  AND JSON_VALUE(suelo_detalle, '$[0]') BETWEEN 0 AND 100""",
                           (cama_id,))


def primera_lectura(conn, cama_id: int) -> Optional[datetime]:
    with conn.cursor() as cur:
        cur.execute("SELECT MIN(medido_en) AS t FROM lecturas WHERE cama_id = %s", (cama_id,))
        fila = cur.fetchone()
    return fila["t"] if fila else None


def mv_actual(conn, cama_id: int, lecturas: int = 10, minutos: int = 10,
              desde: Optional[datetime] = None) -> Optional[dict]:
    """mV actuales de la cama (para «usar la lectura actual»).

    Promedia las últimas `lecturas` con mV de los `minutos` anteriores a la
    más reciente (unos 5 min a 30 s): una sola lectura de la YL-69 es ruidosa.
    `desde`: solo lecturas del sensor instalado hoy (inicio de su período), para
    no calibrar una sonda con los mV de la anterior.
    Devuelve {"mv": int, "lecturas": n, "medido_en": hora de la última} o None.
    """
    with conn.cursor() as cur:
        cur.execute("""SELECT suelo_mv, medido_en FROM lecturas
                        WHERE cama_id = %s AND valida = 1 AND suelo_mv IS NOT NULL
                          AND medido_en >= %s
                        ORDER BY medido_en DESC, id DESC LIMIT %s""",
                    (cama_id, desde or datetime(1970, 1, 1), lecturas))
        filas = list(cur.fetchall())
    if not filas:
        return None
    ultima = filas[0]["medido_en"]
    cercanas = [f["suelo_mv"] for f in filas if (ultima - f["medido_en"]).total_seconds() <= minutos * 60]
    return {"mv": int(round(sum(cercanas) / len(cercanas))), "lecturas": len(cercanas),
            "medido_en": ultima}
