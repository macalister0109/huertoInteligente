"""Tendencias descriptivas de una cama (para el tablero y para las clases).

* Pendiente de la humedad del suelo en las últimas 6 h y 24 h, con etiqueta.
  Usa las lecturas crudas válidas, sin las marcadas rango, salto o pegado.
* Media móvil de 24 h de temperatura y humedad del aire (de agregados_hora).
* Amplitud térmica de la cama (agregados_dia) frente a la exterior
  (clima_referencia), ayer y hoy hasta ahora.
* Temperatura: pendiente de las últimas 3 h (°C por hora) con etiqueta.
* Temperatura y luz de hoy frente a los 7 días anteriores, en el mismo tramo
  del día (de medianoche a la hora actual). Antes de que salga bien el sol
  (HORA_INICIO_SOL + 2 h) se compara AYER completo: a las 6 de la mañana la luz
  de «hoy» es cero y la comparación no diría nada.

Solo lee: no escribe nada en la BD.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from .. import sensores
from ..config import Config
from ..fechas import iso
from . import repositorio as repo
from .agregados import fecha_local, limites_dia_local
from .calidad import excluidas
from .riego import puntos_suelo
from .tendencia import (ComparacionAmplitud, ComparacionDias, PendienteVentana, comparar_dias,
                        etiqueta_temp, media_movil, pendiente_ventana, serie_media_movil)

VENTANAS_H = (6, 24)
# Para comparar amplitudes, los datos deben repartirse en el día (si no, falta
# el mínimo de la madrugada o el máximo de la tarde): horas con datos de la cama
# y del exterior, sobre 24 (o sobre las horas transcurridas, si es hoy).
HORAS_MIN_CAMA = 18
INSTANTANEAS_MIN_EXTERIOR = 12
# Un día cuenta para la comparación si tiene al menos esta fracción de las
# lecturas esperadas en el tramo (según INTERVALO_LECTURA_S)
COBERTURA_MIN_DIA = 0.5
HORAS_TRAS_SALIDA_SOL = 2


def _pendiente_json(p: PendienteVentana) -> dict:
    a = p.ajuste
    return {"horas": p.horas, "etiqueta": p.etiqueta, "texto": p.texto,
            "pendiente_pts_h": None if a is None else round(a.pendiente, 3),
            "r2": None if a is None or a.r2 is None else round(a.r2, 3),
            "n_puntos": 0 if a is None else a.n}


def pendientes_suelo(conn, cfg: Config, cama_id: int, ahora: datetime) -> dict[int, PendienteVentana]:
    desde = ahora - timedelta(hours=max(VENTANAS_H))
    hasta = ahora + timedelta(seconds=1)
    lecturas = repo.lecturas_entre(conn, cama_id, desde, hasta)
    marcas = repo.marcas_entre(conn, cama_id, desde, hasta)
    puntos = [(p.t, p.valor) for p in puntos_suelo(lecturas, marcas)]
    return {h: pendiente_ventana(puntos, ahora, h, rapido=cfg.tendencia_pts_rapido,
                                 estable=cfg.tendencia_pts_estable) for h in VENTANAS_H}


def pendiente_temp(conn, cfg: Config, cama_id: int, ahora: datetime) -> PendienteVentana:
    """Pendiente de la temperatura en las últimas TENDENCIA_TEMP_VENTANA_H horas."""
    horas = cfg.tendencia_temp_ventana_h
    desde = ahora - timedelta(hours=horas)
    hasta = ahora + timedelta(seconds=1)
    lecturas = repo.lecturas_entre(conn, cama_id, desde, hasta)
    fuera = excluidas(repo.marcas_entre(conn, cama_id, desde, hasta))
    puntos = [(l.medido_en, l.temp) for l in lecturas
              if l.temp is not None and (l.id, "temp") not in fuera]
    return pendiente_ventana(puntos, ahora, horas, unidad="°C",
                             etiquetar=lambda p: etiqueta_temp(p, cfg.tendencia_temp_estable))


def tramo_comparable(ahora: datetime, zona: ZoneInfo,
                     hora_inicio_sol: int) -> tuple[date, Optional[time], str]:
    """(fecha local, hora local de corte o None = día completo, «hoy»/«ayer»)."""
    local = ahora.replace(tzinfo=timezone.utc).astimezone(zona)
    if local.hour < hora_inicio_sol + HORAS_TRAS_SALIDA_SOL:
        return local.date() - timedelta(days=1), None, "ayer"
    return local.date(), local.time().replace(microsecond=0), "hoy"


def _limites(fecha: date, corte: Optional[time], zona: ZoneInfo) -> tuple[datetime, datetime]:
    """[medianoche, corte) del día local en UTC ingenuo (o el día completo)."""
    inicio, fin = limites_dia_local(fecha, zona)
    if corte is not None:
        fin = datetime.combine(fecha, corte, tzinfo=zona).astimezone(timezone.utc).replace(tzinfo=None)
    return inicio, fin


def _inicio_sensor(conn, nodo_id: Optional[str], variable: str, ahora: datetime) -> Optional[datetime]:
    """Inicio del sensor vigente si antes hubo otro: no se comparan días de dos sensores."""
    if not nodo_id or not sensores.disponible(conn):
        return None
    p = sensores.periodo_vigente(conn, nodo_id, variable, ahora)
    if p is None or len(sensores.periodos(conn, nodo_id, variable)) < 2:
        return None
    return p.fecha_inicio


def comparacion_dias(conn, cfg: Config, cama_id: int, variable: str, ahora: datetime,
                     nodo_id: Optional[str] = None) -> ComparacionDias:
    """`variable`: «temp» o «luz». El tramo de hoy (o de ayer) frente al mismo
    tramo de cada uno de los TENDENCIA_DIAS_REF días anteriores."""
    zona = ZoneInfo(cfg.zona_horaria)
    fecha, corte, cuando = tramo_comparable(ahora, zona, cfg.hora_inicio_sol)
    media = repo.media_temp_entre if variable == "temp" else repo.media_lux_entre
    sensor = sensores.TEMP_AIRE if variable == "temp" else sensores.LUZ
    desde_sensor = _inicio_sensor(conn, nodo_id, sensor, ahora)

    def media_dia(d: date) -> Optional[float]:
        inicio, fin = _limites(d, corte, zona)
        if d == fecha and corte is not None:
            fin = ahora + timedelta(seconds=1)          # incluye la lectura de «ahora»
        if desde_sensor is not None and inicio < desde_sensor:
            return None
        valor, n = media(conn, cama_id, inicio, fin)
        esperadas = (fin - inicio).total_seconds() / cfg.intervalo_lectura_s
        return valor if n and n >= esperadas * COBERTURA_MIN_DIA else None

    actual = media_dia(fecha)
    anteriores = [media_dia(fecha - timedelta(days=i)) for i in range(1, cfg.tendencia_dias_ref + 1)]
    umbral = cfg.tendencia_temp_dif if variable == "temp" else cfg.tendencia_luz_dif_pct
    return comparar_dias(variable, cuando, None if corte is None else corte.strftime("%H:%M"),
                         actual, anteriores, umbral, cfg.tendencia_dias_min)


def _comparacion_json(c: ComparacionDias) -> dict:
    return {"etiqueta": c.etiqueta, "texto": c.texto, "cuando": c.cuando, "hasta_hora": c.hasta_hora,
            "actual": c.actual, "referencia": c.referencia, "diferencia": c.diferencia,
            "n_dias": c.n_dias}


def tendencias_temp_luz(conn, cfg: Config, cama_id: int, ahora: datetime,
                        nodo_id: Optional[str] = None) -> dict:
    """Bloques «temp» y «luz» del resumen de tendencias."""
    corto = pendiente_temp(conn, cfg, cama_id, ahora)
    a = corto.ajuste
    return {
        "temp": {
            "corto": {"horas": corto.horas, "etiqueta": corto.etiqueta, "texto": corto.texto,
                      "pendiente_c_h": None if a is None else round(a.pendiente, 2),
                      "n_puntos": 0 if a is None else a.n},
            "dias": _comparacion_json(comparacion_dias(conn, cfg, cama_id, "temp", ahora, nodo_id)),
        },
        "luz": {"dias": _comparacion_json(comparacion_dias(conn, cfg, cama_id, "luz", ahora, nodo_id))},
    }


def amplitud(conn, cama_id: int, fecha, zona: ZoneInfo, hasta: datetime) -> Optional[ComparacionAmplitud]:
    fila = repo.agregado_dia(conn, cama_id, fecha, "temp")
    if fila is None or fila["minimo"] is None:
        return None
    inicio, fin = limites_dia_local(fecha, zona)
    horas_transcurridas = (min(fin, hasta) - inicio).total_seconds() / 3600
    horas_cama = repo.horas_con_datos(conn, cama_id, "temp", inicio, min(fin, hasta))
    if horas_cama < min(HORAS_MIN_CAMA, horas_transcurridas * 0.75):
        return None
    exterior = repo.temperatura_exterior_entre(conn, inicio, min(fin, hasta))
    suficientes = len(exterior) >= min(INSTANTANEAS_MIN_EXTERIOR, horas_transcurridas / 2)
    return ComparacionAmplitud(float(fila["minimo"]), float(fila["maximo"]),
                               min(exterior) if exterior and suficientes else None,
                               max(exterior) if exterior and suficientes else None)


def _amplitud_json(c: Optional[ComparacionAmplitud], fecha, cuando: str) -> Optional[dict]:
    if c is None:
        return None
    return {"fecha": fecha.isoformat(), "cama_c": c.cama, "exterior_c": c.exterior,
            "diferencia_c": c.diferencia, "texto": c.texto(cuando),
            "cama_min": c.cama_min, "cama_max": c.cama_max,
            "exterior_min": c.exterior_min, "exterior_max": c.exterior_max}


def resumen(conn, cfg: Config, cama_id: int, ahora: datetime, nodo_id: Optional[str] = None) -> dict:
    zona = ZoneInfo(cfg.zona_horaria)
    pendientes = pendientes_suelo(conn, cfg, cama_id, ahora)

    moviles = {}
    for variable in ("temp", "hum_aire"):
        horas = repo.agregados_hora_entre(conn, cama_id, variable, ahora - timedelta(hours=25), ahora)
        moviles[variable] = media_movil(horas, ahora, 24)

    hoy = fecha_local(ahora, zona)
    ayer = hoy - timedelta(days=1)
    resultado = {
        "calculado_en": iso(ahora),
        "suelo": {f"{h}h": _pendiente_json(p) for h, p in pendientes.items()},
        "etiqueta": pendientes[6].etiqueta,               # la de la tarjeta (últimas 6 h)
        "media_movil_24h": {"temp": moviles["temp"], "hum_aire": moviles["hum_aire"]},
        "amplitud": {
            "ayer": _amplitud_json(amplitud(conn, cama_id, ayer, zona, ahora), ayer, "ayer"),
            "hoy": _amplitud_json(amplitud(conn, cama_id, hoy, zona, ahora), hoy, "hoy"),
        },
        **tendencias_temp_luz(conn, cfg, cama_id, ahora, nodo_id),
    }
    conn.commit()
    return resultado


def serie_medias_moviles(conn, cama_id: int, desde: datetime, hasta: datetime) -> dict:
    """Media móvil de 24 h, una por hora, para graficar."""
    serie = {}
    for variable in ("temp", "hum_aire"):
        horas = repo.agregados_hora_entre(conn, cama_id, variable, desde - timedelta(hours=24), hasta)
        serie[variable] = [{"t": iso(t), "valor": v}
                           for t, v in serie_media_movil(horas, desde, hasta)]
    conn.commit()
    return serie
