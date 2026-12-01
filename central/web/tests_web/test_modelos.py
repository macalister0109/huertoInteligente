"""Visor de modelos 3D (/modelos): la página carga, los datos salen de
hardware/3d/modelos.json y cada archivo que declara existe y se sirve."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from web import modelos

CARPETA = modelos.carpeta()
DATOS = json.loads((CARPETA / modelos.ARCHIVO_DATOS).read_text(encoding="utf-8"))


def test_la_carpeta_es_la_del_repositorio():
    assert CARPETA.name == "3d" and CARPETA.parent.name == "hardware"


@pytest.mark.parametrize("pieza", DATOS["piezas"], ids=lambda p: p["id"])
def test_cada_archivo_de_modelos_json_existe(pieza):
    ruta = CARPETA / pieza["archivo"]
    assert ruta.is_file(), f"falta {ruta}"
    assert ruta.stat().st_size < 5 * 1024 * 1024, "más de 5 MB: convertir a GLB comprimido"


def test_modelos_json_es_valido():
    d = modelos.validar(json.loads(json.dumps(DATOS)))
    ids_vistas = {v["id"] for v in d["vistas"]}
    assert {"caja", "protector", "cama", "conjunto"} <= ids_vistas
    for p in d["piezas"]:
        assert len(p["medidas_mm"]) == 3 and p["material"] and p["cantidad"] >= 1


def test_la_pagina_carga_con_el_visor_y_three_local(cliente):
    r = cliente.get("/modelos")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'id="modelos-visor"' in html and 'data-datos="/modelos/datos.json"' in html
    assert '<script type="module" src="/static/js/modelos.js">' in html
    assert "cdn" not in html.lower() and "<script>" not in html     # sin CDN ni scripts en línea
    js = cliente.get("/static/js/modelos.js").get_data(as_text=True)
    for ruta in re.findall(r"from '\.\./(vendor/[^']+)'", js):
        assert cliente.get(f"/static/{ruta}").status_code == 200, ruta
    # Los addons de three.js importan el módulo por ruta relativa (la CSP no deja usar import map)
    for addon in ("STLLoader.js", "OrbitControls.js"):
        texto = cliente.get(f"/static/vendor/three-0.171.0/addons/{addon}").get_data(as_text=True)
        assert "from 'three'" not in texto and "from '../three.module.min.js'" in texto


def test_enlace_modelos_3d_en_el_menu(cliente):
    html = cliente.get("/tablero").get_data(as_text=True)
    assert 'href="/modelos"' in html and "Modelos 3D" in html
    assert 'href="/modelos" aria-current="page">' in cliente.get("/modelos").get_data(as_text=True)


def test_datos_con_url_de_cada_pieza(cliente):
    r = cliente.get("/modelos/datos.json")
    assert r.status_code == 200
    d = r.get_json()
    assert [p["id"] for p in d["piezas"]] == [p["id"] for p in DATOS["piezas"]]
    for p in d["piezas"]:
        assert p["url"] == f"/modelos/archivos/{p['archivo']}"
        archivo = cliente.get(p["url"])
        assert archivo.status_code == 200 and archivo.mimetype == "model/stl"
        assert archivo.data == (CARPETA / p["archivo"]).read_bytes()


@pytest.mark.parametrize("ruta", ["modelos.json", "../central/.env", "caja_nodo/no_existe.stl",
                                  "caja_nodo/render_caja_protector_tubo.webp"])
def test_solo_se_sirven_los_archivos_declarados(cliente, ruta):
    assert cliente.get(f"/modelos/archivos/{ruta}").status_code == 404


@pytest.mark.parametrize("cambio, error", [
    (lambda d: d["piezas"][0].update(archivo="../secreto.stl"), "ruta no permitida"),
    (lambda d: d["piezas"][0].update(archivo="caja.obj"), "solo se aceptan"),
    (lambda d: d["piezas"][0].update(cantidad=0), "cantidad"),
    (lambda d: d["piezas"][0].update(medidas_mm=[1, 2]), "medidas_mm"),
    (lambda d: d["piezas"][0].update(vistas=["otra"]), "vistas"),
    (lambda d: d["piezas"].append(dict(d["piezas"][0])), "repetida"),
])
def test_validar_rechaza_datos_malos(cambio, error):
    d = json.loads(json.dumps(DATOS))
    cambio(d)
    with pytest.raises(modelos.ErrorModelos, match=error):
        modelos.validar(d)


def test_sin_modelos_json_avisa(app, cliente, tmp_path: Path):
    ctx = app.extensions["huerto"]
    ctx.cfg = type(ctx.cfg)(**{**ctx.cfg.__dict__, "modelos_dir": str(tmp_path)})
    r = cliente.get("/modelos/datos.json")
    assert r.status_code == 503 and "no existe" in r.get_json()["error"]
    assert cliente.get("/modelos").status_code == 200       # la página igual carga y lo muestra


def test_equipo_e_historia_sigue_siendo_la_ultima_opcion(cliente):
    html = cliente.get("/modelos").get_data(as_text=True)
    submenu = html[html.index('<details class="submenu">'):html.index("</details>")]
    opciones = re.findall(r'<a href="([^"]+)"', submenu)
    assert opciones == ["/", "/montaje", "/modelos", "/contexto", "/equipo"]
