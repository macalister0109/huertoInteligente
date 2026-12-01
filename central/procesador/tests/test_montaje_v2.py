"""Montaje v2 de la Cama A (30-11-2026): luz KY-018, DFRobot V2 con más agua =
más mV, sonda sin alimentación por el GPIO 25 y migración 010.

De punta a punta con la BD de test: lectura del ESP32 -> ingreso -> % con la
calibración del período (suelo y luz), marcas, alertas y exportación.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from comun import migrar, sensores
from comun.analitica import exportacion
from procesador import repositorio as repo

pytestmark = pytest.mark.bd
MIN = timedelta(minutes=1)
CHILE = ZoneInfo("America/Santiago")

INSTALACION = datetime(2026, 11, 27, 20, 18)        # YL-69
CAMBIO = datetime(2026, 11, 30, 13, 0)              # DFRobot V2 con VCC en el GPIO 25
FIJA = datetime(2026, 11, 30, 18, 30)               # la sonda pasa al pin V (VCC fijo)


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

def sql(bd, consulta, args=()):
    with bd.cursor() as cur:
        cur.execute(consulta, args)
        filas = list(cur.fetchall())
    bd.commit()
    return filas


def periodo(bd, variable, modelo, inicio, fin=None, alimentacion="fija 3,3 V", marca=None,
            seco=None, mojado=None, oscuro=None, sol=None):
    sql(bd, """INSERT INTO historial_sensores (nodo_id, variable, modelo, fecha_inicio, fecha_fin,
                   cal_seco_mv, cal_mojado_mv, cal_oscuro_mv, cal_sol_mv, alimentacion, marca_calidad)
               VALUES ('cama-a', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (variable, modelo, inicio, fin, seco, mojado, oscuro, sol, alimentacion, marca))


def enviar(huerto, medido_en, suelo_mv=None, luz_mv=None, luz_pct=None, suelo_pct=None,
           suelo_sensor="dfrobot_v2", luz_sensor="ky018_ldr", temp=21.0, hum=60.0):
    """Mensaje como el del firmware montaje v2."""
    seq = huerto._seq.get("cama-a", 0) + 1
    huerto._seq["cama-a"] = seq
    datos = {"nodo_id": "cama-a", "seq": seq, "medido_en": medido_en.strftime("%Y-%m-%dT%H:%M:%SZ"),
             "temp": temp, "hum_aire": hum, "suelo_pct": suelo_pct, "suelo_mv": suelo_mv,
             "suelo_sensor": suelo_sensor, "luz_pct": luz_pct, "luz_mv": luz_mv,
             "luz_sensor": luz_sensor, "luz": None}
    huerto.reloj.t = medido_en + timedelta(seconds=2)
    return huerto.proc.procesar_lectura("huerto/cama/cama-a/lectura", json.dumps(datos).encode())


def lectura(bd, lectura_id):
    return sql(bd, "SELECT * FROM lecturas WHERE id = %s", (lectura_id,))[0]


def marcas(bd, marca):
    return [f["lectura_id"] for f in sql(
        bd, "SELECT lectura_id FROM calidad_lecturas WHERE marca = %s ORDER BY lectura_id", (marca,))]


# ---------------------------------------------------------------------------
# Suelo: DFRobot V2, más agua = MÁS mV
# ---------------------------------------------------------------------------

def test_dfrobot_calibrada_al_reves_que_la_yl69(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "suelo", "dfrobot_v2", FIJA, seco=142, mojado=1408)
    al_aire = enviar(huerto, FIJA + 5 * MIN, suelo_mv=142)
    en_agua = enviar(huerto, FIJA + 10 * MIN, suelo_mv=1408)
    a_medias = enviar(huerto, FIJA + 15 * MIN, suelo_mv=775)
    assert lectura(bd, al_aire.lectura_id)["suelo_prom"] == 0.0
    assert lectura(bd, en_agua.lectura_id)["suelo_prom"] == 100.0
    assert lectura(bd, a_medias.lectura_id)["suelo_prom"] == 50.0


