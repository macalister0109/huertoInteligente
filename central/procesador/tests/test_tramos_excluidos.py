"""Tramos excluidos por manipulación (migración 011, tabla tramos_excluidos).

Caso real: el 30-11-2026, recién regada la maceta de la Cama A, se cambió la
planta de posición entre las 17:34 y las 18:10 (hora de Chile). El suelo cayó
de ~100 % a ~10 % y volvió a ~100 % al dejarla quieta: sin excluir ese tramo,
la vuelta parece un riego y la caída ensucia el gráfico y la tendencia.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from comun import migrar, sensores
from comun.analitica import repositorio as repo_analitica
from comun.analitica.calidad import MANIPULACION, LecturaCruda, TramoMarcado, calcular_marcas, excluidas
from comun.analitica.proceso import recalcular

from .conftest import CFG

MIN = timedelta(minutes=1)
# 30-11-2026: 17:20 en Chile = 20:20 UTC (horario de verano, UTC-3)
REGADA = datetime(2026, 11, 30, 20, 20)
DESDE = datetime(2026, 11, 30, 20, 34)      # 17:34 en Chile
HASTA = datetime(2026, 11, 30, 21, 10)      # 18:10 en Chile
MOTIVO = "Cambio de posición de la planta recién regada (sonda movida)"


def sql(bd, consulta, args=()):
    with bd.cursor() as cur:
        cur.execute(consulta, args)
        filas = list(cur.fetchall())
    bd.commit()
    return filas


def marcas(bd, marca=MANIPULACION):
    return [f["lectura_id"] for f in sql(
        bd, "SELECT lectura_id FROM calidad_lecturas WHERE marca = %s AND variable = 'suelo' "
            "ORDER BY lectura_id", (marca,))]


def huella_crudos(bd):
    return sql(bd, "SELECT id, suelo_prom, temp, hum_aire FROM lecturas ORDER BY id")


def maceta_movida(huerto):
    """Saturada (100 %), movida (10 %) dentro del tramo y saturada otra vez.
    Una lectura por minuto. Devuelve los id de las lecturas del tramo."""
    huerto.crear_cama("cama-a", "Cama A")
    huerto.serie("cama-a", REGADA, minutos=13, suelo=100.0)                  # 20:20 → 20:33
    huerto.serie("cama-a", DESDE, minutos=35, suelo=10.0)                    # 20:34 → 21:09
    huerto.serie("cama-a", HASTA, minutos=30, suelo=100.0)                   # 21:10 → 21:40
    # La primera del tramo (100 → 10 en 1 min) la descarta la validación por
    # salto: llega sin % y no hay suelo que marcar
    return [f["id"] for f in sql(huerto.bd, "SELECT id FROM lecturas WHERE medido_en >= %s "
                                            "AND medido_en < %s AND suelo_prom IS NOT NULL "
                                            "ORDER BY id", (DESDE, HASTA))]


def riegos(bd):
    return sql(bd, "SELECT inicio, fin FROM eventos_riego WHERE origen = 'detectado' ORDER BY inicio")


# ---------------------------------------------------------------------------
# Funciones puras
# ---------------------------------------------------------------------------

def test_un_tramo_de_manipulacion_excluye_solo_el_suelo():
    t0 = datetime(2026, 11, 30, 20, 0)
    lecturas = [LecturaCruda(i, t0 + i * MIN, 50.0, 20.0, 60.0, {}, 1500) for i in range(6)]
    tramo = TramoMarcado(t0 + 2 * MIN, t0 + 4 * MIN, MANIPULACION, MOTIVO)
    m = calcular_marcas(lecturas, CFG, [tramo])
    assert {(x.lectura_id, x.variable) for x in m if x.marca == MANIPULACION} == {(2, "suelo"), (3, "suelo")}
    assert excluidas(m) >= {(2, "suelo"), (3, "suelo")}
    assert not any(v != "suelo" for (_, v) in excluidas(m))


# ---------------------------------------------------------------------------
# Con la BD
# ---------------------------------------------------------------------------

@pytest.mark.bd
def test_excluir_marca_el_tramo_sin_tocar_los_crudos(huerto, bd):
    dentro = maceta_movida(huerto)
    crudos = huella_crudos(bd)

    n = sensores.excluir_tramo(bd, "cama-a", DESDE, HASTA, MOTIVO, HASTA)
    bd.commit()

    assert n == len(dentro) == 35
    assert marcas(bd) == dentro
    assert huella_crudos(bd) == crudos
    # % útil (estado, alertas, gráficos): NULL dentro del tramo, intacto fuera
    util = sql(bd, f"SELECT medido_en, {sensores.suelo_util('l')} AS util FROM lecturas l ORDER BY medido_en")
    assert all(f["util"] is None for f in util if DESDE <= f["medido_en"] < HASTA)
    assert all(f["util"] == 100.0 for f in util if not DESDE <= f["medido_en"] < HASTA)
    t, = sensores.tramos_excluidos(bd, "cama-a")
    assert (t["fecha_inicio"], t["fecha_fin"], t["motivo"]) == (DESDE, HASTA, MOTIVO)


@pytest.mark.bd
def test_recalcular_conserva_la_marca_y_quita_el_riego_falso(huerto, bd):
    dentro = maceta_movida(huerto)
    huerto.crear_cama("cama-b", "Cama B")             # otra cama: no se toca
    # Control: sin excluir, la vuelta de 10 % a 100 % parece un riego
    recalcular(bd, CFG, date(2026, 11, 30), date(2026, 11, 30), HASTA)
    assert len(riegos(bd)) == 1

    sensores.excluir_tramo(bd, "cama-a", DESDE, HASTA, MOTIVO, HASTA)
    bd.commit()
    recalcular(bd, CFG, date(2026, 11, 30), date(2026, 11, 30), HASTA + 60 * MIN)

    assert riegos(bd) == []
    assert marcas(bd) == dentro                         # el recálculo la vuelve a escribir
    assert repo_analitica.tramos_marcados(bd, "cama-b") == []


@pytest.mark.bd
@pytest.mark.parametrize("desde, hasta, motivo, error", [
    (DESDE, HASTA, "  ", "motivo"),
    (HASTA, DESDE, MOTIVO, "posterior"),
    (DESDE, DESDE, MOTIVO, "posterior"),
    (DESDE, DESDE + timedelta(days=3), MOTIVO, "2 días"),
])
def test_excluir_valida_el_tramo(huerto, bd, desde, hasta, motivo, error):
    huerto.crear_cama("cama-a", "Cama A")
    with pytest.raises(ValueError, match=error):
        sensores.excluir_tramo(bd, "cama-a", desde, hasta, motivo, HASTA)
    bd.rollback()
    assert sensores.tramos_excluidos(bd) == []


@pytest.mark.bd
def test_excluir_en_un_nodo_sin_cama_falla(bd):
    with pytest.raises(ValueError, match="No existe una cama"):
        sensores.excluir_tramo(bd, "cama-z", DESDE, HASTA, MOTIVO, HASTA)
    bd.rollback()


@pytest.mark.bd
def test_migracion_011_excluye_el_tramo_de_la_cama_a_y_se_revierte(huerto, bd):
    dentro = maceta_movida(huerto)
    sql(bd, "DELETE FROM calidad_lecturas")
    crudos = huella_crudos(bd)

    migrar.revertir(bd, "011_tramos_excluidos.sql")
    assert migrar.migrar(bd) == ["011_tramos_excluidos.sql"]

    t, = sensores.tramos_excluidos(bd, "cama-a")
    assert (t["fecha_inicio"], t["fecha_fin"]) == (DESDE, HASTA)
    assert marcas(bd) == dentro
    assert huella_crudos(bd) == crudos
    # Idempotente: volver a ejecutar sus sentencias no duplica nada
    with bd.cursor() as cur:
        for sentencia in migrar.sentencias((migrar.CARPETA / "011_tramos_excluidos.sql").read_text("utf-8")):
            cur.execute(sentencia)
    bd.commit()
    assert len(sensores.tramos_excluidos(bd)) == 1 and marcas(bd) == dentro

    # Reversible: quita la tabla y las marcas, sin tocar las lecturas
    migrar.revertir(bd, "011_tramos_excluidos.sql")
    assert huella_crudos(bd) == crudos
    assert sensores.tramos_excluidos(bd) == []
    assert huerto.contar("calidad_lecturas", "marca = 'manipulacion'") == 0
    assert migrar.migrar(bd) == ["011_tramos_excluidos.sql"]


@pytest.mark.bd
def test_migracion_011_sin_la_cama_a_solo_cambia_la_estructura(bd):
    migrar.revertir(bd, "011_tramos_excluidos.sql")
    assert migrar.migrar(bd) == ["011_tramos_excluidos.sql"]
    assert sensores.tramos_excluidos(bd) == []
