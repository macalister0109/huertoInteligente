"""Cambio de la sonda de suelo de la Cama A (YL-69 corroída -> DFRobot V2).

De punta a punta con la BD de test: lectura del ESP32 -> ingreso -> marcas,
% calculado con la calibración del sensor del período, alertas y estado.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta

import pytest

from comun import migrar, sensores
from comun.analitica.proceso import recalcular
from procesador import repositorio as repo

from .conftest import CFG

pytestmark = pytest.mark.bd
MIN = timedelta(minutes=1)

INSTALACION = datetime(2026, 11, 27, 20, 18)        # 17:18 en Chile
CAMBIO = datetime(2026, 11, 30, 13, 0)              # 10:00 en Chile
NOTA_YL69 = "Retirada por corrosión del electrodo (electrólisis por alimentación continua)"


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

def sql(bd, consulta, args=()):
    with bd.cursor() as cur:
        cur.execute(consulta, args)
        filas = list(cur.fetchall())
        ultimo = cur.lastrowid
    bd.commit()
    return filas, ultimo


def registrar_periodos(bd, yl69=(3160, 980), dfrobot=(None, None)):
    sql(bd, """INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio, fecha_fin,
                   cal_seco_mv, cal_mojado_mv, alimentacion, marca_calidad, nota)
               VALUES ('cama-a', 'suelo', 'yl69_lm393', %s, %s, %s, %s, 'fija 3,3 V',
                       'sensor_degradado', %s)""", (INSTALACION, CAMBIO, *yl69, NOTA_YL69))
    sql(bd, """INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio,
                   cal_seco_mv, cal_mojado_mv, alimentacion)
               VALUES ('cama-a', 'suelo', 'dfrobot_v2', %s, %s, %s, 'GPIO 25 (solo al medir)')""",
        (CAMBIO, *dfrobot))


def enviar(huerto, medido_en, mv, pct=None, sensor=None, temp=21.0, hum=60.0, seq=None):
    """Mensaje como el del ESP32 (suelo_pct + suelo_mv + suelo_sensor)."""
    datos = {"nodo_id": "cama-a", "seq": seq or huerto._seq.get("cama-a", 0) + 1,
             "medido_en": medido_en.strftime("%Y-%m-%dT%H:%M:%SZ"), "temp": temp, "hum_aire": hum,
             "suelo_pct": pct, "suelo_mv": mv, "luz": None}
    if sensor is not None:
        datos["suelo_sensor"] = sensor
    huerto._seq["cama-a"] = datos["seq"]
    huerto.reloj.t = medido_en + timedelta(seconds=2)
    return huerto.proc.procesar_lectura("huerto/cama/cama-a/lectura", json.dumps(datos).encode())


def lectura(bd, lectura_id):
    filas, _ = sql(bd, "SELECT * FROM lecturas WHERE id = %s", (lectura_id,))
    return filas[0]


def marcas(bd, marca="sensor_degradado"):
    filas, _ = sql(bd, "SELECT lectura_id, variable FROM calidad_lecturas WHERE marca = %s "
                       "ORDER BY lectura_id, variable", (marca,))
    return [(f["lectura_id"], f["variable"]) for f in filas]


# ---------------------------------------------------------------------------
# Marca sensor_degradado: solo el período y la variable correctos
# ---------------------------------------------------------------------------

def test_marca_solo_el_suelo_del_periodo_de_la_yl69(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)
    antes = enviar(huerto, CAMBIO - 10 * MIN, mv=1609, pct=100)
    ultima_yl69 = enviar(huerto, CAMBIO - 30 * timedelta(seconds=1), mv=1609, pct=100)
    nueva = enviar(huerto, CAMBIO, mv=2500, sensor="dfrobot_v2")

    assert marcas(bd) == [(antes.lectura_id, "suelo"), (ultima_yl69.lectura_id, "suelo")]
    # Temperatura y humedad del aire siguen válidas y sin marca
    assert marcas(bd, "rango") == [] and marcas(bd, "salto") == []
    fila = lectura(bd, antes.lectura_id)
    assert fila["temp"] == 21.0 and fila["hum_aire"] == 60.0 and fila["valida"] == 1
    # Los crudos no se tocan: mV y % del nodo quedan como llegaron
    assert fila["suelo_mv"] == 1609 and json.loads(fila["suelo_detalle"]) == [100]
    assert fila["suelo_sensor"] == "yl69_lm393"            # asignado según el período
    assert lectura(bd, nueva.lectura_id)["suelo_sensor"] == "dfrobot_v2"


def test_sin_historial_todo_sigue_como_antes(huerto, bd):
    """Otra cama sin historial de sensores: se usa el % del nodo y no hay marcas."""
    huerto.crear_cama("cama-a", "Cama A")
    r = enviar(huerto, CAMBIO, mv=2350, pct=42)
    assert lectura(bd, r.lectura_id)["suelo_prom"] == 42.0
    assert marcas(bd) == []


# ---------------------------------------------------------------------------
# % con la calibración del sensor vigente en ese período
# ---------------------------------------------------------------------------

def test_porcentaje_con_la_calibracion_de_cada_periodo(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd, yl69=(3160, 980), dfrobot=(2800, 1200))
    vieja = enviar(huerto, CAMBIO - 5 * MIN, mv=2000, pct=99)
    nueva = enviar(huerto, CAMBIO + 5 * MIN, mv=2000, pct=99, sensor="dfrobot_v2")
    # Mismos mV, distinta sonda: cada una con su calibración. El 99 del nodo no se usa.
    assert lectura(bd, vieja.lectura_id)["suelo_prom"] == 53.2
    assert lectura(bd, nueva.lectura_id)["suelo_prom"] == 50.0
    assert json.loads(lectura(bd, nueva.lectura_id)["suelo_detalle"]) == [99]


def test_calibrar_la_sonda_nueva_no_recalcula_las_lecturas_de_la_anterior(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)
    vieja = enviar(huerto, CAMBIO - 5 * MIN, mv=2000)
    nueva = enviar(huerto, CAMBIO + 5 * MIN, mv=2000, sensor="dfrobot_v2")
    assert lectura(bd, nueva.lectura_id)["suelo_prom"] is None

    actual = sensores.periodo_actual(bd, "cama-a")
    sensores.guardar_calibracion(bd, actual.id, sensores.Calibracion(2800, 1200))
    cambiadas = sensores.recalcular_periodo(bd, cama, sensores.periodo_actual(bd, "cama-a"))
    bd.commit()
    assert cambiadas == 1
    assert lectura(bd, nueva.lectura_id)["suelo_prom"] == 50.0
    assert lectura(bd, vieja.lectura_id)["suelo_prom"] == 53.2     # sigue con la de la YL-69


def test_sensor_informado_distinto_al_del_historial_no_usa_calibracion_ajena(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd, dfrobot=(2800, 1200))
    r = enviar(huerto, CAMBIO + MIN, mv=2000, sensor="capacitivo_v1.2")
    fila = lectura(bd, r.lectura_id)
    assert fila["suelo_prom"] is None and fila["suelo_sensor"] == "capacitivo_v1.2"
    assert huerto.contar("incidencias", "tipo = 'otro' AND detalle LIKE %s", ("%capacitivo_v1.2%",)) == 1


# ---------------------------------------------------------------------------
# Sin calibración: % null y «Calibrar»
# ---------------------------------------------------------------------------

def test_sin_calibracion_el_porcentaje_es_null_y_se_pide_calibrar(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)                                   # DFRobot sin calibrar
    r = enviar(huerto, CAMBIO + MIN, mv=2600, pct=None, sensor="dfrobot_v2")
    fila = lectura(bd, r.lectura_id)
    assert fila["suelo_prom"] is None and fila["suelo_mv"] == 2600 and fila["valida"] == 1
    actual = repo.lectura_actual(bd, fila["cama_id"])
    assert sensores.aviso_suelo(bd, "cama-a", actual) == "Calibrar"
    tarjeta = huerto.tarjeta("cama-a")
    assert tarjeta["lectura"]["suelo_prom"] is None
    assert tarjeta["lectura"]["suelo_aviso"] == "Calibrar"
    # Nunca un 100 % por falta de calibración, aunque el nodo lo enviara
    r = enviar(huerto, CAMBIO + 2 * MIN, mv=2600, pct=100, sensor="dfrobot_v2")
    assert lectura(bd, r.lectura_id)["suelo_prom"] is None


def test_calibrada_no_pide_calibrar(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd, dfrobot=(2800, 1200))
    enviar(huerto, CAMBIO + MIN, mv=2000, sensor="dfrobot_v2")
    assert huerto.tarjeta("cama-a")["lectura"]["suelo_aviso"] is None


# ---------------------------------------------------------------------------
# Lecturas degradadas fuera de alertas y estado
# ---------------------------------------------------------------------------

def test_lecturas_degradadas_no_generan_alertas(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")             # tomate: ideal 30 % a 70 %
    registrar_periodos(bd)
    # La YL-69 corroída marcaba 100 % (978 mV): sería «exceso de agua»
    for i in range(5):
        r = enviar(huerto, CAMBIO - (10 - i) * MIN, mv=978)
        assert r.decisiones == [] or all(d.variable != "suelo" for d in r.decisiones)
    assert huerto.alertas(cama, "suelo_encharcado") == []
    assert huerto.alertas(cama, "suelo_seco") == []


def test_control_la_misma_lectura_sin_marca_si_alerta(huerto, bd):
    """Control del test anterior: sin historial, 978 mV con la misma calibración SÍ alerta."""
    cama = huerto.crear_cama("cama-a", "Cama A")
    sql(bd, "UPDATE camas SET cal_seco_mv = 3160, cal_mojado_mv = 980 WHERE id = %s", (cama,))
    enviar(huerto, CAMBIO - 10 * MIN, mv=978)
    assert len(huerto.alertas(cama, "suelo_encharcado")) == 1


def test_lecturas_degradadas_no_cuentan_para_el_estado(huerto, bd, proc):
    cama = huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)
    # 150 min de lecturas (más que MINUTOS_SIN_DATOS_GRIS = 120), todas degradadas
    for i in range(31):
        enviar(huerto, CAMBIO - (160 - 5 * i) * MIN, mv=978)
    # La lectura actual no tiene suelo útil: la cama no se ve «con exceso de agua»
    assert repo.lectura_actual(bd, cama)["suelo_prom"] is None
    ultimas = repo.ultima_valida_por_sensor(bd, cama, CAMBIO - timedelta(days=1))
    assert ultimas["suelo"] is None and ultimas["temperatura"] is not None
    huerto.reloj.t = CAMBIO - 10 * MIN + 2 * timedelta(seconds=1)
    proc.tick()
    estado = huerto.estado("cama-a")
    assert "exceso" not in estado["mensaje"].lower()
    assert estado["color"] == "gris"                        # el suelo cuenta como «sin datos»


def test_por_api_tampoco_alerta(huerto, bd, proc):
    """Lectura guardada por la web (POST /api/lecturas): el procesador la lee de la BD."""
    from procesador import ingreso

    cama = huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)
    payload = json.dumps({"nodo_id": "cama-a", "seq": 1, "medido_en": "2026-11-30T12:50:00Z",
                          "temp": 21, "hum_aire": 60, "suelo_pct": 100, "suelo_mv": 978})
    r = ingreso.guardar_lectura(bd, "cama-a", payload.encode(), CAMBIO, CFG)
    bd.commit()
    assert r.suelo_degradado
    huerto.reloj.t = CAMBIO
    proc.procesar_lectura_guardada(r.lectura_id)
    assert huerto.alertas(cama, "suelo_encharcado") == []


# ---------------------------------------------------------------------------
# Recálculo de la capa de análisis, corrección de la fecha y migración 009
# ---------------------------------------------------------------------------

def test_recalcular_la_capa_de_analisis_conserva_las_marcas(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd)
    ids = [enviar(huerto, CAMBIO - (5 - i) * MIN, mv=1609, pct=100).lectura_id for i in range(5)]
    recalcular(bd, CFG, date(2026, 11, 30), date(2026, 11, 30), CAMBIO, cama)
    assert marcas(bd) == [(i, "suelo") for i in ids]
    filas, _ = sql(bd, """SELECT SUM(n_lecturas) AS n, SUM(n_excluidas) AS fuera FROM agregados_hora
                           WHERE cama_id = %s AND variable = 'suelo'""", (cama,))
    assert filas[0]["n"] == 0 and filas[0]["fuera"] == 5
    filas, _ = sql(bd, """SELECT SUM(n_lecturas) AS n FROM agregados_hora
                           WHERE cama_id = %s AND variable = 'temp'""", (cama,))
    assert filas[0]["n"] == 5                                # el aire sí cuenta


def test_corregir_la_fecha_del_cambio(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    registrar_periodos(bd, yl69=(3160, 980), dfrobot=(2800, 1200))
    a = enviar(huerto, CAMBIO - 20 * MIN, mv=2000)
    b = enviar(huerto, CAMBIO - 10 * MIN, mv=2000)            # en realidad ya era la DFRobot
    r = sensores.corregir_cambio(bd, "cama-a", CAMBIO - 15 * MIN, CAMBIO)
    bd.commit()
    assert r["anterior"] == "yl69_lm393" and r["actual"] == "dfrobot_v2"
    assert marcas(bd) == [(a.lectura_id, "suelo")]
    fila_b = lectura(bd, b.lectura_id)
    assert fila_b["suelo_sensor"] == "dfrobot_v2" and fila_b["suelo_prom"] == 50.0
    assert lectura(bd, a.lectura_id)["suelo_prom"] == 53.2


def huella_crudos(bd):
    filas, _ = sql(bd, """SELECT id, seq, medido_en, suelo_mv, suelo_detalle, temp, hum_aire, lux, valida
                            FROM lecturas ORDER BY id""")
    return hashlib.sha256(repr(filas).encode()).hexdigest()


def test_migracion_009_registra_marca_y_se_revierte(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    sql(bd, "UPDATE camas SET cal_seco_mv = 3160, cal_mojado_mv = 980 WHERE id = %s", (cama,))
    # YL-69: % del nodo en suelo_detalle. El firmware nuevo (sin calibrar) ya no envía %.
    vieja = enviar(huerto, INSTALACION, mv=1609, pct=100)
    otra = enviar(huerto, datetime(2026, 11, 30, 11, 0), mv=1500, pct=100)
    nueva = enviar(huerto, CAMBIO, mv=2600, pct=None)
    sql(bd, """INSERT INTO alertas (cama_id, tipo, variable, mensaje, iniciada_en, actualizada_en)
               VALUES (%s, 'suelo_encharcado', 'suelo', 'falsa', %s, %s)""", (cama, CAMBIO, CAMBIO))
    sql(bd, "DELETE FROM calidad_lecturas")
    crudos = huella_crudos(bd)

    # La 009 sola (la 010 se prueba en test_montaje_v2.py)
    migrar.revertir(bd, "011_tramos_excluidos.sql")          # la 011 amplía calidad_lecturas.marca
    migrar.revertir(bd, "010_luz_y_montaje_v2.sql")
    migrar.revertir(bd, "009_historial_sensores.sql")
    assert migrar.migrar(bd, hasta="009_historial_sensores.sql") == ["009_historial_sensores.sql"]

    periodos = {(p.variable, p.modelo): p for p in sensores.periodos(bd, "cama-a")}
    yl69, dfrobot = periodos[("suelo", "yl69_lm393")], periodos[("suelo", "dfrobot_v2")]
    assert (yl69.fecha_inicio, yl69.fecha_fin) == (INSTALACION, CAMBIO)
    assert yl69.marca_calidad == "sensor_degradado" and yl69.nota.startswith(NOTA_YL69)
    assert (yl69.cal_seco_mv, yl69.cal_mojado_mv) == (3160, 980)
    assert dfrobot.fecha_inicio == CAMBIO and dfrobot.fecha_fin is None and dfrobot.calibracion is None
    assert {("temp_aire", "dht11"), ("hum_aire", "dht11")} <= set(periodos)
    assert all(periodos[(v, "dht11")].marca_calidad is None for v in ("temp_aire", "hum_aire"))

    assert marcas(bd) == [(vieja.lectura_id, "suelo"), (otra.lectura_id, "suelo")]
    assert huella_crudos(bd) == crudos                       # mV, % del nodo, aire: intactos
    assert lectura(bd, nueva.lectura_id)["suelo_sensor"] == "dfrobot_v2"
    assert lectura(bd, vieja.lectura_id)["suelo_sensor"] == "yl69_lm393"
    filas, _ = sql(bd, "SELECT cal_seco_mv, cal_mojado_mv FROM camas WHERE id = %s", (cama,))
    assert filas[0] == {"cal_seco_mv": None, "cal_mojado_mv": None}
    assert huerto.alertas(cama, "suelo_encharcado")[0]["estado"] == "resuelta"

    # Reversible: quita el historial y las marcas, sin tocar las lecturas
    migrar.revertir(bd, "009_historial_sensores.sql")
    assert huella_crudos(bd) == crudos
    filas, _ = sql(bd, "SELECT COUNT(*) AS n FROM information_schema.tables "
                       "WHERE table_schema = DATABASE() AND table_name = 'historial_sensores'")
    assert filas[0]["n"] == 0
    assert huerto.contar("calidad_lecturas") == 0
    # Y se puede volver a aplicar (con la 010 y la 011, la BD queda al día)
    assert migrar.migrar(bd) == ["009_historial_sensores.sql", "010_luz_y_montaje_v2.sql",
                                 "011_tramos_excluidos.sql"]
