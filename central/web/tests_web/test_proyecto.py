"""Página del proyecto (landing) y menú principal."""

from __future__ import annotations

import re

import pytest

from comun.db import conectar
from pruebas.bd import CFG
from web import crear_app
from web.config import ConfigWeb

pytestmark = pytest.mark.bd


def test_la_pagina_principal_es_la_del_proyecto(cliente):
    r = cliente.get("/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "abastece nuestro taller de Gastronomía" in html
    assert "Quiero participar en el piloto" in html and "Sumarme al piloto" in html
    assert 'id="sumate"' in html and 'href="#sumate"' in html
    for seccion in ("El valor educativo de un huerto muere", "pedagogía de la sencillez",
                    "dos etapas claras", "Compromisos de calidad", "Quiero ser parte del piloto smartYusChaMau"):
        assert seccion in html
    # El dato del 33 % / 32 % va con su fuente y su alcance
    texto = " ".join(html.split())
    assert "Encuesta de Trees.com</a> (7 y 8 de enero de 2022" in texto and "evidencia indirecta" in texto
    assert 'href="/tablero"' in html and "Ver las mediciones reales en vivo" in html
    # Sin códigos internos de ingeniería a la vista del visitante
    assert "HU-0" not in html and "Meta CQ" not in html
    for etiqueta in ("Reacción en clase", "Lectura instantánea", "Cero manuales", "Privacidad total"):
        assert etiqueta in html
    # Portada liviana: problema → solución → compromisos → hoja de ruta → formulario.
    # El montaje, el contexto y el equipo tienen su propia página.
    orden = ['id="solucion"', "Compromisos de calidad", 'id="ruta"', 'id="sumate"']
    posiciones = [html.index(marca) for marca in orden]
    assert posiciones == sorted(posiciones)


def test_la_direccion_anterior_redirige_al_inicio(cliente):
    r = cliente.get("/proyecto")
    assert r.status_code == 301 and r.headers["Location"].endswith("/")


def test_pagina_sin_recursos_externos(cliente):
    """Carga rápida, funciona sin internet y respeta la CSP (script-src 'self')."""
    html = cliente.get("/").get_data(as_text=True)
    # Nada se carga desde afuera (scripts, estilos, imágenes); los enlaces <a> a una fuente sí se permiten
    assert not re.search(r'src="https?://', html)
    assert not re.search(r'<link[^>]+href="https?://', html)
    assert "<style" not in html and "onclick" not in html and "<script>" not in html
    for ruta in ("/static/css/landing.css", "/static/js/landing.js", "/static/img/logo-smartyuschamau-96.webp"):
        assert cliente.get(ruta).status_code == 200


def test_menu_con_las_opciones_actuales(cliente):
    # 6 vistas: 4 públicas bajo «El proyecto», más Camas en vivo y Configuración
    for pagina in ("/", "/montaje", "/contexto", "/equipo", "/tablero"):
        html = cliente.get(pagina).get_data(as_text=True)
        for texto, enlace in (("Inicio", "/"), ("Cómo se montó", "/montaje"), ("Contexto: Huerto YusChaMau", "/contexto"),
                              ("Equipo e historia", "/equipo"),
                              ("Camas en vivo", "/tablero"), ("Configuración", "/configuracion/")):
            assert f'href="{enlace}"' in html and texto in html
        # La pantalla del huerto mide CQ-02/03: no se ofrece a los visitantes
        assert "kiosco=1" not in html and "Pantalla del huerto" not in html
    assert 'href="/tablero" aria-current="page">Camas en vivo' in cliente.get("/tablero").get_data(as_text=True)
    assert 'href="/" aria-current="page">Inicio' in cliente.get("/").get_data(as_text=True)
    # El proyecto como submenú; Camas en vivo y Configuración, enlaces directos
    html = cliente.get("/").get_data(as_text=True)
    assert html.count('<details class="submenu">') == 1
    assert html.index("El proyecto</summary>") < html.index(">Camas en vivo</a>") < html.index(" Configuración</a>")
    for pagina in ("/montaje", "/contexto", "/equipo"):
        assert f'href="{pagina}" aria-current="page">' in cliente.get(pagina).get_data(as_text=True)
    assert 'src="/static/js/menu.js"' in html


def test_formulario_sin_smtp_configurado_lo_avisa(cliente):
    html = cliente.get("/").get_data(as_text=True)
    assert "Falta configurar el envío automático" in html and "SMTP_HOST" in html
    assert 'action="/api/piloto"' in html and 'name="sitio_web"' in html


def test_formulario_con_correo_configurado(bd, difusor, reloj):
    cfg = ConfigWeb(bd=CFG, pin_docente="2468", clave_sesion="x", piloto_correo="huerto@colegio.cl",
                    smtp_host="mail.colegio.cl", smtp_usuario="no-responder@colegio.cl", smtp_clave="x")
    app = crear_app(cfg, difusor=difusor, conectar_bd=lambda: conectar(CFG), reloj=reloj)
    html = app.test_client().get("/").get_data(as_text=True)
    assert 'data-correo="huerto@colegio.cl"' in html and "Falta configurar el envío" not in html


def test_sin_piloto_correo_en_el_env_se_usa_el_del_equipo():
    from web.config import PILOTO_CORREO_POR_DEFECTO, ConfigWeb as _Cfg
    assert PILOTO_CORREO_POR_DEFECTO == "macarena@mjamett.cl"
    assert _Cfg.desde_entorno({}).piloto_correo == "macarena@mjamett.cl"
    assert _Cfg.desde_entorno({"PILOTO_CORREO": "  "}).piloto_correo == "macarena@mjamett.cl"
    assert _Cfg.desde_entorno({"PILOTO_CORREO": "otro@colegio.cl"}).piloto_correo == "otro@colegio.cl"


def test_historia_del_prototipo_con_fotos(cliente):
    html = cliente.get("/montaje").get_data(as_text=True)
    assert "no es una idea en papel" in html and 'id="comparativa"' in html
    assert "Lo que aprendimos en terreno: calibrar con la tierra real" in html
    fotos = re.findall(r'src="(/static/img/prototipo-[^"]+\.webp)"', html)
    assert len(fotos) == 6
    for foto in fotos:
        r = cliente.get(foto)
        assert r.status_code == 200 and r.mimetype == "image/webp"
    # Cada foto con texto alternativo y tamaño (no mueve la página al cargar)
    for img in re.findall(r"<img[^>]+prototipo-[^>]+>", html):
        assert re.search(r'alt="[^"]{20,}"', img) and 'width="' in img and 'loading="lazy"' in img


def test_seccion_del_equipo(cliente):
    html = cliente.get("/equipo").get_data(as_text=True)
    assert "El equipo detrás del código y los sensores" in html
    # Una foto por integrante, en el mismo orden que los nombres
    fotos = re.findall(r'src="(/static/img/equipo-[^"]+\.webp)"', html)
    assert [f.rsplit("/", 1)[1] for f in fotos] == ["equipo-macarena-jamett.webp", "equipo-juan-pablo-moreno.webp",
                                                     "equipo-mayron-orellana.webp", "equipo-gaston-escanilla.webp"]
    for foto in fotos:
        assert cliente.get(foto).status_code == 200
    for nombre in ("Macarena Jamett", "Juan Pablo Moreno", "Mayron Orellana", "Gastón Escanilla"):
        assert nombre in html
    texto = " ".join(html.split())
    assert "Universidad Andrés Bello" in texto and "Proyecto Integrador de Ingeniería de Software" in texto
    assert "especialidad de Gastronomía" in texto


def test_historia_del_proyecto(cliente):
    """La historia sale de contenido/historia.json: un bloque por título, en orden."""
    r = cliente.get("/equipo")
    assert r.status_code == 200
    texto = " ".join(r.get_data(as_text=True).split())
    titulos = ["Cómo nació la idea y el nombre", "Un proyecto que buscaba un lugar real", "Un espacio con historia",
               "El problema que vimos", "Medir en vez de adivinar", "Cómo nació el nombre",
               "Articulación con el colegio", "Lo que aún falta saber", "Fuentes"]
    posiciones = [texto.index(t) for t in titulos]
    assert posiciones == sorted(posiciones)
    # Línea de tiempo del nombre: lista ordenada de 3 pasos, sin imágenes con texto
    linea = re.search(r'<ol class="linea-nombre">(.*?)</ol>', texto).group(1)
    assert linea.count("<li") == 3 and "<img" not in linea
    assert "Huerto inteligente educacional ambiental" in linea and "smartYusChaMau" in linea
    # El proyecto es del equipo del magíster, no del colegio
    assert "aporte del equipo del magíster al colegio" in texto
    # Qué significa YusChaMau: «gracias» en aymara, mapuche y rapanui
    for palabra, lengua in (("<strong>Yus</strong>pagara", "en aymara"), ("<strong>Cha</strong>ltu", "en mapuche"),
                            ("<strong>Mau</strong>ruru", "en rapanui")):
        assert f'<span class="palabra">{palabra}</span> <span class="lengua">{lengua}</span>' in texto
    assert "Programación" not in texto
    # Fuentes con enlace a su versión pública, y sin la encuesta comercial
    for autor in ("Blair, D. (2009)", "Huys, N. et al. (2017)", "Yu, F. (2012)"):
        assert autor in texto
    assert texto.count('rel="noopener"><cite>') == 3
    assert "Trees.com" not in texto
    # El texto se escapa: ** se convierte en negrita, nunca en HTML crudo
    assert "<strong>aporte del equipo del magíster al colegio</strong>" in texto and "**" not in texto


def test_contenido_escapa_html():
    from web.contenido import con_formato
    assert str(con_formato("<b>x</b> y **z**")) == "&lt;b&gt;x&lt;/b&gt; y <strong>z</strong>"


def test_portada_enlaza_la_encuesta_de_trees(cliente):
    texto = " ".join(cliente.get("/").get_data(as_text=True).split())
    assert 'href="https://www.prweb.com/releases/trees-com-survey' in texto


def test_pagina_de_contexto_del_huerto(cliente):
    r = cliente.get("/contexto")
    texto = " ".join(r.get_data(as_text=True).split())
    assert r.status_code == 200
    # Solo datos del informe de contexto (docs/informe-contexto-huerto-yuschamau-cmch.md)
    for dato in ("desde 2019", "Sector El Castillo", "Raíces precolombinas", "Periodo criollo", "Cocina del futuro",
                 "Casa Común", "compostan", "¿Por qué decidimos trabajar en este contexto?"):
        assert dato in texto
    # Qué significa el nombre (según el profesor Alberto Gutiérrez Escanilla)
    assert "quiere decir <strong>«gracias»</strong>" in texto and "<strong>Cha</strong>ltu en mapuche" in texto
    # Fotos de la Semana TP: sin primeros planos de estudiantes, con texto alternativo
    fotos = re.findall(r'src="(/static/img/semana-tp-[^"]+\.webp)"', texto)
    assert len(fotos) == 4
    for foto in fotos:
        assert cliente.get(foto).status_code == 200
    # Galería del recorrido por el espacio: cada foto existe y lleva texto alternativo
    fotos = re.findall(r'<img src="(/static/img/espacio-[^"]+\.webp)"[^>]*alt="([^"]+)"', texto)
    assert len(fotos) == 13
    for foto, alt in fotos:
        assert alt and cliente.get(foto).status_code == 200
    # …en un carrusel; al tocarlas se abren en el visor (galeria.js, script externo por la CSP)
    assert 'class="carrusel"' in texto and '<dialog class="visor"' in texto
    assert cliente.get("/static/js/galeria.js").status_code == 200
    # Todas las páginas públicas llevan el botón al formulario de la portada
    for pagina in ("/montaje", "/contexto", "/equipo"):
        assert 'href="/#sumate"' in cliente.get(pagina).get_data(as_text=True)


def test_montaje_cuenta_el_hallazgo_de_la_sonda_con_fotos(cliente):
    html = cliente.get("/montaje").get_data(as_text=True)
    assert 'id="hallazgo"' in html and "la sonda se corroyó y la cambiamos" in html
    fotos = re.findall(r'src="(/static/img/hallazgo-[^"]+\.webp)"', html)
    assert len(fotos) == 3
    for foto in fotos:
        r = cliente.get(foto)
        assert r.status_code == 200 and r.mimetype == "image/webp"
    for img in re.findall(r"<img[^>]+hallazgo-[^>]+>", html):
        assert re.search(r'alt="[^"]{20,}"', img) and 'width="' in img and 'loading="lazy"' in img


def test_pie_y_fuente_en_todas_las_paginas_salvo_el_kiosco(cliente):
    for pagina in ("/", "/montaje", "/modelos", "/contexto", "/equipo", "/tablero", "/configuracion/"):
        html = cliente.get(pagina, follow_redirects=True).get_data(as_text=True)
        assert '<footer class="pie">' in html, pagina
        assert 'href="/static/css/comun.css"' in html, pagina
    kiosco = cliente.get("/tablero?kiosco=1").get_data(as_text=True)
    assert '<footer class="pie">' not in kiosco
    css = cliente.get("/static/css/comun.css").get_data(as_text=True)
    assert "@font-face" in css and "inter-5.3.0-latin-wght.woff2" in css and "http" not in css
    fuente = cliente.get("/static/fonts/inter-5.3.0-latin-wght.woff2")
    assert fuente.status_code == 200 and fuente.data[:4] == b"wOF2"


def test_modelos_usa_la_plantilla_publica(cliente):
    html = cliente.get("/modelos").get_data(as_text=True)
    assert 'href="/static/css/landing.css"' in html and 'href="/static/css/modelos.css"' in html
    assert 'href="/static/css/huerto.css"' not in html
    assert "Sumarme al piloto" in html