def test_sonda_sin_alimentacion_no_alerta_ni_cuenta(huerto, bd):
    """Con VCC en el GPIO 25 la sonda no encendía: 142 mV fijos. Calibrada,
    eso sería 0 % (suelo seco). Con la marca sin_alimentacion no alerta."""
    cama = huerto.crear_cama("cama-a", "Cama A")             # tomate: ideal 30 % a 70 %
    periodo(bd, "suelo", "dfrobot_v2", CAMBIO, FIJA, alimentacion="GPIO 25 (solo al medir)",
            marca="sin_alimentacion", seco=142, mojado=1408)
    ids = [enviar(huerto, FIJA - (30 - 5 * i) * MIN, suelo_mv=142).lectura_id for i in range(5)]
    assert marcas(bd, "sin_alimentacion") == ids
    assert huerto.alertas(cama, "suelo_seco") == []
    assert repo.lectura_actual(bd, cama)["suelo_prom"] is None
    # El aire de esas lecturas sigue valiendo
    assert lectura(bd, ids[0])["temp"] == 21.0
    assert sensores.aviso_suelo(bd, "cama-a", repo.lectura_actual(bd, cama)) == "Sin alimentación"


def test_control_sin_marca_la_misma_lectura_si_alerta(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "suelo", "dfrobot_v2", CAMBIO, seco=142, mojado=1408)
    for i in range(5):
        enviar(huerto, FIJA - (30 - 5 * i) * MIN, suelo_mv=142)
    assert len(huerto.alertas(cama, "suelo_seco")) == 1


# ---------------------------------------------------------------------------
# Sonda fuera de calibración (01-12-2026): 2182 mV con «mojado» en 1408
# ---------------------------------------------------------------------------

def test_sonda_fuera_de_calibracion_pide_revisarla_en_vez_de_marcar_100(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")             # tomate: ideal 30 % a 70 %
    periodo(bd, "suelo", "dfrobot_v2", FIJA, seco=142, mojado=1408)
    # Suelo de verdad muy mojado (100 %, dentro del margen): alerta de encharcado
    enviar(huerto, FIJA + 5 * MIN, suelo_mv=1500)
    assert len(huerto.alertas(cama, "suelo_encharcado")) == 1
    assert huerto.estado("cama-a")["color"] == "rojo"

    # Se suelta el GND: la sonda marca 2182 mV, imposible con esta calibración
    r = enviar(huerto, FIJA + 10 * MIN, suelo_mv=2182)
    fila = lectura(bd, r.lectura_id)
    assert fila["suelo_prom"] is None and fila["suelo_mv"] == 2182 and fila["valida"] == 1
    assert "suelo_calibracion" in json.loads(fila["campos_invalidos"])
    # El encharcado no era real: se cierra, y la cama queda en gris al instante
    assert huerto.alertas(cama, "suelo_encharcado")[0]["estado"] == "resuelta"
    estado = huerto.estado("cama-a")
    assert estado["color"] == "gris"
    assert estado["mensaje"] == "Revisar la sonda de suelo: mide fuera de su calibración"
    actual = repo.lectura_actual(bd, cama)
    assert sensores.aviso_suelo(bd, "cama-a", actual) == "Revisar sonda"
    assert huerto.tarjeta("cama-a")["lectura"]["suelo_aviso"] == "Revisar sonda"

    # Se arregla el cable: vuelve a medir bien y la cama sale del gris
    enviar(huerto, FIJA + 15 * MIN, suelo_mv=775)
    assert huerto.estado("cama-a")["color"] == "verde"


def test_por_https_la_sonda_fuera_de_calibracion_tambien_cierra_el_encharcado(huerto, bd):
    """Camino del ESP32 en el servidor: la web guarda la lectura y avisa al procesador."""
    from procesador import ingreso
    cama = huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "suelo", "dfrobot_v2", FIJA, seco=142, mojado=1408)

    def por_api(medido_en, mv):
        cuerpo = {"nodo_id": "cama-a", "seq": int(medido_en.timestamp()) % 100000,
                  "medido_en": medido_en.strftime("%Y-%m-%dT%H:%M:%SZ"), "temp": 21.0,
                  "hum_aire": 60.0, "suelo_mv": mv, "suelo_sensor": "dfrobot_v2"}
        huerto.reloj.t = medido_en + timedelta(seconds=2)
        r = ingreso.guardar_lectura(bd, "cama-a", json.dumps(cuerpo).encode(), huerto.reloj.t,
                                    huerto.proc.cfg)
        bd.commit()
        return huerto.proc.procesar_lectura_guardada(r.lectura_id)

    por_api(FIJA + 5 * MIN, 1500)
    assert len(huerto.alertas(cama, "suelo_encharcado")) == 1
    por_api(FIJA + 10 * MIN, 2182)
    assert huerto.alertas(cama, "suelo_encharcado")[0]["estado"] == "resuelta"
    assert huerto.estado("cama-a")["color"] == "gris"


