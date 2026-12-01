"""Cambio de la sonda de suelo en el tablero, la API, el CSV y /configuracion."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from web import nodos

from .conftest import ingresar

pytestmark = pytest.mark.bd

MIN = timedelta(minutes=1)
INSTALACION = datetime(2026, 11, 29, 13, 0)
CAMBIO = datetime(2026, 11, 30, 13, 0)          # 10:00 en Chile


@pytest.fixture
def cama(datos):
    cama_id = datos.cama("cama-a", "Cama A")
    datos.consulta("""INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio, fecha_fin,
                          cal_seco_mv, cal_mojado_mv, alimentacion, marca_calidad, nota)
                      VALUES ('cama-a', 'suelo', 'yl69_lm393', %s, %s, 3160, 980, 'fija 3,3 V',
                              'sensor_degradado', 'Retirada por corrosión del electrodo')""",
                   (INSTALACION, CAMBIO))
    datos.consulta("""INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio, alimentacion)
                      VALUES ('cama-a', 'suelo', 'dfrobot_v2', %s, 'GPIO 25 (solo al medir)')""", (CAMBIO,))
    return cama_id


@pytest.fixture
def enviar(cliente, cama, bd, reloj):
    token = nodos.crear_nodo(bd, "cama-a")

    def _enviar(seq: int, medido_en: datetime, mv: int, pct=None, sensor=None):
        reloj.t = medido_en + timedelta(seconds=2)
        cuerpo = {"nodo_id": "cama-a", "seq": seq, "medido_en": medido_en.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "temp": 23, "hum_aire": 61, "suelo_pct": pct, "suelo_mv": mv}
        if sensor:
            cuerpo["suelo_sensor"] = sensor
        r = cliente.post("/api/lecturas", headers={"Authorization": f"Bearer {token}"}, json=cuerpo)
        assert r.status_code == 201, r.get_json()
        return r
    return _enviar


def test_el_grafico_marca_el_cambio_de_sensor(cliente, cama, reloj):
    reloj.t = CAMBIO + 2 * timedelta(hours=1)
    datos = cliente.get(f"/api/camas/{cama}/serie?horas=24").get_json()
    assert datos["cambios_sensor"] == [{
        "t": int((CAMBIO - datetime(1970, 1, 1)).total_seconds() * 1000), "en": "2026-11-30T13:00:00Z",
        "anterior": "yl69_lm393", "nuevo": "dfrobot_v2", "texto": "Cambio de sensor"}]
    # Fuera del período mostrado no hay línea
    reloj.t = CAMBIO + timedelta(days=3)
    assert cliente.get(f"/api/camas/{cama}/serie?horas=24").get_json()["cambios_sensor"] == []


def test_el_grafico_no_usa_las_lecturas_degradadas(enviar, cliente, cama, reloj):
    enviar(1, CAMBIO - 30 * MIN, mv=978, pct=100)               # YL-69: 100 % falso
    enviar(2, CAMBIO + 30 * MIN, mv=2000, sensor="dfrobot_v2")   # DFRobot sin calibrar
    reloj.t = CAMBIO + 2 * timedelta(hours=1)
    puntos = cliente.get(f"/api/camas/{cama}/serie?horas=24").get_json()["puntos"]
    assert all(p["suelo"] is None for p in puntos)
    assert any(p["temp"] == 23 for p in puntos)                  # el aire sí se grafica


def test_api_ultima_pide_calibrar(enviar, cliente):
    enviar(1, CAMBIO + MIN, mv=2600, pct=100, sensor="dfrobot_v2")
    lectura = cliente.get("/api/camas/cama-a/ultima").get_json()["lectura"]
    assert lectura["suelo_pct"] is None and lectura["suelo_mv"] == 2600
    assert lectura["suelo_sensor"] == "dfrobot_v2" and lectura["suelo_aviso"] == "Calibrar"


def test_api_ultima_pide_revisar_la_sonda_fuera_de_calibracion(enviar, cliente, datos):
    # DFRobot calibrada (seco 142, mojado 1408) que marca 2182 mV: no es un 100 % real
    datos.consulta("""UPDATE historial_sensores SET cal_seco_mv = 142, cal_mojado_mv = 1408
                       WHERE modelo = 'dfrobot_v2'""")
    enviar(1, CAMBIO + MIN, mv=2182, sensor="dfrobot_v2")
    lectura = cliente.get("/api/camas/cama-a/ultima").get_json()["lectura"]
    assert lectura["suelo_pct"] is None and lectura["suelo_mv"] == 2182
    assert lectura["suelo_aviso"] == "Revisar sonda"


def test_csv_separa_los_periodos(enviar, cliente, cama):
    enviar(1, CAMBIO - 30 * MIN, mv=1609, pct=100)
    enviar(2, CAMBIO + 30 * MIN, mv=2000, sensor="dfrobot_v2")
    texto = cliente.get(f"/cama/{cama}/lecturas.csv?desde=2026-11-30&hasta=2026-11-30") \
                   .get_data().decode("utf-8").lstrip("﻿")
    cabecera, vieja, nueva = texto.splitlines()
    columnas = cabecera.split(";")
    fila_vieja = dict(zip(columnas, vieja.split(";")))
    fila_nueva = dict(zip(columnas, nueva.split(";")))
    assert fila_vieja["suelo_sensor"] == "yl69_lm393" and fila_vieja["suelo_calidad"] == "sensor_degradado"
    assert fila_vieja["suelo_mv"] == "1609"                       # el crudo sigue ahí
    assert fila_nueva["suelo_sensor"] == "dfrobot_v2" and fila_nueva["suelo_calidad"] == ""


def test_exportacion_para_analisis_trae_sensor_y_marca(enviar, cliente, cama, bd):
    from datetime import date
    from zoneinfo import ZoneInfo

    from comun.analitica import exportacion

    enviar(1, CAMBIO - 30 * MIN, mv=1609, pct=100)
    enviar(2, CAMBIO + 30 * MIN, mv=2000, sensor="dfrobot_v2")
    filas = list(exportacion.filas(bd, "lecturas", date(2026, 11, 30), date(2026, 11, 30),
                                   ZoneInfo("America/Santiago"), cama))
    assert [(f["suelo_sensor"], f["suelo_calidad"], f["excluir_suelo"], f["excluir_temp"]) for f in filas] == [
        ("yl69_lm393", "sensor_degradado", 1, 0), ("dfrobot_v2", None, 0, 0)]
    assert {"suelo_sensor", "suelo_calidad"} <= set(exportacion.COLUMNAS["lecturas"])


def test_calibrar_en_configuracion_solo_cambia_la_sonda_actual(enviar, cliente, cama, datos):
    enviar(1, CAMBIO - 30 * MIN, mv=2000, pct=100)               # YL-69: 53,2 % con su calibración
    enviar(2, CAMBIO + 30 * MIN, mv=2000, sensor="dfrobot_v2")
    csrf = ingresar(cliente)
    r = cliente.post(f"/configuracion/camas/{cama}/calibracion",
                     data={"csrf": csrf, "recalcular": "1", "cal_seco_mv": "2800", "cal_mojado_mv": "1200"})
    assert r.status_code == 302
    suelo = [f["suelo_prom"] for f in datos.consulta("SELECT suelo_prom FROM lecturas ORDER BY seq")]
    assert suelo == [53.2, 50.0]
    periodos = datos.consulta("""SELECT modelo, cal_seco_mv, cal_mojado_mv FROM historial_sensores
                                  ORDER BY fecha_inicio""")
    assert [(p["modelo"], p["cal_seco_mv"], p["cal_mojado_mv"]) for p in periodos] == [
        ("yl69_lm393", 3160, 980), ("dfrobot_v2", 2800, 1200)]
    # La lectura nueva que llega ya usa la calibración de la DFRobot
    enviar(3, CAMBIO + 31 * MIN, mv=1200, sensor="dfrobot_v2")
    assert datos.consulta("SELECT suelo_prom FROM lecturas WHERE seq = 3")[0]["suelo_prom"] == 100.0


def test_configuracion_muestra_la_sonda_instalada(cliente, cama):
    ingresar(cliente)
    html = cliente.get("/configuracion/").get_data(as_text=True)
    assert "dfrobot_v2" in html and "solo a las lecturas de esta" in html
    assert "el tablero muestra «Calibrar»" in html
