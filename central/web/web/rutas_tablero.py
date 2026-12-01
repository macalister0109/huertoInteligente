"""Pantalla del huerto: tablero, detalle de cama, API y eventos en tiempo real."""

from __future__ import annotations

import queue
from datetime import timedelta, timezone
from typing import Any, Optional

from flask import (Blueprint, Response, abort, current_app, jsonify, redirect, render_template,
                   request, url_for)

from comun import mensajes, sensores
from comun.fechas import inicio_del_dia_utc, iso, parsear_iso_utc
from comun.analitica import repositorio as repo_analitica
from comun.rangos import rango_efectivo

from . import bd, consultas, contenido, contexto

bp = Blueprint("tablero", __name__)

LATIDO_SSE_S = 15
PUNTOS_MAX_GRAFICO = 720
HORAS_MAX_GRAFICO = 30 * 24


def _num(valor: Any, decimales: int = 1) -> Optional[float]:
    return None if valor is None else round(float(valor), decimales)


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------

@bp.get("/")
def inicio():
    """Página principal: la presentación del proyecto. Desde ahí se llega a las camas.

    La pantalla del huerto sigue entrando con /?kiosco=1: se la manda al tablero."""
    if request.args.get("kiosco") == "1":
        return redirect(url_for("tablero.tablero", kiosco=1))
    cfg = contexto().cfg
    return render_template("proyecto.html", piloto_correo=cfg.piloto_correo,
                           envio_configurado=cfg.smtp_configurado)


@bp.get("/montaje")
def montaje():
    """Cómo se montó el prototipo: los 6 pasos con fotos y lo aprendido en terreno."""
    return render_template("montaje.html")


@bp.get("/contexto", endpoint="contexto")   # la función no se llama «contexto»: ese nombre ya es el helper
def contexto_yuschamau():
    """Contexto del Huerto YusChaMau: el proyecto del colegio y por qué trabajamos ahí."""
    return render_template("contexto.html")


@bp.get("/equipo")
def equipo():
    """Equipo e historia: quiénes desarrollamos smartYusChaMau y de dónde viene el nombre.
    El texto de la historia está en contenido/historia.json."""
    return render_template("equipo.html", historia=contenido.cargar("historia"))


@bp.get("/tablero")
def tablero():
    # ?kiosco=1 en la pantalla del huerto: solo esa pantalla mide latencias (CQ-02/03),
    # porque usa el mismo reloj que la Pi y los nodos.
    return render_template("tablero.html", kiosco=request.args.get("kiosco") == "1")


@bp.get("/proyecto")
def proyecto():
    """Dirección anterior de la página del proyecto (enlaces ya compartidos)."""
    return redirect(url_for("tablero.inicio"), code=301)


@bp.get("/favicon.ico")
def favicon():
    return current_app.send_static_file("favicon.svg")


@bp.get("/cama/<int:cama_id>")
def detalle(cama_id: int):
    cama = consultas.cama(bd(), cama_id)
    if cama is None or not cama["activa"]:
        abort(404)
    # Fechas por defecto del formulario de descarga CSV (últimos 7 días, hora de Chile)
    ctx = contexto()
    hoy = ctx.reloj().replace(tzinfo=timezone.utc).astimezone(ctx.zona).date()
    return render_template("cama.html", cama=cama, hoy=hoy.isoformat(),
                           hace_una_semana=(hoy - timedelta(days=6)).isoformat())


# ---------------------------------------------------------------------------
# API de lectura
# ---------------------------------------------------------------------------