def test_recalibrar_marca_y_desmarca_las_lecturas_guardadas(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    # Con una calibración muy amplia, 2182 mV es un % normal
    periodo(bd, "suelo", "dfrobot_v2", FIJA, seco=142, mojado=3000)
    # (primero la normal: una bajada de 71 % a 22 % en 1 min se descartaría por salto)
    normal_id, fuera_id = [enviar(huerto, FIJA + (5 + i) * MIN, suelo_mv=mv).lectura_id
                           for i, mv in enumerate((775, 2182))]
    assert lectura(bd, fuera_id)["suelo_prom"] == 71.4

    p = sensores.periodo_actual(bd, "cama-a")
    sensores.guardar_calibracion(bd, p.id, sensores.crear(142, 1408))
    sensores.recalcular_periodo(bd, cama, sensores.periodo_actual(bd, "cama-a"))
    bd.commit()
    fuera, normal = lectura(bd, fuera_id), lectura(bd, normal_id)
    assert fuera["suelo_prom"] is None
    assert json.loads(fuera["campos_invalidos"])["suelo_calibracion"]["valor"] == 2182
    assert normal["suelo_prom"] == 50.0 and normal["campos_invalidos"] is None

    # Volver a la calibración amplia la revive y le quita la marca
    sensores.guardar_calibracion(bd, p.id, sensores.crear(142, 3000))
    sensores.recalcular_periodo(bd, cama, sensores.periodo_actual(bd, "cama-a"))
    bd.commit()
    revivida = lectura(bd, fuera_id)
    assert revivida["suelo_prom"] == 71.4
    assert "suelo_calibracion" not in json.loads(revivida["campos_invalidos"] or "{}")


# ---------------------------------------------------------------------------
# Luz relativa (KY-018): % con la calibración del período
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("oscuro, sol, mv, esperado", [
    (300, 2900, 1600, 50.0),       # más luz = más mV
    (2900, 300, 1600, 50.0),       # más luz = MENOS mV (sentido invertido)
    (2900, 300, 820, 80.0),
    (2900, 300, 3200, 0.0),        # más oscuro que el punto «oscuro»: 0 %
])
def test_luz_con_la_calibracion_del_periodo(huerto, bd, oscuro, sol, mv, esperado):
    huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "luz", "ky018_ldr", CAMBIO, oscuro=oscuro, sol=sol)
    r = enviar(huerto, FIJA, luz_mv=mv, luz_pct=7)          # el 7 % del nodo no se usa
    fila = lectura(bd, r.lectura_id)
    assert fila["luz_pct"] == esperado and fila["luz_mv"] == mv and fila["luz_sensor"] == "ky018_ldr"


def test_luz_sin_calibrar_queda_null_y_pide_calibrar(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "luz", "ky018_ldr", CAMBIO)
    r = enviar(huerto, FIJA, luz_mv=1500, luz_pct=55)
    assert lectura(bd, r.lectura_id)["luz_pct"] is None
    actual = sql(bd, f"""SELECT medido_en, luz_mv, {sensores.luz_util('l')} AS luz_pct
                           FROM lecturas l WHERE cama_id = %s""", (cama,))[0]
    assert sensores.aviso_luz(bd, "cama-a", actual) == "Calibrar luz"


