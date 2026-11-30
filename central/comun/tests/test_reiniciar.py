"""Borrón y cuenta nueva (comun/reiniciar.py): borra mediciones, conserva la configuración."""

from datetime import datetime

import pytest

from comun import reiniciar

pytestmark = pytest.mark.bd
T = datetime(2026, 11, 30, 15, 0)


def sql(bd, consulta, args=()):
    with bd.cursor() as cur:
        cur.execute(consulta, args)
        filas = list(cur.fetchall())
        ultimo = cur.lastrowid
    bd.commit()
    return filas, ultimo


def contar(bd, tabla):
    return sql(bd, f"SELECT COUNT(*) AS n FROM {tabla}")[0][0]["n"]


@pytest.fixture
def huerto_con_datos(bd):
    _, cama = sql(bd, """INSERT INTO camas (nombre, nodo_id, cal_seco_mv, cal_mojado_mv)
                         VALUES ('Cama A', 'cama-a', 142, 1408)""")
    sql(bd, "INSERT INTO nodos (nodo_id, cama_id, token_hash) VALUES ('cama-a', %s, %s)", (cama, "a" * 64))
    _, lectura = sql(bd, """INSERT INTO lecturas (cama_id, seq, medido_en, recibido_en, suelo_mv, temp)
                            VALUES (%s, 1, %s, %s, 1609, 21)""", (cama, T, T))
    sql(bd, """INSERT INTO calidad_lecturas (lectura_id, cama_id, medido_en, variable, marca, calculado_en)
               VALUES (%s, %s, %s, 'suelo', 'sensor_degradado', %s)""", (lectura, cama, T, T))
    _, alerta = sql(bd, """INSERT INTO alertas (cama_id, tipo, variable, mensaje, iniciada_en, actualizada_en)
                           VALUES (%s, 'suelo_encharcado', 'suelo', 'falsa', %s, %s)""", (cama, T, T))
    sql(bd, """INSERT INTO eventos_alerta (alerta_id, evento, lectura_medida_en, procesado_en)
               VALUES (%s, 'apertura', %s, %s)""", (alerta, T, T))
    sql(bd, """INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio, cal_seco_mv,
                   cal_mojado_mv, alimentacion) VALUES ('cama-a', 'suelo', 'dfrobot_v2', %s, 142, 1408, 'fija 3,3 V')""",
        (T,))
    sql(bd, "INSERT INTO incidencias (nodo_id, tipo, detalle, ocurrido_en) VALUES ('cama-a', 'otro', 'x', %s)", (T,))
    return cama


def test_cuenta_sin_borrar(huerto_con_datos, bd):
    filas = reiniciar.contar(bd)
    assert filas["lecturas"] == 1 and filas["alertas"] == 1 and filas["calidad_lecturas"] == 1
    assert contar(bd, "lecturas") == 1


def test_borra_las_mediciones_y_conserva_la_configuracion(huerto_con_datos, bd):
    borradas = reiniciar.borrar_mediciones(bd)
    assert borradas["lecturas"] == 1 and borradas["eventos_alerta"] == 1
    for tabla in reiniciar.TABLAS_MEDICIONES:
        assert contar(bd, tabla) == 0, tabla
    # Se conserva: la cama con su calibración, el token del nodo y el historial de sensores
    cama, = sql(bd, "SELECT cal_seco_mv, cal_mojado_mv FROM camas")[0]
    assert (cama["cal_seco_mv"], cama["cal_mojado_mv"]) == (142, 1408)
    assert contar(bd, "nodos") == 1 and contar(bd, "historial_sensores") == 1
    assert contar(bd, "cultivos") > 0


def test_exige_la_migracion_010(bd):
    assert reiniciar.migracion_aplicada(bd)
