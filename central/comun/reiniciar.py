"""Borrón y cuenta nueva: borra las MEDICIONES y deja la configuración.

Se usó el 30-11-2026: las lecturas de suelo anteriores no servían (la YL-69
corroída, con el puente en 5V, y la DFRobot sin alimentación por el GPIO 25),
así que las mediciones parten con la DFRobot V2 calibrada.

Borra: lecturas (con sus marcas de calidad), alertas y sus eventos, estados,
agregados, riegos, tendencias, luz diaria, latencias, incidencias, heartbeats
y conexiones de los nodos.

Conserva: camas (con su calibración), cultivos, zonas, nodos (sus tokens:
la placa sigue enviando sin cambios), configuración del huerto, clima de
referencia (viene de Open-Meteo, no de la sonda), historial de sensores
(la historia del montaje y la calibración vigente) y migraciones.

Uso (en el servidor, DESPUÉS de `python -m comun.migrar` y de un respaldo):

    docker compose exec web python -m comun.reiniciar                  # solo muestra qué borraría
    docker compose exec web python -m comun.reiniciar --confirmo-borrar
    docker compose restart procesador web

No se puede deshacer: el respaldo es la única copia de lo borrado.
"""

from __future__ import annotations

import sys

from .config import Config, cargar_env
from .db import conectar

# En orden: primero las tablas que apuntan a otras
TABLAS_MEDICIONES = (
    "eventos_alerta", "alertas", "latencias_pantalla", "calidad_lecturas", "agregados_hora",
    "agregados_dia", "eventos_riego", "tiempos_tendencia", "luz_diaria", "cambios_estado",
    "incidencias", "heartbeats", "conexiones_nodo", "lecturas",
)
# La 010 registra los sensores del montaje v2 a partir de las lecturas: debe
# aplicarse ANTES de borrarlas
MIGRACION_REQUERIDA = "010_luz_y_montaje_v2.sql"


def _existentes(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("""SELECT table_name AS t FROM information_schema.tables
                        WHERE table_schema = DATABASE()""")
        hay = {f["t"] for f in cur.fetchall()}
    return [t for t in TABLAS_MEDICIONES if t in hay]


def contar(conn) -> dict[str, int]:
    """Filas que se borrarían, por tabla."""
    resultado = {}
    with conn.cursor() as cur:
        for tabla in _existentes(conn):           # nombres de una lista fija, nunca del usuario
            cur.execute(f"SELECT COUNT(*) AS n FROM {tabla}")
            resultado[tabla] = cur.fetchone()["n"]
    conn.commit()
    return resultado


def migracion_aplicada(conn) -> bool:
    with conn.cursor() as cur:
        cur.execute("""SELECT 1 FROM information_schema.tables
                        WHERE table_schema = DATABASE() AND table_name = 'migraciones'""")
        if cur.fetchone() is None:
            return False
        cur.execute("SELECT 1 FROM migraciones WHERE nombre = %s", (MIGRACION_REQUERIDA,))
        return cur.fetchone() is not None


def borrar_mediciones(conn) -> dict[str, int]:
    """Borra las mediciones en UNA transacción (todo o nada). Devuelve las filas
    borradas por tabla."""
    borradas = {}
    try:
        with conn.cursor() as cur:
            for tabla in _existentes(conn):
                borradas[tabla] = cur.execute(f"DELETE FROM {tabla}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return borradas


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ["--confirmo-borrar"]):
        print("Uso: python -m comun.reiniciar [--confirmo-borrar]")
        return 2
    cargar_env()
    conn = conectar(Config.desde_entorno())
    try:
        if not migracion_aplicada(conn):
            print(f"Falta la migración {MIGRACION_REQUERIDA}. Aplícala primero "
                  "(python -m comun.migrar): registra los sensores y la calibración a partir de "
                  "las lecturas, así que tiene que correr ANTES de borrarlas.")
            return 1
        filas = contar(conn)
        print("Mediciones que se borran (la configuración, los nodos, el clima de referencia y el "
              "historial de sensores se conservan):")
        for tabla, n in filas.items():
            print(f"  {tabla:20} {n:>8}")
        if argv != ["--confirmo-borrar"]:
            print("\nNo se borró nada. Haz un respaldo y repite con --confirmo-borrar.")
            return 0
        borradas = borrar_mediciones(conn)
        print(f"\nListo: {sum(borradas.values())} filas borradas. Reinicia el procesador y la web "
              "(docker compose restart procesador web): las mediciones parten con la próxima "
              "lectura del nodo.")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
