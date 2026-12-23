"""Análisis sobre el grafo: qué podés cursar, qué te frena, qué final conviene rendir."""
from __future__ import annotations

import networkx as nx

from .estado import Situacion, Visible
from .plan import Plan


def disponibles(sit: dict[str, Situacion]) -> list[str]:
    """Materias que podés cursar ya."""
    return [i for i, s in sit.items() if s.visible == Visible.DISPONIBLE]


def frenos(plan: Plan, sit: dict[str, Situacion]) -> dict[str, tuple[str, ...]]:
    """Materias que avanzaron pero quedaron trabadas -> finales/cursadas que les faltan."""
    trabadas = (Visible.PROMOCIONADA_SIN_VALIDAR, Visible.FINAL_BLOQUEADO)
    return {i: s.bloqueada_por for i, s in sit.items() if s.visible in trabadas}


def finales_que_destraban(plan: Plan, sit: dict[str, Situacion]) -> list[dict]:
    """Finales que ya podés rendir, ordenados por cuánto destraban.

    'destraba' = materias trabadas que dejan de depender de este final.
    'completa' = las que quedan totalmente liberadas (era su único freno).
    """
    trabadas = frenos(plan, sit)
    resultado = []
    for i, s in sit.items():
        if s.visible != Visible.FINAL_HABILITADO:
            continue
        destraba = [y for y, motivos in trabadas.items() if i in motivos]
        completa = [y for y in destraba if trabadas[y] == (i,)]
        resultado.append({"id": i, "destraba": destraba, "completa": completa})
    resultado.sort(key=lambda r: (len(r["completa"]), len(r["destraba"])), reverse=True)
    return resultado


def cuellos_de_botella(plan: Plan) -> list[tuple[str, int]]:
    """Materias ordenadas por cuántas otras dependen de ellas (directa o indirectamente)."""
    conteo = [(i, len(nx.descendants(plan.grafo, i))) for i in plan.materias]
    return sorted(conteo, key=lambda t: t[1], reverse=True)


def camino_critico(plan: Plan, sit: dict[str, Situacion]) -> list[str]:
    """Cadena más larga de cursadas que todavía no tenés aprobadas.

    Como para cursar alcanza la cursada de las correlativas, cada eslabón es
    un cuatrimestre: su largo es el mínimo de cuatrimestres que te quedan
    (contando el actual si estás cursando). No considera finales ni la PPS.
    """
    nodos = [i for i, s in sit.items()
             if not s.tiene_cursada and plan.materias[i].tipo != "pps"]
    sub = plan.grafo.subgraph(nodos)
    return nx.dag_longest_path(sub) if nodos else []


def ordenar(plan: Plan, ids) -> list[str]:
    """Ordena materias como en el plan: por año y cuatrimestre (las sin año, como Inglés, primero)."""
    return sorted(ids, key=lambda i: (plan.materias[i].anio or 0, plan.materias[i].semestre or 0, i))


def correlativas_indirectas(plan: Plan, id_: str) -> list[str]:
    """Materias que hay que tener antes, sin ser correlativas directas (p. ej. Mat. A y B para Mat. D)."""
    directas = set(plan.materias[id_].correlativas)
    return ordenar(plan, nx.ancestors(plan.grafo, id_) - directas)


def habilitadas_indirectas(plan: Plan, id_: str) -> list[str]:
    """Materias que dependen de esta más adelante, sin ser las que habilita directamente."""
    directas = set(plan.grafo.successors(id_))
    return ordenar(plan, nx.descendants(plan.grafo, id_) - directas)
