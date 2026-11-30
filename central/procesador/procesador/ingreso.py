"""Guardar una lectura que llega de un nodo: interpretar -> validar -> INSERT.

Lo usan las dos entradas de lecturas:
* el procesador, cuando llega por MQTT (huerto/cama/<id>/lectura), y
* la API del tablero, cuando llega por HTTP (POST /api/lecturas).

Así hay UNA sola regla de validación y de deduplicación. Las reglas de
alertas y estado las sigue aplicando solo el procesador.

No hace commit cuando la lectura se guarda: quien llama decide si cierra la
transacción ahí (API) o después de evaluar las alertas (procesador). Sí hace
commit al registrar incidencias (mensaje inválido o seq reiniciado).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Optional

import pymysql

from comun import calibracion, sensores
from comun.config import Config

from . import repositorio as repo
from .publicador import iso
from .validacion import (LecturaValidada, MensajeInvalido, interpretar, validar,
                         valores_anteriores_desde_fila)

log = logging.getLogger(__name__)

GUARDADA = "guardada"
DUPLICADA = "duplicada"              # reenvío del buffer: mismo seq y misma hora
SEQ_REINICIADO = "seq_reiniciado"    # mismo seq con otra hora: se descarta
INVALIDA = "invalida"                # JSON roto, sin seq o sin hora: no se guarda


@dataclass
class Ingreso:
    estado: str
    cama: Optional[dict] = None
    lectura: Optional[LecturaValidada] = None
    lectura_id: Optional[int] = None
    error: Optional[str] = None
    # El suelo de esta lectura es de un sensor marcado (ej. sensor_degradado):
    # se guarda, pero no cuenta para alertas ni estado
    suelo_degradado: bool = False


def guardar_lectura(conn, nodo_id: str, payload, ahora: datetime, cfg: Config) -> Ingreso:
    try:
        datos = interpretar(nodo_id, payload)
    except MensajeInvalido as e:
        muestra = payload[:200] if isinstance(payload, (bytes, str)) else payload
        repo.registrar_incidencia(conn, nodo_id, "mensaje_invalido",
                                  f"{e}. Mensaje: {muestra!r}", ahora)
        conn.commit()
        log.warning("[%s] mensaje descartado: %s", nodo_id, e)
        return Ingreso(INVALIDA, error=str(e))
    if datos.nodo_id_mensaje and datos.nodo_id_mensaje != nodo_id:
        log.warning("[%s] el JSON dice nodo_id=%r; se usa el del tópico o del token",
                    nodo_id, datos.nodo_id_mensaje)

    cama = repo.obtener_o_crear_cama(conn, nodo_id)
    # Calibración: la del sensor vigente cuando se midió (historial_sensores).
    # Sin historial, la de la cama o el % del nodo, como antes.
    con_historial, cal, periodo = sensores.calibracion_para(conn, nodo_id, datos.medido_en,
                                                            datos.suelo_sensor)
    fila_anterior = repo.lectura_anterior(conn, cama["id"], datos.medido_en)
    anterior = valores_anteriores_desde_fila(fila_anterior) if fila_anterior else None
    if anterior is not None and periodo is not None and anterior.medido_en < periodo.fecha_inicio:
        # La anterior la midió otro sensor: su % no sirve para detectar saltos
        anterior = replace(anterior, suelo_prom=None)
    # Luz relativa: también con la calibración del sensor de luz del período
    con_historial_luz, cal_luz, periodo_luz = sensores.calibracion_luz_para(
        conn, nodo_id, datos.medido_en, datos.luz_sensor)
    lectura = validar(datos, anterior, ahora, cfg,
                      cal if con_historial else calibracion.de_cama(cama),
                      solo_calibracion_central=con_historial,
                      calibracion_luz=cal_luz, solo_calibracion_central_luz=con_historial_luz)
    if con_historial and periodo is not None:
        if lectura.suelo_sensor is None:
            lectura.suelo_sensor = periodo.modelo
        if datos.suelo_sensor and datos.suelo_sensor != periodo.modelo:
            _sensor_no_coincide(conn, nodo_id, datos.suelo_sensor, periodo, datos.medido_en, ahora)
    if con_historial_luz and periodo_luz is not None and lectura.luz_mv is not None:
        if lectura.luz_sensor is None:
            lectura.luz_sensor = periodo_luz.modelo
        if datos.luz_sensor and datos.luz_sensor != periodo_luz.modelo:
            _sensor_no_coincide(conn, nodo_id, datos.luz_sensor, periodo_luz, datos.medido_en, ahora)

    try:
        lectura_id = repo.insertar_lectura(conn, cama["id"], lectura, ahora)
    except pymysql.err.IntegrityError:
        return _seq_repetido(conn, cama, lectura, ahora)

    degradada = (periodo is not None and periodo.marca_calidad is not None
                 and (lectura.suelo_mv is not None or lectura.suelo_prom is not None))
    if degradada:
        sensores.marcar_lectura(conn, lectura_id, cama["id"], lectura.medido_en, periodo, ahora)
    return Ingreso(GUARDADA, cama, lectura, lectura_id, suelo_degradado=degradada)


def _sensor_no_coincide(conn, nodo_id: str, informado: str, periodo, medido_en: datetime,
                        ahora: datetime) -> None:
    """El nodo dice que midió con otro sensor que el del historial: el % queda
    NULL (no se usa una calibración ajena) y se avisa al docente una vez por hora."""
    que = "de luz" if periodo.variable == sensores.LUZ else "de suelo"
    opcion = " --variable luz" if periodo.variable == sensores.LUZ else ""
    detalle = (f"El nodo informa el sensor {que} «{informado}» en una lectura de {iso(medido_en)}, "
               f"pero historial_sensores dice «{periodo.modelo}» para esa hora. El % {que} queda "
               f"vacío. Si cambiaste el sensor, regístralo: python -m comun.sensores cambiar ...{opcion} "
               "(o corrige la fecha con corregir-cambio).")
    if repo.registrar_incidencia(conn, nodo_id, "otro", detalle, ahora):
        log.warning("[%s] %s", nodo_id, detalle)


def _seq_repetido(conn, cama: dict, lectura: LecturaValidada, ahora: datetime) -> Ingreso:
    conn.rollback()
    existente = repo.lectura_por_seq(conn, cama["id"], lectura.seq)
    if existente and existente["medido_en"] == lectura.medido_en:
        # Reenvío normal desde el buffer (se perdió la confirmación): se ignora.
        return Ingreso(DUPLICADA, cama, lectura, existente["id"])
    detalle = (f"Llegó seq={lectura.seq} medida el {iso(lectura.medido_en)}, pero ese seq ya "
               f"existe con hora {iso(existente['medido_en']) if existente else '?'}. "
               "Probablemente se borró la memoria del nodo y su contador volvió a cero: "
               "esas lecturas se están descartando.")
    if repo.registrar_incidencia(conn, cama["nodo_id"], "seq_reiniciado", detalle, ahora):
        log.error("[%s] %s", cama["nodo_id"], detalle)
    conn.commit()
    return Ingreso(SEQ_REINICIADO, cama, lectura, error=detalle)
