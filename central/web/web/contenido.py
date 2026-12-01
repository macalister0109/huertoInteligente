"""Textos editables del sitio (carpeta contenido/), fuera de las plantillas.

Cada archivo JSON trae texto simple: se escapa siempre y solo `**así**` se
convierte en negrita. Así se puede corregir un texto sin tocar el HTML."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from markupsafe import Markup, escape

CARPETA = Path(__file__).parent / "contenido"
_NEGRITA = re.compile(r"\*\*(.+?)\*\*")


def con_formato(texto: str) -> Markup:
    """Escapa el texto y convierte **negrita** en <strong>."""
    return Markup(_NEGRITA.sub(r"<strong>\1</strong>", str(escape(texto))))


def _formatear(valor: Any) -> Any:
    if isinstance(valor, str):
        return con_formato(valor)
    if isinstance(valor, list):
        return [_formatear(v) for v in valor]
    if isinstance(valor, dict):
        return {k: (v if k in ("id", "url") else _formatear(v)) for k, v in valor.items()}
    return valor


def cargar(nombre: str) -> dict:
    """Lee contenido/<nombre>.json. Se lee en cada visita: son archivos chicos."""
    with open(CARPETA / f"{nombre}.json", encoding="utf-8") as f:
        return _formatear(json.load(f))
