"""Simulador "qué pasa si": compara tu situación real con una hipotética.

Es una función pura: no guarda nada. La interfaz mantiene las hipótesis aparte del avance real.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .analisis import camino_critico, ordenar
from .estado import Estado, Visible, evaluar, progreso_pps
from .plan import Plan

# cambios que empeoran la situación de una materia
_RETROCESOS = {
    (Visible.DISPONIBLE, Visible.BLOQUEADA),
    (Visible.FINAL_HABILITADO, Visible.FINAL_BLOQUEADO),
    (Visible.PROMOCIONADA_VALIDADA, Visible.PROMOCIONADA_SIN_VALIDAR),
}


@dataclass(frozen=True)
class Comparacion:
    hipotesis: tuple[str, ...]          # materias cuyo estado se cambió (y difiere del real)
    se_habilitan: tuple[str, ...]       # pasan a poder cursarse
    se_validan: tuple[str, ...]         # promocionadas que pasan a validarse
    finales_nuevos: tuple[str, ...]     # finales que pasan a poder rendirse
    retrocesos: tuple[str, ...]         # dejan de estar disponibles / habilitadas / validadas
    cambian: frozenset[str]             # todas las materias cuya situación visible cambia
    pps_antes: dict[str, Any]
    pps_despues: dict[str, Any]
    aprobadas: tuple[int, int]          # (antes, después)
    camino: tuple[int, int]             # cuatrimestres mínimos (antes, después)


def comparar(plan: Plan, real: dict[str, Estado], hipotesis: dict[str, Estado]) -> Comparacion:
    hip = {k: Estado(v) for k, v in hipotesis.items()
           if k in plan.materias and Estado(v) != real.get(k, Estado.PENDIENTE)}
    antes, despues = evaluar(plan, real), evaluar(plan, {**real, **hip})

    cambian = frozenset(i for i in plan.materias if antes[i].visible != despues[i].visible)
    consecuencias = [i for i in cambian if i not in hip]        # lo que provocan tus hipótesis

    def con(pares) -> tuple[str, ...]:
        return tuple(ordenar(plan, [i for i in consecuencias if (antes[i].visible, despues[i].visible) in pares]))

    return Comparacion(
        hipotesis=tuple(ordenar(plan, hip)),
        se_habilitan=con({(Visible.BLOQUEADA, Visible.DISPONIBLE)}),
        se_validan=con({(Visible.PROMOCIONADA_SIN_VALIDAR, Visible.PROMOCIONADA_VALIDADA)}),
        finales_nuevos=con({(Visible.FINAL_BLOQUEADO, Visible.FINAL_HABILITADO)}),
        retrocesos=con(_RETROCESOS),
        cambian=cambian,
        pps_antes=progreso_pps(plan, antes),
        pps_despues=progreso_pps(plan, despues),
        aprobadas=(sum(s.cuenta_aprobada for s in antes.values()), sum(s.cuenta_aprobada for s in despues.values())),
        camino=(len(camino_critico(plan, antes)), len(camino_critico(plan, despues))),
    )
