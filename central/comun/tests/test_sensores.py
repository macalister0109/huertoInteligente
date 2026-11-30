"""Historial de sensores: marcas «sensor_degradado» y calibración por período (sin BD)."""

from datetime import datetime, timedelta

from comun.analitica.calidad import (SENSOR_DEGRADADO, LecturaCruda, TramoMarcado,
                                     calcular_marcas, excluidas, marcas_de_sensor)
from comun.analitica.riego import puntos_suelo
from comun.calibracion import Calibracion, porcentaje
from comun.sensores import Periodo, suelo_util
from pruebas.bd import CFG

T0 = datetime(2026, 11, 27, 20, 0)
CAMBIO = datetime(2026, 11, 30, 13, 0)
YL69 = TramoMarcado(T0, CAMBIO, SENSOR_DEGRADADO, "yl69_lm393: corrosión")


def lectura(i, t, suelo=50.0, temp=20.0, hum=60.0, mv=None):
    return LecturaCruda(i, t, suelo, temp, hum, {}, mv)


def periodo(modelo="dfrobot_v2", inicio=CAMBIO, fin=None, seco=None, mojado=None, marca=None):
    return Periodo(1, "cama-a", "suelo", modelo, inicio, fin, seco, mojado, "GPIO 25", marca, None)


# ---------------------------------------------------------------- marcas

def test_marca_solo_el_suelo_y_solo_dentro_del_periodo():
    lecturas = [lectura(1, T0 - timedelta(minutes=1)),          # antes de instalar la YL-69
                lectura(2, T0),                                 # primera de la YL-69 (incluida)
                lectura(3, CAMBIO - timedelta(seconds=30)),     # última de la YL-69
                lectura(4, CAMBIO)]                             # primera de la DFRobot (excluida)
    marcas = marcas_de_sensor(lecturas, [YL69])
    assert [(m.lectura_id, m.variable, m.marca) for m in marcas] == [
        (2, "suelo", SENSOR_DEGRADADO), (3, "suelo", SENSOR_DEGRADADO)]


def test_no_marca_lecturas_sin_dato_de_suelo():
    """Si la sonda no midió nada (ni % ni mV), no hay suelo que marcar: el aire sigue igual."""
    lecturas = [lectura(1, T0, suelo=None, mv=None), lectura(2, T0 + timedelta(minutes=1), suelo=None, mv=1609)]
    assert [m.lectura_id for m in marcas_de_sensor(lecturas, [YL69])] == [2]


def test_temperatura_y_humedad_del_aire_nunca_se_marcan():
    lecturas = [lectura(i, T0 + timedelta(minutes=i)) for i in range(5)]
    marcas = calcular_marcas(lecturas, CFG, [YL69])
    assert {m.variable for m in marcas if m.marca == SENSOR_DEGRADADO} == {"suelo"}
    fuera = excluidas(marcas)
    assert all((l.id, "temp") not in fuera and (l.id, "hum_aire") not in fuera for l in lecturas)


def test_degradadas_quedan_fuera_de_riegos_y_tendencias():
    """La YL-69 marcaba 100 %: esa subida no debe verse como riego ni como tendencia."""
    lecturas = [lectura(i, T0 + timedelta(minutes=i), suelo=100.0, mv=1609) for i in range(5)]
    lecturas.append(lectura(99, CAMBIO + timedelta(minutes=1), suelo=40.0))
    marcas = calcular_marcas(lecturas, CFG, [YL69])
    assert [p.lectura_id for p in puntos_suelo(lecturas, marcas)] == [99]


def test_tramo_abierto_marca_hasta_hoy():
    abierto = TramoMarcado(T0, None, SENSOR_DEGRADADO, "x")
    assert abierto.contiene(datetime(2030, 1, 1)) and not abierto.contiene(T0 - timedelta(seconds=1))


# ---------------------------------------------------------- calibración

def test_cada_periodo_usa_su_propia_calibracion():
    yl69 = periodo("yl69_lm393", T0, CAMBIO, 3160, 980, SENSOR_DEGRADADO)
    dfrobot = periodo(seco=2800, mojado=1200)
    # Los mismos 2000 mV significan distinta humedad según la sonda
    assert porcentaje(2000, yl69.calibracion) == 53.2
    assert porcentaje(2000, dfrobot.calibracion) == 50.0


def test_periodo_sin_calibrar_no_tiene_calibracion():
    assert periodo().calibracion is None
    assert periodo(seco=2800).calibracion is None
    assert periodo(seco=1000, mojado=1000).calibracion is None       # dos puntos iguales
    # DFRobot V2: más agua = MÁS mV, también es una calibración válida
    assert periodo(seco=142, mojado=1408).calibracion == Calibracion(142, 1408)
    assert periodo(seco=2800, mojado=1200).calibracion == Calibracion(2800, 1200)


def test_periodo_contiene_inicio_pero_no_fin():
    yl69 = periodo("yl69_lm393", T0, CAMBIO)
    assert yl69.contiene(T0) and not yl69.contiene(CAMBIO)
    assert periodo().contiene(CAMBIO)


def test_expresion_sql_del_suelo_util_excluye_sensor_degradado():
    sql = suelo_util("l")
    assert "l.suelo_prom" in sql and "sensor_degradado" in sql and "l.id" in sql