def _tarjeta_desde_bd(conn, cama: dict, estado: Optional[dict]) -> dict:
    """Respaldo si la web arrancó y aún no recibe la tarjeta retenida del broker."""
    actual = consultas.lectura_actual(conn, cama["id"])
    lectura = None
    if actual:
        lectura = {"seq": actual["seq"], "medido_en": iso(actual["medido_en"]),
                   "suelo_prom": _num(actual["suelo_prom"]), "suelo": actual["suelo_detalle"],
                   "suelo_aviso": sensores.aviso_suelo(conn, cama["nodo_id"], actual),
                   "temp": _num(actual["temp"]), "hum_aire": _num(actual["hum_aire"]),
                   "lux": _num(actual["lux"], 0)}
    return {
        "nodo_id": cama["nodo_id"],
        "color": estado["estado_nuevo"] if estado else "gris",
        "mensaje": estado["mensaje"] if estado else mensajes.SIN_LECTURAS,
        "lectura": lectura,
        "texto_lectura": None if actual else mensajes.SIN_LECTURAS,
        "horas_luz_hoy": None,
        "texto_luz": None,            # desconocido hasta que llegue la tarjeta del procesador
        "alertas_nuevas": [],
    }


@bp.get("/api/tablero")
def api_tablero():
    ctx, conn = contexto(), bd()
    estados = None
    camas = []
    for cama in consultas.camas(conn):
        tarjeta = ctx.difusor.tarjetas.get(cama["nodo_id"])
        if tarjeta is None:
            if estados is None:
                estados = consultas.ultimos_estados(conn)
            tarjeta = _tarjeta_desde_bd(conn, cama, estados.get(cama["id"]))
        # Nombre, cultivo y rango ideal siempre desde la BD (pueden haber cambiado recién)
        rango = rango_efectivo(cama)
        camas.append({**tarjeta, "cama_id": cama["id"], "nombre": cama["nombre"],
                      "cultivo": cama["cultivo_nombre"],
                      "rango": {"humedad_min": rango.humedad_min, "humedad_max": rango.humedad_max,
                                "temp_min": rango.temp_min, "temp_max": rango.temp_max,
                                "horas_luz_min": rango.horas_luz_min},
                      "conexion": ctx.difusor.conexiones.get(cama["nodo_id"])})
    return jsonify(camas=camas, central_conectada=ctx.difusor.conectado,
                   hora_servidor=iso(ctx.reloj()))


def _alerta(a: dict) -> dict:
    return {"id": a["id"], "cama_id": a["cama_id"], "cama": a["cama"], "tipo": a["tipo"],
            "mensaje": a["mensaje"], "estado": a["estado"],
            "iniciada_en": iso(a["iniciada_en"]), "resuelta_en": iso(a["resuelta_en"])}


@bp.get("/api/alertas")
def api_alertas():
    ctx, conn = contexto(), bd()
    inicio_hoy = inicio_del_dia_utc(ctx.reloj(), ctx.zona)
    return jsonify(
        abiertas=[_alerta(a) for a in consultas.alertas_abiertas(conn)],
        resueltas_hoy=[_alerta(a) for a in consultas.alertas_resueltas_desde(conn, inicio_hoy)],
    )


