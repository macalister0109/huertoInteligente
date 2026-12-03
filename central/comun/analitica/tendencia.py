"""Tendencias: regresión lineal y textos simples. Funciones puras (sin BD).

* regresion_lineal: mínimos cuadrados (y = a + b·t) con t en horas. Devuelve
  la pendiente (puntos % por hora), el intercepto, el R² y el número de puntos.
  Python puro: no necesita numpy (corre igual en la Raspberry Pi).
* Etiqueta de la pendiente de la humedad del suelo (valores de EJEMPLO,
  configurables con TENDENCIA_PTS_RAPIDO y TENDENCIA_PTS_ESTABLE):
      pendiente < −1,0 pts/h       «Secándose rápido»
      −1,0 ≤ pendiente < −0,2      «Secándose lento»
      −0,2 ≤ pendiente ≤ +0,2      «Estable»
      pendiente > +0,2             «Subiendo»
* Etiqueta de la pendiente de la temperatura (°C por hora, ventana corta de
  3 h porque sigue el ciclo del día): sobre +0,5 «Subiendo», bajo −0,5
  «Bajando», entre medio «Estable» (TENDENCIA_TEMP_ESTABLE).
* comparar_dias: temperatura o luz de hoy frente a los días anteriores a la
  misma hora del día («Sobre lo habitual», «Similar a lo habitual», «Bajo lo
  habitual»). La luz se compara en %: 25 % más luz ya se nota; en lux absolutos
  no, porque el día nublado y el soleado difieren en miles.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Iterable, Optional, Sequence

SECANDOSE_RAPIDO = "Secándose rápido"
SECANDOSE_LENTO = "Secándose lento"
ESTABLE = "Estable"
SUBIENDO = "Subiendo"
SIN_DATOS = "Sin datos suficientes"
BAJANDO = "Bajando"
SOBRE_LO_HABITUAL = "Sobre lo habitual"
SIMILAR_LO_HABITUAL = "Similar a lo habitual"
BAJO_LO_HABITUAL = "Bajo lo habitual"
LUX_MIN_COMPARAR = 10.0      # con menos luz media que esto (casi noche) el % no dice nada


@dataclass(frozen=True)
class Ajuste:
    pendiente: float          # unidades por hora
    intercepto: float         # valor en t = 0 (el instante de referencia)
    r2: Optional[float]       # None si los valores son todos iguales (no hay varianza)
    n: int
    t0: datetime              # instante de referencia (t = 0)

    def valor_en(self, t: datetime) -> float:
        return self.intercepto + self.pendiente * (t - self.t0).total_seconds() / 3600


def regresion_lineal(puntos: Sequence[tuple[datetime, float]],
                     t0: Optional[datetime] = None) -> Optional[Ajuste]:
    """None con menos de 2 puntos o si todos tienen la misma hora."""
    n = len(puntos)
    if n < 2:
        return None
    t0 = t0 or puntos[0][0]
    xs = [(t - t0).total_seconds() / 3600 for t, _ in puntos]
    ys = [float(v) for _, v in puntos]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    b = sxy / sxx
    a = my - b * mx
    if syy == 0:
        r2 = None                       # recta perfecta y plana: R² no está definido
    else:
        sse = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
        r2 = max(0.0, 1 - sse / syy)
    return Ajuste(b, a, r2, n, t0)


def etiqueta_suelo(pendiente: Optional[float], rapido: float = 1.0, estable: float = 0.2) -> str:
    if pendiente is None:
        return SIN_DATOS
    if pendiente > estable:
        return SUBIENDO
    if pendiente >= -estable:
        return ESTABLE
    if pendiente >= -rapido:
        return SECANDOSE_LENTO
    return SECANDOSE_RAPIDO


def etiqueta_temp(pendiente: Optional[float], estable: float = 0.5) -> str:
    if pendiente is None:
        return SIN_DATOS
    if pendiente > estable:
        return SUBIENDO
    if pendiente < -estable:
        return BAJANDO
    return ESTABLE


def _decimal(x: float, d: int = 1) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def _miles(x: float) -> str:
    """12345.6 -> «12.346» (separador de miles de Chile)."""
    return f"{round(x):,d}".replace(",", ".")


@dataclass(frozen=True)
class PendienteVentana:
    horas: float
    ajuste: Optional[Ajuste]
    etiqueta: str
    unidad: str = "puntos"

    @property
    def texto(self) -> str:
        if self.ajuste is None:
            return f"{SIN_DATOS} en las últimas {self.horas:g} h"
        p = self.ajuste.pendiente
        signo = "+" if p > 0 else "−" if p < 0 else ""
        return (f"{self.etiqueta} ({signo}{_decimal(abs(p))} {self.unidad} por hora "
                f"en las últimas {self.horas:g} h)")


def pendiente_ventana(puntos: Iterable[tuple[datetime, float]], ahora: datetime, horas: float,
                      min_puntos: int = 6, cobertura_min: float = 0.5,
                      rapido: float = 1.0, estable: float = 0.2,
                      etiquetar: Optional[Callable[[float], str]] = None,
                      unidad: str = "puntos") -> PendienteVentana:
    """Pendiente de los puntos en [ahora − horas, ahora]. Exige `min_puntos` y
    que los datos cubran al menos `cobertura_min` de la ventana (de la primera
    a la última lectura): con dos lecturas juntas no se puede hablar de tendencia.
    Sin `etiquetar` se usan las etiquetas del suelo (`rapido`, `estable`)."""
    desde = ahora - timedelta(hours=horas)
    en_ventana = sorted((t, v) for t, v in puntos if desde <= t <= ahora)
    if len(en_ventana) < min_puntos:
        return PendienteVentana(horas, None, SIN_DATOS, unidad)
    if (en_ventana[-1][0] - en_ventana[0][0]) < timedelta(hours=horas * cobertura_min):
        return PendienteVentana(horas, None, SIN_DATOS, unidad)
    ajuste = regresion_lineal(en_ventana, t0=ahora)
    if ajuste is None:
        return PendienteVentana(horas, None, SIN_DATOS, unidad)
    etiqueta = (etiquetar(ajuste.pendiente) if etiquetar
                else etiqueta_suelo(ajuste.pendiente, rapido, estable))
    return PendienteVentana(horas, ajuste, etiqueta, unidad)


# ------------------------------------------- hoy frente a los días anteriores

@dataclass(frozen=True)
class ComparacionDias:
    """Media de `variable` («temp» o «luz») en el tramo del día que se compara
    frente a la media de los mismos tramos de los días anteriores."""
    variable: str
    cuando: str                     # «hoy» o «ayer»
    hasta_hora: Optional[str]       # «15:20» si el tramo es «hoy hasta ahora»; None = día completo
    actual: Optional[float]
    referencia: Optional[float]     # promedio de los días anteriores con datos
    n_dias: int                     # días anteriores con datos suficientes
    etiqueta: str

    @property
    def diferencia(self) -> Optional[float]:
        """°C para la temperatura; % de la luz media para la luz."""
        if self.actual is None or self.referencia is None:
            return None
        if self.variable == "luz":
            if self.referencia < LUX_MIN_COMPARAR:
                return None
            return round((self.actual - self.referencia) / self.referencia * 100, 0)
        return round(self.actual - self.referencia, 1)

    @property
    def texto(self) -> str:
        tramo = (f"{self.cuando.capitalize()} hasta las {self.hasta_hora}" if self.hasta_hora
                 else self.cuando.capitalize())
        if self.etiqueta == SIN_DATOS:
            nombre = "la temperatura" if self.variable == "temp" else "la luz"
            return f"{tramo}: sin datos suficientes para comparar {nombre} con los días anteriores."
        mismo = "a la misma hora" if self.hasta_hora else "el día completo"
        d = self.diferencia
        if self.variable == "temp":
            medida = f"la cama promedia {_decimal(self.actual, 0)} °C"
            antes = f"{_decimal(self.referencia, 0)} °C"
            if self.etiqueta == SIMILAR_LO_HABITUAL:
                cierre = "parecido"
            else:
                cierre = f"{_decimal(abs(d), 0)} °C {'más' if d > 0 else 'menos'}"
        else:
            medida = f"la luz promedia {_miles(self.actual)} lux"
            antes = f"{_miles(self.referencia)} lux"
            if self.etiqueta == SIMILAR_LO_HABITUAL:
                cierre = "parecido"
            else:
                cierre = f"{_decimal(abs(d), 0)} % {'más' if d > 0 else 'menos'}"
        return (f"{tramo} {medida}; los {self.n_dias} días anteriores, {mismo}, "
                f"{antes}: {cierre} ({self.etiqueta.lower()}).")


def comparar_dias(variable: str, cuando: str, hasta_hora: Optional[str], actual: Optional[float],
                  anteriores: Sequence[float], umbral: float, min_dias: int = 3) -> ComparacionDias:
    """`umbral`: °C para «temp», % para «luz». Con menos de `min_dias` días
    anteriores con datos (o sin dato hoy) no se compara."""
    anteriores = [v for v in anteriores if v is not None]
    if actual is None or len(anteriores) < min_dias:
        return ComparacionDias(variable, cuando, hasta_hora, actual, None, len(anteriores), SIN_DATOS)
    referencia = round(sum(anteriores) / len(anteriores), 2)
    c = ComparacionDias(variable, cuando, hasta_hora, round(actual, 2), referencia,
                        len(anteriores), SIMILAR_LO_HABITUAL)
    d = c.diferencia
    if d is None:            # luz: casi noche también en los días anteriores
        return ComparacionDias(variable, cuando, hasta_hora, c.actual, referencia,
                               len(anteriores), SIN_DATOS)
    if abs(d) < umbral:
        return c
    return ComparacionDias(variable, cuando, hasta_hora, c.actual, referencia, len(anteriores),
                           SOBRE_LO_HABITUAL if d > 0 else BAJO_LO_HABITUAL)


# --------------------------------------------------------------- media móvil

def media_movil(horas: Sequence[tuple[datetime, float, int]], ahora: datetime,
                ventana_h: float = 24, min_n: int = 1) -> Optional[float]:
    """Media de las últimas `ventana_h` horas a partir de los agregados por hora
    (hora_inicio, media, n_lecturas), ponderada por el número de lecturas."""
    desde = ahora - timedelta(hours=ventana_h)
    usados = [(m, n) for t, m, n in horas if desde <= t < ahora and m is not None and n >= min_n]
    total = sum(n for _, n in usados)
    return None if total == 0 else round(sum(m * n for m, n in usados) / total, 2)


def serie_media_movil(horas: Sequence[tuple[datetime, float, int]], desde: datetime,
                      hasta: datetime, ventana_h: float = 24) -> list[tuple[datetime, Optional[float]]]:
    """Media móvil al final de cada hora entre `desde` y `hasta` (para graficar)."""
    ordenadas = sorted(horas)
    resultado = []
    t = desde.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    while t <= hasta:
        resultado.append((t, media_movil(ordenadas, t, ventana_h)))
        t += timedelta(hours=1)
    return resultado


# ---------------------------------------------------------- amplitud térmica

@dataclass(frozen=True)
class ComparacionAmplitud:
    cama_min: Optional[float]
    cama_max: Optional[float]
    exterior_min: Optional[float]
    exterior_max: Optional[float]

    @property
    def cama(self) -> Optional[float]:
        return None if self.cama_min is None else round(self.cama_max - self.cama_min, 1)

    @property
    def exterior(self) -> Optional[float]:
        return None if self.exterior_min is None else round(self.exterior_max - self.exterior_min, 1)

    @property
    def diferencia(self) -> Optional[float]:
        if self.cama is None or self.exterior is None:
            return None
        return round(self.cama - self.exterior, 1)

    def texto(self, cuando: str = "ayer") -> Optional[str]:
        if self.cama is None:
            return None
        base = (f"{cuando.capitalize()} la temperatura de la cama varió {_decimal(self.cama, 0)} °C "
                f"(de {_decimal(self.cama_min, 0)} a {_decimal(self.cama_max, 0)} °C)")
        if self.exterior is None:
            return base + "."
        d = self.diferencia
        if abs(d) < 2:                       # dentro del error del DHT11
            comparacion = "parecido a la zona"
        elif d > 0:
            comparacion = f"{_decimal(d, 0)} °C más que la zona"
        else:
            comparacion = f"{_decimal(abs(d), 0)} °C menos que la zona"
        return f"{base}; afuera, {_decimal(self.exterior, 0)} °C: {comparacion}."
