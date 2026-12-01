"""Calibración de la sonda de suelo en el servidor (comun/calibracion.py)."""

import pytest

from comun.calibracion import (Calibracion, CalibracionLuz, crear_luz, de_cama, fuera_de_calibracion,
                              porcentaje, porcentaje_luz, validar, validar_luz)

CAMA_A = Calibracion(seco_mv=3160, mojado_mv=980)


@pytest.mark.parametrize("mv, esperado", [
    (3160, 0.0), (980, 100.0),
    (1700, 67.0),      # (3160-1700)*100/2180 = 66,97
    (1437, 79.0),      # lectura de la Cama A el 28-11 a las 10:48
    (3300, 0.0),       # más seco que «seco»: tope 0 %
    (900, 100.0),      # más mojado que «mojado»: tope 100 %
])
def test_porcentaje(mv, esperado):
    assert porcentaje(mv, CAMA_A) == esperado


def test_porcentaje_redondea_a_un_decimal_hacia_arriba():
    assert porcentaje(2070, Calibracion(3160, 980)) == 50.0      # 50,0
    assert porcentaje(2069, Calibracion(3160, 980)) == 50.0      # 50,046 -> 50,0
    assert porcentaje(1, Calibracion(201, 1)) == 100.0
    assert porcentaje(150, Calibracion(201, 1)) == 25.5          # 25,5


def test_de_cama():
    assert de_cama({"cal_seco_mv": 3160, "cal_mojado_mv": 980}) == CAMA_A
    assert de_cama({"cal_seco_mv": 3160, "cal_mojado_mv": None}) is None
    assert de_cama({"cal_seco_mv": None, "cal_mojado_mv": None}) is None
    # Más agua = MÁS mV (DFRobot V2): también sirve
    assert de_cama({"cal_seco_mv": 142, "cal_mojado_mv": 1408}) == Calibracion(142, 1408)
    assert de_cama({"cal_seco_mv": 980, "cal_mojado_mv": 980}) is None   # dos puntos iguales
    assert de_cama({}) is None and de_cama(None) is None


def test_validar_dos_valores():
    assert validar("3160", " 980 ") == (CAMA_A, [])


def test_validar_ambos_vacios_es_sin_calibracion():
    assert validar("", "") == (None, [])


@pytest.mark.parametrize("seco, mojado, texto", [
    ("3160", "", "los dos valores"),
    ("", "980", "los dos valores"),
    ("tres mil", "980", "número entero"),
    ("3160", "-5", "número entero"),
    ("5000", "980", "entre 0 y 3600"),
    ("1000", "950", "al menos 100 mV"),
    ("950", "1000", "al menos 100 mV"),
])
def test_validar_errores(seco, mojado, texto):
    cal, errores = validar(seco, mojado)
    assert cal is None and len(errores) == 1 and texto in errores[0]


# ------------------------------------------- montaje v2: los dos sentidos

DFROBOT = Calibracion(seco_mv=142, mojado_mv=1408)     # más agua = MÁS mV


@pytest.mark.parametrize("mv, esperado", [
    (142, 0.0), (1408, 100.0), (775, 50.0), (100, 0.0), (2000, 100.0)])
def test_porcentaje_con_mas_agua_mas_mv(mv, esperado):
    assert porcentaje(mv, DFROBOT) == esperado


def test_el_sentido_lo_dice_la_calibracion():
    assert DFROBOT.mas_agua_mas_mv and not CAMA_A.mas_agua_mas_mv


# ------------------------------------- lecturas fuera de la calibración

@pytest.mark.parametrize("mv, fuera", [
    (2182, True),      # caso real del 01-12-2026: muy por encima de «mojado» (1408)
    (1724, False),     # 1408 + 25 % de la escala (316,5): todavía cabe
    (1725, True),
    (1500, False),     # algo más húmeda que el vaso de agua: ruido normal, 100 %
    (0, False),        # 142 − 316,5 < 0: por debajo no hay mV posibles fuera
    (None, False),
])
def test_fuera_de_calibracion_dfrobot(mv, fuera):
    assert fuera_de_calibracion(mv, DFROBOT) is fuera


@pytest.mark.parametrize("mv, fuera", [(3700, False), (3710, True), (500, False), (430, True)])
def test_fuera_de_calibracion_yl69_en_los_dos_sentidos(mv, fuera):
    # YL-69: seco 3160, mojado 980; margen 545 mV -> válido entre 435 y 3705
    assert fuera_de_calibracion(mv, CAMA_A) is fuera


def test_sin_calibracion_nunca_esta_fuera():
    assert fuera_de_calibracion(2182, None) is False


def test_validar_acepta_seco_menor_que_mojado():
    assert validar("142", "1408") == (DFROBOT, [])


@pytest.mark.parametrize("mv, oscuro, sol, esperado", [
    # Más luz = MÁS mV
    (300, 300, 2900, 0.0), (2900, 300, 2900, 100.0), (1600, 300, 2900, 50.0),
    # Más luz = MENOS mV (el divisor del módulo al revés)
    (2900, 2900, 300, 0.0), (300, 2900, 300, 100.0), (1600, 2900, 300, 50.0),
    # Fuera de los puntos: se acota a 0–100
    (3300, 2900, 300, 0.0), (142, 2900, 300, 100.0)])
def test_porcentaje_luz_en_los_dos_sentidos(mv, oscuro, sol, esperado):
    assert porcentaje_luz(mv, CalibracionLuz(oscuro, sol)) == esperado


def test_validar_luz():
    assert validar_luz("2900", "300") == (CalibracionLuz(2900, 300), [])
    assert validar_luz("", "") == (None, [])
    assert "al menos 100 mV" in validar_luz("142", "142")[1][0]
    assert "los dos valores" in validar_luz("142", "")[1][0]
    assert crear_luz(142, 142) is None and crear_luz(None, 300) is None