def test_luz_sin_historial_usa_el_porcentaje_del_nodo(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    r = enviar(huerto, FIJA, luz_mv=1500, luz_pct=55.25, luz_sensor=None)
    fila = lectura(bd, r.lectura_id)
    assert fila["luz_pct"] == 55.3 and fila["luz_sensor"] is None


def test_luz_fuera_de_rango_se_descarta_sin_invalidar_la_lectura(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    r = enviar(huerto, FIJA, luz_mv=9999, luz_pct=140, luz_sensor=None)
    fila = lectura(bd, r.lectura_id)
    assert fila["luz_mv"] is None and fila["luz_pct"] is None and fila["valida"] == 1
    assert set(json.loads(fila["campos_invalidos"])) == {"luz_mv", "luz_pct"}


def test_luz_de_un_sensor_marcado_no_es_util(huerto, bd):
    """El KY-018 dañado: su luz no cuenta (horas de luz, tablero)."""
    cama = huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "luz", "ky018_ldr", CAMBIO, FIJA, marca="sensor_degradado", oscuro=2900, sol=300)
    periodo(bd, "luz", "ky018_ldr", FIJA, oscuro=2900, sol=300)
    vieja = enviar(huerto, FIJA - 5 * MIN, luz_mv=1600)
    nueva = enviar(huerto, FIJA + 5 * MIN, luz_mv=1600)
    filas = sql(bd, f"""SELECT id, {sensores.luz_util('l')} AS util, {sensores.luz_marca('l')} AS marca
                         FROM lecturas l WHERE cama_id = %s ORDER BY id""", (cama,))
    assert [(f["id"], f["util"], f["marca"]) for f in filas] == [
        (vieja.lectura_id, None, "sensor_degradado"), (nueva.lectura_id, 50.0, None)]


def test_registrar_un_sensor_de_luz_nuevo_y_calibrarlo(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "luz", "ky018_ldr", CAMBIO, marca="sensor_degradado")
    vieja = enviar(huerto, FIJA - 5 * MIN, luz_mv=142)
    sensores.cambiar_sensor(bd, "cama-a", sensores.LUZ, "ky018_ldr", FIJA, "fija 3,3 V",
                            "KY-018 de reemplazo", FIJA)
    nueva = enviar(huerto, FIJA + 5 * MIN, luz_mv=1600)
    assert lectura(bd, nueva.lectura_id)["luz_pct"] is None              # sin calibrar
    actual = sensores.periodo_actual(bd, "cama-a", sensores.LUZ)
    sensores.guardar_calibracion_luz(bd, actual.id, sensores.CalibracionLuz(2900, 300))
    assert sensores.recalcular_periodo_luz(bd, cama, sensores.periodo_actual(bd, "cama-a", sensores.LUZ)) == 1
    bd.commit()
    assert lectura(bd, nueva.lectura_id)["luz_pct"] == 50.0
    assert lectura(bd, vieja.lectura_id)["luz_pct"] is None              # la del dañado no se toca
    # El mismo modelo con otra calibración no es un «cambio de sensor» en el gráfico
    assert sensores.cambios_de_sensor(bd, "cama-a", sensores.LUZ, CAMBIO, FIJA + MIN) == []


# ---------------------------------------------------------------------------
# Exportación con el sensor de origen y las marcas
# ---------------------------------------------------------------------------

def test_exportacion_trae_sensor_y_marcas_de_suelo_y_luz(huerto, bd):
    huerto.crear_cama("cama-a", "Cama A")
    periodo(bd, "suelo", "dfrobot_v2", CAMBIO, FIJA, alimentacion="GPIO 25", marca="sin_alimentacion")
    periodo(bd, "suelo", "dfrobot_v2", FIJA, seco=142, mojado=1408)
    periodo(bd, "luz", "ky018_ldr", CAMBIO, marca="sensor_degradado")
    enviar(huerto, FIJA - 5 * MIN, suelo_mv=142, luz_mv=142)
    enviar(huerto, FIJA + 5 * MIN, suelo_mv=1408, luz_mv=142)
    dia = FIJA.replace(tzinfo=ZoneInfo("UTC")).astimezone(CHILE).date()
    filas = list(exportacion.filas(bd, "lecturas", dia, dia, CHILE))
    assert [(f["suelo_sensor"], f["suelo_calidad"], f["excluir_suelo"], f["suelo_pct"]) for f in filas] == [
        ("dfrobot_v2", "sin_alimentacion", 1, None), ("dfrobot_v2", None, 0, 100.0)]
    assert all(f["luz_sensor"] == "ky018_ldr" and f["luz_calidad"] == "sensor_degradado"
               and f["excluir_luz"] == 1 and f["luz_mv"] == 142 for f in filas)
    assert set(exportacion.COLUMNAS["lecturas"]) >= {"luz_pct", "luz_mv", "luz_sensor", "luz_calidad",
                                                     "excluir_luz"}


# ---------------------------------------------------------------------------
# Migración 010 con los datos reales de la Cama A
# ---------------------------------------------------------------------------

def huella_crudos(bd):
    filas = sql(bd, """SELECT id, seq, medido_en, suelo_mv, suelo_detalle, temp, hum_aire, lux,
                              luz_mv, valida FROM lecturas ORDER BY id""")
    return hashlib.sha256(repr(filas).encode()).hexdigest()


def test_migracion_010_registra_el_montaje_v2_y_se_revierte(huerto, bd):
    cama = huerto.crear_cama("cama-a", "Cama A")
    # Estado que dejó la 009 en el servidor: YL-69 marcada, DFRobot (GPIO 25) sin calibrar
    periodo(bd, "suelo", "yl69_lm393", INSTALACION, CAMBIO, marca="sensor_degradado",
            seco=3160, mojado=980)
    periodo(bd, "suelo", "dfrobot_v2", CAMBIO, alimentacion="GPIO 25 (solo al medir)")
    for variable in ("temp_aire", "hum_aire"):
        periodo(bd, variable, "dht11", INSTALACION)
    sin_corriente = [enviar(huerto, CAMBIO + i * 60 * MIN, suelo_mv=142, luz_mv=142).lectura_id
                     for i in range(3)]
    con_senal = enviar(huerto, FIJA, suelo_mv=1339, luz_mv=142).lectura_id   # primera con señal
    al_aire = enviar(huerto, FIJA + 30 * MIN, suelo_mv=142, luz_mv=142).lectura_id
    sql(bd, "DELETE FROM calidad_lecturas")
    crudos = huella_crudos(bd)

    migrar.revertir(bd, "011_tramos_excluidos.sql")          # la 011 amplía calidad_lecturas.marca
    migrar.revertir(bd, "010_luz_y_montaje_v2.sql")
    assert migrar.migrar(bd, hasta="010_luz_y_montaje_v2.sql") == ["010_luz_y_montaje_v2.sql"]

    suelo = sensores.periodos(bd, "cama-a", sensores.SUELO)
    assert [(p.modelo, p.alimentacion[:7], p.fecha_inicio, p.fecha_fin, p.marca_calidad) for p in suelo] == [
        ("yl69_lm393", "fija 3,", INSTALACION, CAMBIO, "sensor_degradado"),
        ("dfrobot_v2", "GPIO 25", CAMBIO, FIJA, "sin_alimentacion"),
        ("dfrobot_v2", "fija 3,", FIJA, None, None)]
    assert suelo[0].nota.startswith("Retirada por corrosión (electrólisis por alimentación continua); "
                                    "además, puente de voltaje en 5V con ADC saturado")
    assert suelo[2].calibracion == sensores.Calibracion(142, 1408)
    dht11 = sensores.periodos(bd, "cama-a", sensores.TEMP_AIRE)[0]
    assert dht11.marca_calidad is None and "5V" in dht11.nota          # se anota, no se marca
    luz, = sensores.periodos(bd, "cama-a", sensores.LUZ)
    assert (luz.modelo, luz.marca_calidad, luz.fecha_fin) == ("ky018_ldr", "sensor_degradado", None)

    assert marcas(bd, "sin_alimentacion") == sin_corriente
    assert lectura(bd, con_senal)["suelo_prom"] == 94.5                 # (1339-142)/(1408-142)
    assert lectura(bd, al_aire)["suelo_prom"] == 0.0
    assert sql(bd, "SELECT cal_seco_mv, cal_mojado_mv, umbral_luz_pct FROM camas WHERE id = %s",
               (cama,))[0] == {"cal_seco_mv": 142, "cal_mojado_mv": 1408, "umbral_luz_pct": 70}
    assert huella_crudos(bd) == crudos
    # Idempotente: volver a ejecutar sus sentencias no duplica nada
    with bd.cursor() as cur:
        for sentencia in migrar.sentencias((migrar.CARPETA / "010_luz_y_montaje_v2.sql").read_text("utf-8")):
            cur.execute(sentencia)
    bd.commit()
    assert len(sensores.periodos(bd, "cama-a")) == 6

    # Reversible: vuelve al estado de la 009 sin tocar las lecturas
    migrar.revertir(bd, "010_luz_y_montaje_v2.sql")
    assert huella_crudos(bd) == crudos
    suelo = sensores.periodos(bd, "cama-a", sensores.SUELO)
    assert [(p.modelo, p.fecha_fin, p.marca_calidad) for p in suelo] == [
        ("yl69_lm393", CAMBIO, "sensor_degradado"), ("dfrobot_v2", None, None)]
    assert sensores.periodos(bd, "cama-a", sensores.LUZ) == []
    assert marcas(bd, "sin_alimentacion") == []
    # La calibración al revés no cabe en la restricción de la 009: queda sin calibrar
    assert sql(bd, "SELECT cal_seco_mv FROM camas WHERE id = %s", (cama,))[0]["cal_seco_mv"] is None
    assert migrar.migrar(bd) == ["010_luz_y_montaje_v2.sql",           # y se vuelve a aplicar
                                 "011_tramos_excluidos.sql"]
    assert len(sensores.periodos(bd, "cama-a", sensores.SUELO)) == 3


def test_reversion_010_sin_datos_de_la_cama_a(bd):
    """En una BD sin la Cama A (otro huerto) la 010 solo cambia la estructura."""
    migrar.revertir(bd, "011_tramos_excluidos.sql")          # la 011 amplía calidad_lecturas.marca
    migrar.revertir(bd, "010_luz_y_montaje_v2.sql")
    assert migrar.migrar(bd) == ["010_luz_y_montaje_v2.sql", "011_tramos_excluidos.sql"]
    assert sql(bd, "SELECT COUNT(*) AS n FROM historial_sensores")[0]["n"] == 0
