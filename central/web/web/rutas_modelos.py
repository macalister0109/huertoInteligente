"""Visor de modelos 3D (/modelos): página, datos (modelos.json) y archivos STL."""

from __future__ import annotations

from flask import Blueprint, abort, jsonify, render_template, send_from_directory, url_for

from . import contexto, modelos

bp = Blueprint("modelos", __name__)


def _carpeta():
    return modelos.carpeta(contexto().cfg.modelos_dir)


@bp.get("/modelos")
def pagina():
    return render_template("modelos.html")


@bp.get("/modelos/datos.json")
def datos():
    try:
        d = modelos.cargar(_carpeta())
    except modelos.ErrorModelos as e:
        return jsonify({"error": str(e)}), 503
    for p in d["piezas"]:
        p["url"] = url_for("modelos.archivo", ruta=p["archivo"])
    return jsonify(d)


@bp.get("/modelos/archivos/<path:ruta>")
def archivo(ruta: str):
    carpeta = _carpeta()
    try:
        permitidos = modelos.archivos(modelos.cargar(carpeta))
    except modelos.ErrorModelos:
        abort(404)
    if ruta not in permitidos:        # solo los archivos que declara modelos.json
        abort(404)
    tipo = modelos.EXTENSIONES[("." + ruta.rsplit(".", 1)[-1]).lower()]
    return send_from_directory(carpeta, ruta, mimetype=tipo, max_age=3600)
