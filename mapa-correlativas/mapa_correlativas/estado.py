"""Estados de las materias y cálculo de la situación real de cada una.

Lo que carga la persona (Estado) es simple. Lo que se muestra en el mapa
(Visible) se CALCULA a partir del grafo: por ejemplo, una materia
"promocionada" queda "sin validar" mientras a alguna correlativa le falte el final.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .plan import Plan


class Estado(str, Enum):
    """Lo que la persona carga."""
    PENDIENTE = "pendiente"
    CURSANDO = "cursando"
    CURSADA_APROBADA = "cursada_aprobada"   # regular: falta el final
    PROMOCIONADA = "promocionada"           # promoción directa (sin final propio)
    APROBADA = "aprobada"                   # final aprobado


class Visible(str, Enum):
    """Lo que se calcula y se muestra en el mapa."""
    APROBADA = "aprobada"
    PROMOCIONADA_VALIDADA = "promocionada_validada"      # cuenta como aprobada
    PROMOCIONADA_SIN_VALIDAR = "promocionada_sin_validar"
    FINAL_HABILITADO = "cursada_final_habilitado"        # ya podés rendir el final
    FINAL_BLOQUEADO = "cursada_final_bloqueado"          # falta final de una correlativa
    CURSANDO = "cursando"
    DISPONIBLE = "disponible"                            # podés cursarla ya
    BLOQUEADA = "bloqueada"                              # falta cursada de una correlativa


_CON_CURSADA = {Estado.CURSADA_APROBADA, Estado.PROMOCIONADA, Estado.APROBADA}


@dataclass(frozen=True)
class Situacion:
    id: str
    cargado: Estado
    visible: Visible
    bloqueada_por: tuple[str, ...] = ()   # ids de materias que la frenan
    motivos: tuple[str, ...] = ()         # textos extra (p. ej. requisitos de la PPS)

    @property
    def cuenta_aprobada(self) -> bool:
        return self.visible in (Visible.APROBADA, Visible.PROMOCIONADA_VALIDADA)

    @property
    def tiene_cursada(self) -> bool:
        return self.cargado in _CON_CURSADA


# ---------------------------------------------------------------- persistencia
def cargar_estado(ruta: str | Path) -> dict[str, Estado]:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return {k: Estado(v) for k, v in datos["materias"].items()}


def guardar_estado(ruta: str | Path, estado: dict[str, Estado]) -> None:
    datos = {"materias": {k: Estado(v).value for k, v in sorted(estado.items())
                          if Estado(v) != Estado.PENDIENTE}}
    Path(ruta).write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")


# ---------------------------------------------------------------- cálculo
def _contable_para_pps(plan: Plan, id_: str) -> bool:
    m, r = plan.materias[id_], plan.reglas.get("pps", {})
    if m.tipo == "pps":
        return False
    if m.tipo == "idioma":
        return r.get("cuentan_ingles", True)
    if m.tipo == "optativa":
        return r.get("cuenta_optativa", True)
    return True


def progreso_pps(plan: Plan, sit: dict[str, Situacion]) -> dict:
    r = plan.reglas.get("pps", {})
    minimo = r.get("minimo_aprobadas", 0)
    aprobadas = sum(1 for i, s in sit.items()
                    if s.cuenta_aprobada and _contable_para_pps(plan, i))
    faltan_previas = [i for i in r.get("requiere", []) if not sit[i].cuenta_aprobada]
    return {
        "aprobadas": aprobadas,
        "requeridas": minimo,
        "faltan": max(0, minimo - aprobadas),
        "requisitos_pendientes": faltan_previas,
        "cumple": aprobadas >= minimo and not faltan_previas,
    }


def evaluar(plan: Plan, estado: dict[str, Estado]) -> dict[str, Situacion]:
    """Calcula la situación visible de todas las materias."""
    sit: dict[str, Situacion] = {}

    for id_ in plan.orden_topologico():
        m = plan.materias[id_]
        if m.tipo == "pps":
            continue                                   # se resuelve al final
        cargado = Estado(estado.get(id_, Estado.PENDIENTE))
        sin_final = tuple(c for c in m.correlativas if not sit[c].cuenta_aprobada)
        sin_cursada = tuple(c for c in m.correlativas if not sit[c].tiene_cursada)

        if cargado == Estado.APROBADA:
            sit[id_] = Situacion(id_, cargado, Visible.APROBADA)
        elif cargado == Estado.PROMOCIONADA:
            if sin_final:
                sit[id_] = Situacion(id_, cargado, Visible.PROMOCIONADA_SIN_VALIDAR, sin_final)
            else:
                sit[id_] = Situacion(id_, cargado, Visible.PROMOCIONADA_VALIDADA)
        elif cargado == Estado.CURSADA_APROBADA:
            if sin_final:
                sit[id_] = Situacion(id_, cargado, Visible.FINAL_BLOQUEADO, sin_final)
            else:
                sit[id_] = Situacion(id_, cargado, Visible.FINAL_HABILITADO)
        elif cargado == Estado.CURSANDO:
            sit[id_] = Situacion(id_, cargado, Visible.CURSANDO)
        elif sin_cursada:
            sit[id_] = Situacion(id_, cargado, Visible.BLOQUEADA, sin_cursada)
        else:
            sit[id_] = Situacion(id_, cargado, Visible.DISPONIBLE)

    # PPS: requisito especial (contador de materias aprobadas + inglés)
    for id_, m in plan.materias.items():
        if m.tipo != "pps":
            continue
        cargado = Estado(estado.get(id_, Estado.PENDIENTE))
        prog = progreso_pps(plan, sit)
        if cargado == Estado.APROBADA:
            sit[id_] = Situacion(id_, cargado, Visible.APROBADA)
        elif cargado == Estado.CURSANDO:
            sit[id_] = Situacion(id_, cargado, Visible.CURSANDO)
        elif prog["cumple"]:
            sit[id_] = Situacion(id_, cargado, Visible.DISPONIBLE,
                                 motivos=("Cumple requisito para la PPS",))
        else:
            motivos = []
            if prog["faltan"]:
                motivos.append(f"Faltan {prog['faltan']} materias aprobadas "
                               f"({prog['aprobadas']}/{prog['requeridas']})")
            for i in prog["requisitos_pendientes"]:
                motivos.append(f"Falta aprobar {plan.nombre(i)}")
            sit[id_] = Situacion(id_, cargado, Visible.BLOQUEADA,
                                 tuple(prog["requisitos_pendientes"]), tuple(motivos))
    return sit


def validar_estado(plan: Plan, estado: dict[str, Estado]) -> list[str]:
    """Detecta cargas imposibles (útil cuando se edita a mano)."""
    avisos = []
    for id_, e in estado.items():
        if id_ not in plan.materias:
            avisos.append(f"{id_}: no existe en el plan")
    sit = evaluar(plan, estado)
    for id_, s in sit.items():
        m = plan.materias[id_]
        if m.tipo == "pps":
            if s.cargado in (Estado.CURSANDO, Estado.APROBADA) and s.visible == Visible.BLOQUEADA:
                avisos.append(f"{id_}: cargada como {s.cargado.value} pero no cumple los requisitos")
            continue
        sin_cursada = [c for c in m.correlativas if not sit[c].tiene_cursada]
        if s.cargado != Estado.PENDIENTE and sin_cursada:
            avisos.append(f"{id_}: figura {s.cargado.value} pero falta la cursada de {', '.join(sin_cursada)}")
        if s.cargado == Estado.APROBADA:
            sin_final = [c for c in m.correlativas if not sit[c].cuenta_aprobada]
            if sin_final:
                avisos.append(f"{id_}: figura aprobada pero falta el final de {', '.join(sin_final)}")
    return avisos
