"""Importa el avance desde el PDF "Plan de estudios" del SIU Guaraní.

Cada materia aparece en una línea como:
    Algoritmos y Programación II (I104) Materia A (Aprobado) Regularidad
Con el código entre paréntesis y la columna "Origen" alcanza para deducir el estado.

Privacidad: solo se leen las líneas de materias y el encabezado de plan. El nombre y el
legajo del PDF no se leen, no se guardan y no aparecen en el resultado.
"""
from __future__ import annotations

import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from .estado import Estado
from .plan import Plan

MAX_PAGINAS = 30
logging.getLogger("pypdf").setLevel(logging.ERROR)   # avisos de PDFs con índice levemente roto

# "(CODIGO) Materia <resto>" -> el código puede venir después de otros paréntesis en el nombre
_FILA = re.compile(r"\(([A-Za-z0-9._-]+)\)\s+Materia\b([^\n]*)")
_ANIO_PLAN = re.compile(r"Plan:\s*\((\d{4})\)")


class ImportacionInvalida(ValueError):
    """El archivo no se pudo leer o no corresponde a este plan."""


@dataclass
class Resultado:
    estado: dict[str, Estado]                         # solo materias con algún estado
    avisos: list[str] = field(default_factory=list)
    leidas: int = 0                                   # filas de materias reconocidas del plan


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto)
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn").lower()


def _estado_desde_origen(resto: str) -> tuple[Estado | None, str | None]:
    """Devuelve (estado, aviso). estado None = sin estado (pendiente o no interpretable)."""
    t = _normalizar(resto).strip()
    if not t:
        return None, None
    if any(p in t for p in ("reprob", "ausente", "libre")):
        return None, "figura reprobada/ausente/libre: se la considera pendiente"
    if "promocion" in t:
        return Estado.PROMOCIONADA, None
    if "regularidad" in t:
        return Estado.CURSADA_APROBADA, None
    if "equivalencia" in t:
        return Estado.APROBADA, "equivalencia: se la considera aprobada"
    if "examen" in t:
        return Estado.APROBADA, None
    if "en curso" in t:
        return Estado.CURSANDO, None
    return None, f"estado no reconocido ('{resto.strip()}')"


def extraer_texto(datos: bytes) -> str:
    try:
        from pypdf import PdfReader
        lector = PdfReader(io.BytesIO(datos))
        return "\n".join((p.extract_text() or "") for p in lector.pages[:MAX_PAGINAS])
    except Exception as e:           # PDF corrupto, protegido, etc.
        raise ImportacionInvalida("No pude leer el PDF. ¿Es el reporte «Plan de estudios» del SIU Guaraní?") from e


def parsear_texto(texto: str, plan: Plan) -> Resultado:
    estado: dict[str, Estado] = {}
    avisos: list[str] = []
    vistas: set[str] = set()
    ajenas: list[str] = []

    for codigo, resto in _FILA.findall(texto):
        if codigo not in plan.materias:
            ajenas.append(codigo)
            continue
        nuevo, aviso = _estado_desde_origen(resto)
        nombre = plan.nombre(codigo)
        if aviso:
            avisos.append(f"{nombre} ({codigo}): {aviso}")
        if codigo in vistas and estado.get(codigo) != nuevo:
            avisos.append(f"{nombre} ({codigo}): aparece más de una vez con estados distintos; se usó la última")
        vistas.add(codigo)
        if nuevo is None:
            estado.pop(codigo, None)
        else:
            estado[codigo] = nuevo

    if not vistas:
        raise ImportacionInvalida(
            "No encontré materias de este plan en el PDF. Revisá que sea el reporte «Plan de estudios» "
            "del SIU Guaraní y de la misma carrera y plan.")

    m = _ANIO_PLAN.search(texto)
    if m and plan.anio and int(m.group(1)) != plan.anio:
        avisos.insert(0, f"El PDF es del plan {m.group(1)} y este mapa usa el plan {plan.anio}: "
                         "los resultados pueden ser incorrectos.")
    if ajenas:
        avisos.append(f"Se ignoraron {len(set(ajenas))} materias que no están en el plan "
                      f"({', '.join(sorted(set(ajenas)))}). Si es tu optativa, marcala a mano.")
    faltan = [i for i in plan.materias if i not in vistas]
    if faltan:
        avisos.append("No figuran en el PDF: " + ", ".join(f"{plan.nombre(i)} ({i})" for i in faltan) + ".")
    return Resultado(estado, avisos, len(vistas))


def importar_pdf(datos: bytes, plan: Plan) -> Resultado:
    return parsear_texto(extraer_texto(datos), plan)
