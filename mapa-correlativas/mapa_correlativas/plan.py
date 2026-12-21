"""Carga y validación del plan de estudios (YAML) y construcción del grafo."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import yaml

TIPOS_VALIDOS = {"obligatoria", "optativa", "idioma", "pps"}


class PlanInvalido(ValueError):
    """El archivo del plan tiene errores (ids duplicados, ciclos, etc.)."""


@dataclass(frozen=True)
class Materia:
    id: str
    nombre: str
    tipo: str                      # obligatoria | optativa | idioma | pps
    area: str = "otro"
    anio: int | None = None
    semestre: int | None = None
    correlativas: tuple[str, ...] = ()   # solo las inmediatas


@dataclass
class Plan:
    carrera: str
    materias: dict[str, Materia]
    reglas: dict
    grafo: nx.DiGraph              # arista X -> Y: "X es correlativa de Y"
    anio: int | None = None        # año del plan de estudios (p. ej. 2024)

    def orden_topologico(self) -> list[str]:
        return list(nx.topological_sort(self.grafo))

    def nombre(self, id_: str) -> str:
        return self.materias[id_].nombre


def cargar_plan(ruta: str | Path) -> Plan:
    datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))
    errores: list[str] = []
    materias: dict[str, Materia] = {}

    for m in datos["materias"]:
        if m["id"] in materias:
            errores.append(f"Materia duplicada: {m['id']}")
            continue
        if m["tipo"] not in TIPOS_VALIDOS:
            errores.append(f"{m['id']}: tipo inválido '{m['tipo']}'")
        materias[m["id"]] = Materia(
            id=m["id"], nombre=m["nombre"], tipo=m["tipo"],
            area=m.get("area", "otro"), anio=m.get("anio"),
            semestre=m.get("semestre"),
            correlativas=tuple(m.get("correlativas", [])),
        )

    g = nx.DiGraph()
    g.add_nodes_from(materias)
    for m in materias.values():
        for c in m.correlativas:
            if c not in materias:
                errores.append(f"{m.id}: correlativa inexistente '{c}'")
            elif c == m.id:
                errores.append(f"{m.id}: es correlativa de sí misma")
            else:
                g.add_edge(c, m.id)

    if errores:
        raise PlanInvalido("\n".join(errores))
    if not nx.is_directed_acyclic_graph(g):
        ciclo = " -> ".join(u for u, _ in nx.find_cycle(g))
        raise PlanInvalido(f"Hay un ciclo de correlativas: {ciclo}")

    return Plan(datos["carrera"], materias, datos.get("reglas", {}), g, datos.get("plan"))
