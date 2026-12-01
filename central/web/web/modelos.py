"""Modelos 3D del nodo (hardware/3d/): lectura y validación de modelos.json.

Los STL no se copian a static/: se sirven desde hardware/3d/ (una sola copia
en el repositorio). En Docker esa carpeta se monta en /app/modelos (ver
docker-compose.yml) y MODELOS_DIR apunta ahí. Sin MODELOS_DIR se usa
hardware/3d/ del repositorio (desarrollo y tests).
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

ARCHIVO_DATOS = "modelos.json"
EXTENSIONES = {".stl": "model/stl", ".glb": "model/gltf-binary"}
CARPETA_DOCKER = Path("/app/modelos")


class ErrorModelos(ValueError):
    """modelos.json falta o no tiene el formato esperado."""


def carpeta(modelos_dir: str = "") -> Path:
    if modelos_dir:
        return Path(modelos_dir)
    aqui = Path(__file__).resolve()
    # central/web/web/modelos.py -> raíz del repositorio = parents[3]
    if len(aqui.parents) > 3 and (aqui.parents[3] / "hardware" / "3d").is_dir():
        return aqui.parents[3] / "hardware" / "3d"
    return CARPETA_DOCKER


def _ruta_segura(texto: Any) -> str:
    """Ruta relativa dentro de la carpeta (sin «..» ni rutas absolutas)."""
    if not isinstance(texto, str) or not texto:
        raise ErrorModelos("archivo vacío")
    ruta = PurePosixPath(texto)
    if ruta.is_absolute() or ".." in ruta.parts or "\\" in texto:
        raise ErrorModelos(f"ruta no permitida: {texto}")
    if ruta.suffix.lower() not in EXTENSIONES:
        raise ErrorModelos(f"{texto}: solo se aceptan {', '.join(sorted(EXTENSIONES))}")
    return str(ruta)


def _vector(v: Any, nombre: str) -> list[float]:
    if not (isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)):
        raise ErrorModelos(f"{nombre} debe ser una lista de 3 números")
    return [float(x) for x in v]


def validar(datos: Any) -> dict:
    """Revisa la estructura de modelos.json y devuelve los datos normalizados."""
    if not isinstance(datos, dict):
        raise ErrorModelos("modelos.json debe ser un objeto")
    vistas = datos.get("vistas")
    if not isinstance(vistas, list) or not vistas:
        raise ErrorModelos("faltan las vistas")
    ids_vistas = set()
    for v in vistas:
        if not isinstance(v, dict) or not v.get("id") or not v.get("nombre"):
            raise ErrorModelos("cada vista necesita id y nombre")
        ids_vistas.add(v["id"])
    piezas = datos.get("piezas")
    if not isinstance(piezas, list):
        raise ErrorModelos("faltan las piezas")
    ids = set()
    for p in piezas:
        if not isinstance(p, dict):
            raise ErrorModelos("cada pieza debe ser un objeto")
        for campo in ("id", "nombre", "material"):
            if not isinstance(p.get(campo), str) or not p[campo].strip():
                raise ErrorModelos(f"pieza sin {campo}")
        if p["id"] in ids:
            raise ErrorModelos(f"pieza repetida: {p['id']}")
        ids.add(p["id"])
        p["archivo"] = _ruta_segura(p.get("archivo"))
        p["medidas_mm"] = _vector(p.get("medidas_mm"), f"{p['id']}.medidas_mm")
        if not isinstance(p.get("cantidad"), int) or p["cantidad"] < 1:
            raise ErrorModelos(f"{p['id']}: la cantidad debe ser un entero de 1 o más")
        armado = p.get("armado") or {}
        armado["posicion"] = _vector(armado.get("posicion", [0, 0, 0]), f"{p['id']}.armado.posicion")
        armado["giro_grados"] = _vector(armado.get("giro_grados", [0, 0, 0]), f"{p['id']}.armado.giro_grados")
        if "paso" in armado:
            armado["paso"] = _vector(armado["paso"], f"{p['id']}.armado.paso")
        p["armado"] = armado
        p["explosion"] = _vector(p.get("explosion", [0, 0, 0]), f"{p['id']}.explosion")
        if "explosion_paso" in p:
            p["explosion_paso"] = _vector(p["explosion_paso"], f"{p['id']}.explosion_paso")
        desconocidas = set(p.get("vistas") or []) - ids_vistas
        if not p.get("vistas") or desconocidas:
            raise ErrorModelos(f"{p['id']}: vistas desconocidas o vacías {sorted(desconocidas)}")
    return datos


def cargar(dir_modelos: Path) -> dict:
    ruta = dir_modelos / ARCHIVO_DATOS
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ErrorModelos(f"no existe {ruta}") from e
    except ValueError as e:
        raise ErrorModelos(f"{ARCHIVO_DATOS} no es JSON válido: {e}") from e
    return validar(datos)


def archivos(datos: dict) -> set[str]:
    """Rutas de los archivos que se pueden descargar (solo los de modelos.json)."""
    return {p["archivo"] for p in datos["piezas"]}