@bp.get("/api/camas/<int:cama_id>/serie")
def api_serie(cama_id: int):
    ctx, conn = contexto(), bd()
    cama = consultas.cama(conn, cama_id)
    if cama is None:
        abort(404)
    # Hasta 30 días; los puntos se promedian para no pasar de PUNTOS_MAX_GRAFICO
    horas = max(1, min(request.args.get("horas", 24, type=int), HORAS_MAX_GRAFICO))
    hasta = ctx.reloj()
    desde = hasta - timedelta(hours=horas)
    balde = max(60, horas * 3600 // PUNTOS_MAX_GRAFICO)

    puntos: list[dict] = []
    anterior = None
    for f in consultas.serie(conn, cama_id, desde, hasta, balde):
        t = int(f["t"])
        if anterior is not None and t - anterior > 3 * balde:
            # Hueco sin datos: un punto vacío corta la línea del gráfico
            puntos.append({"t": (anterior + balde) * 1000, "suelo": None, "temp": None,
                           "hum_aire": None, "lux": None})
        puntos.append({"t": t * 1000, "suelo": _num(f["suelo"]), "temp": _num(f["temp"]),
                       "hum_aire": _num(f["hum_aire"]), "lux": _num(f["lux"], 0)})
        anterior = t

    rango = rango_efectivo(cama)
    alertas = consultas.alertas_de_cama(conn, cama_id, hasta - timedelta(days=7))
    riegos = []
    try:
        riegos = [{"inicio": iso(e.inicio), "fin": iso(e.fin), "antes": e.humedad_antes,
                   "despues": e.humedad_despues, "origen": e.origen}
                  for e in repo_analitica.riegos(conn, cama_id, desde, hasta)]
        conn.commit()
    except Exception:              # BD sin la migración 005: el gráfico sale igual, sin riegos
        conn.rollback()
    # Cambios de sonda de suelo dentro del período: línea vertical «Cambio de sensor»
    cambios_sensor = []
    if sensores.disponible(conn):
        cambios_sensor = [
            {"t": int(c["en"].replace(tzinfo=timezone.utc).timestamp() * 1000), "en": iso(c["en"]),
             "anterior": c["anterior"], "nuevo": c["nuevo"], "texto": "Cambio de sensor"}
            for c in sensores.cambios_de_sensor(conn, cama["nodo_id"], sensores.SUELO, desde, hasta)]
        conn.commit()
    return jsonify(
        cama={"id": cama["id"], "nombre": cama["nombre"], "cultivo": cama["cultivo_nombre"],
              "zona": cama.get("zona_nombre") or cama["zona_climatica"]},
        rango={"humedad_min": rango.humedad_min, "humedad_max": rango.humedad_max,
               "temp_min": rango.temp_min, "temp_max": rango.temp_max,
               "horas_luz_min": rango.horas_luz_min},
        umbral_luz=ctx.cfg.umbral_luz_lux,
        desde=iso(desde), hasta=iso(hasta),
        puntos=puntos,
        riegos=riegos,
        cambios_sensor=cambios_sensor,
        alertas=[_alerta(a) for a in alertas],
    )


# ---------------------------------------------------------------------------
# Tiempo real (Server-Sent Events)
# ---------------------------------------------------------------------------

@bp.get("/api/eventos")
def api_eventos():
    difusor = contexto().difusor
    cola = difusor.suscribir()

    def generar():
        try:
            yield "retry: 3000\n\n"            # el navegador reintenta a los 3 s si se corta
            while True:
                try:
                    tipo, datos = cola.get(timeout=LATIDO_SSE_S)
                except queue.Empty:
                    yield ": latido\n\n"       # mantiene viva la conexión
                    continue
                yield f"event: {tipo}\ndata: {datos}\n\n"
        finally:
            difusor.desuscribir(cola)

    return Response(generar(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------------------
# Mediciones de calidad que envía la pantalla del kiosco (CQ-02, CQ-03)
# ---------------------------------------------------------------------------

def _json_requerido() -> dict:
    # Exigir JSON obliga a otros sitios a pasar por CORS: no pueden enviar datos falsos
    if not request.is_json:
        abort(415)
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        abort(400)
    return datos


@bp.post("/api/latencia")
def api_latencia():
    datos = _json_requerido()
    medido = parsear_iso_utc(datos.get("medido_en"))
    mostrado = parsear_iso_utc(datos.get("mostrado_en"))
    seq, nodo_id = datos.get("seq"), datos.get("nodo_id")
    if (medido is None or mostrado is None or not isinstance(seq, int)
            or not isinstance(nodo_id, str)):
        abort(400)
    if not timedelta(seconds=-60) <= mostrado - medido <= timedelta(days=1):
        abort(422)        # relojes muy desfasados: no sirve como medición
    cama = consultas.cama_por_nodo(bd(), nodo_id)
    if cama is None:
        abort(404)
    ms = consultas.registrar_latencia(bd(), cama["id"], seq, medido, mostrado)
    return jsonify(latencia_ms=ms), 201


@bp.post("/api/alertas/visibles")
def api_alertas_visibles():
    datos = _json_requerido()
    ids, visible = datos.get("ids"), parsear_iso_utc(datos.get("visible_en"))
    if (visible is None or not isinstance(ids, list) or len(ids) > 200
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)):
        abort(400)
    n = consultas.marcar_alertas_visibles(bd(), ids, visible)
    return jsonify(marcadas=n)
