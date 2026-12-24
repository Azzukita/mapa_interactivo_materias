"""Funciones puras de presentación (sin Dash): posiciones, elementos y estilos del grafo."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from .analisis import correlativas_indirectas, habilitadas_indirectas
from .estado import Situacion, Visible
from .plan import Materia, Plan

ETIQUETA = {
    Visible.APROBADA: "Aprobada",
    Visible.PROMOCIONADA_VALIDADA: "Promocionada (validada)",
    Visible.PROMOCIONADA_SIN_VALIDAR: "Promocionada sin validar",
    Visible.FINAL_HABILITADO: "Cursada aprobada - final habilitado",
    Visible.FINAL_BLOQUEADO: "Cursada aprobada - final bloqueado",
    Visible.CURSANDO: "Cursando",
    Visible.DISPONIBLE: "Disponible para cursar",
    Visible.BLOQUEADA: "Bloqueada",
}

COLORES: dict[Visible, dict[str, Any]] = {
    Visible.APROBADA:                 dict(fondo="#2e7d32", texto="#ffffff", borde="#1b5e20"),
    Visible.PROMOCIONADA_VALIDADA:    dict(fondo="#2e7d32", texto="#ffffff", borde="#1e88e5", ancho=5),
    Visible.PROMOCIONADA_SIN_VALIDAR: dict(fondo="#ffb300", texto="#3e2723", borde="#e65100"),
    Visible.FINAL_HABILITADO:         dict(fondo="#4fc3f7", texto="#01293b", borde="#0277bd"),
    Visible.FINAL_BLOQUEADO:          dict(fondo="#cfd8dc", texto="#263238", borde="#e53935", estilo="dashed", ancho=3),
    Visible.CURSANDO:                 dict(fondo="#7e57c2", texto="#ffffff", borde="#4527a0"),
    Visible.DISPONIBLE:               dict(fondo="#ffffff", texto="#1b5e20", borde="#2e7d32", ancho=3),
    Visible.BLOQUEADA:                dict(fondo="#eceff1", texto="#90a4ae", borde="#cfd8dc"),
}

COLOR_PREVIA = "#1565c0"     # flechas hacia la materia seleccionada
COLOR_HABILITA = "#ef6c00"   # flechas que salen de la materia seleccionada
COLOR_FRENO = "#e53935"      # flecha de un final que te falta

ANCHO_COL, ALTO_FILA, ALTO_FILA_V = 235, 110, 125
ANCHO_COL_COMPACTA, ALTO_FILA_COMPACTA = 190, 135   # celular: nodos más juntos pero con letra más grande


# ------------------------------------------------------------------ posiciones
def _clave(m: Materia) -> tuple[int, int]:
    """Clave de orden (año, cuatrimestre). Solo para materias que tienen año."""
    if m.anio is None:
        raise ValueError(f"{m.id} no tiene año")
    return (m.anio, m.semestre if m.semestre is not None else 99)


def columnas_grilla(plan: Plan) -> list[tuple[str, list[Materia]]]:
    """Columnas de la cuadrícula: [(título, [materias])], de izquierda a derecha.

    Las materias con año y cuatrimestre van en su columna; las que no tienen año
    (p. ej. Inglés) se insertan justo antes de la primera columna que las necesita.
    """
    mats = list(plan.materias.values())
    con_anio = [m for m in mats if m.anio is not None]
    claves = sorted({_clave(m) for m in con_anio})
    cols: dict[tuple[int, int], list[Materia]] = {k: [m for m in con_anio if _clave(m) == k] for k in claves}

    antes: dict[int, list[Materia]] = defaultdict(list)
    for m in (m for m in mats if m.anio is None):
        sucesoras = [_clave(plan.materias[s]) for s in plan.grafo.successors(m.id)
                     if plan.materias[s].anio is not None]
        antes[claves.index(min(sucesoras)) if sucesoras else len(claves)].append(m)

    resultado: list[tuple[str, list[Materia]]] = []
    for idx in range(len(claves) + 1):
        if antes.get(idx):
            sucs = [a for m in antes[idx] for s in plan.grafo.successors(m.id)
                    if (a := plan.materias[s].anio) is not None]
            titulo = f"Previa a {min(sucs)}° año" if sucs else "Otras"
            resultado.append((titulo, antes[idx]))
        if idx < len(claves):
            anio, sem = claves[idx]
            ms = cols[claves[idx]]
            if sem == 99:
                titulo = "Optativa y PPS" if all(m.tipo in ("optativa", "pps") for m in ms) else f"{anio}° año"
            else:
                titulo = f"{anio}° año · {sem}° cuat."
            resultado.append((titulo, ms))
    return resultado


def _encabezado(c: int, titulo: str) -> dict:
    return {"data": {"id": f"encabezado_{c}", "label": titulo}, "classes": "encabezado",
            "selectable": False, "grabbable": False}


def _posiciones_compactas(columnas: list[tuple[str, list[Materia]]],
                          por_fila: int = 2) -> tuple[dict[str, dict], list[dict]]:
    """Vista para celular: una columna angosta, cada grupo con su título arriba y pocas materias por fila."""
    pos: dict[str, dict] = {}
    encabezados: list[dict] = []
    centro = (por_fila - 1) * ANCHO_COL_COMPACTA / 2
    y = 0.0
    for c, (titulo, ms) in enumerate(columnas):
        pos[f"encabezado_{c}"] = {"x": centro, "y": y}
        encabezados.append(_encabezado(c, titulo))
        y += 0.7 * ALTO_FILA_COMPACTA
        for i in range(0, len(ms), por_fila):
            fila = ms[i:i + por_fila]
            desfase = (por_fila - len(fila)) / 2
            for k, m in enumerate(fila):
                pos[m.id] = {"x": (k + desfase) * ANCHO_COL_COMPACTA, "y": y}
            y += ALTO_FILA_COMPACTA
        y += 0.25 * ALTO_FILA_COMPACTA
    return pos, encabezados


def posiciones_grilla(plan: Plan, vertical: bool = False, compacta: bool = False) -> tuple[dict[str, dict], list[dict]]:
    """Devuelve (posiciones por id de materia, nodos de encabezado).

    vertical=False: cada año/cuatrimestre es una columna (flechas hacia la derecha).
    vertical=True: es una fila (flechas hacia abajo); entra mejor en pantallas angostas.
    """
    columnas = columnas_grilla(plan)
    if compacta and vertical:
        return _posiciones_compactas(columnas)
    ancho_col, alto_fila = (ANCHO_COL_COMPACTA + 15, ALTO_FILA_COMPACTA) if compacta else (ANCHO_COL, ALTO_FILA)
    alto = max(len(ms) for _, ms in columnas)
    pos, encabezados = {}, []
    for c, (titulo, ms) in enumerate(columnas):
        desfase = (alto - len(ms)) / 2
        for r, m in enumerate(ms):
            if vertical:
                pos[m.id] = {"x": (r + desfase) * ANCHO_COL, "y": c * ALTO_FILA_V}
            else:
                pos[m.id] = {"x": c * ancho_col, "y": (r + desfase) * alto_fila}
        hid = f"encabezado_{c}"
        pos[hid] = ({"x": -1.15 * ANCHO_COL, "y": c * ALTO_FILA_V} if vertical
                    else {"x": c * ancho_col, "y": -0.9 * alto_fila})
        encabezados.append(_encabezado(c, titulo))
    return pos, encabezados


# ------------------------------------------------------------------ elementos y layout
def elementos(plan: Plan, modo: str, compacta: bool = False) -> list[dict]:
    nodos = [{"data": {"id": m.id, "label": f"{m.id}\n{m.nombre}"}} for m in plan.materias.values()]
    aristas = [{"data": {"id": f"{u}->{v}", "source": u, "target": v}} for u, v in plan.grafo.edges]
    extra = (posiciones_grilla(plan, modo == "vertical", compacta)[1]
             if modo in ("grilla", "vertical") else [])
    return extra + nodos + aristas


def layout(plan: Plan, modo: str, compacta: bool = False) -> dict:
    if modo in ("grilla", "vertical"):
        pos = posiciones_grilla(plan, modo == "vertical", compacta)[0]
        # fitAncho: la vista de celular es larga y angosta, se ajusta al ancho (lo lee assets en navegacion.py)
        # celular: Vertical se ajusta al ancho; Cuadrícula abre ampliada en el comienzo (lo lee navegacion.js)
        ancho = compacta and modo == "vertical"
        return {"name": "preset", "positions": pos, "fit": not compacta, "padding": 30,
                "fitAncho": ancho, "inicio": compacta and not ancho}
    return {"name": "dagre", "rankDir": "LR", "nodeSep": 15 if compacta else 25,
            "rankSep": 60 if compacta else 100, "fit": not compacta, "padding": 30, "inicio": compacta}


# ------------------------------------------------------------------ estilos
def _estilo_nodo(v: Visible) -> dict:
    c = COLORES[v]
    return {"background-color": c["fondo"], "color": c["texto"], "border-color": c["borde"],
            "border-width": c.get("ancho", 2), "border-style": c.get("estilo", "solid")}


_BASE = [
    {"selector": "node", "style": {
        "label": "data(label)", "shape": "round-rectangle", "width": 180, "height": 84,
        "text-wrap": "wrap", "text-max-width": 166, "text-valign": "center", "text-halign": "center",
        "font-size": 13, "font-family": "system-ui, sans-serif"}},
    {"selector": "edge", "style": {
        "curve-style": "bezier", "target-arrow-shape": "triangle", "arrow-scale": 1,
        "line-color": "#90a4ae", "target-arrow-color": "#90a4ae", "width": 1.5, "opacity": 0.3}},
    {"selector": ".encabezado", "style": {
        "label": "data(label)", "shape": "rectangle", "background-opacity": 0, "border-width": 0,
        "width": 200, "height": 28, "font-size": 15, "font-weight": "bold", "color": "#455a64",
        "events": "no"}},
]


_COMPACTA = [   # vista de celular: letra más grande (los nodos se acercan en vista.py para que entren en el ancho)
    {"selector": "node", "style": {"width": 170, "height": 112, "text-max-width": 156, "font-size": 16}},
    {"selector": ".encabezado", "style": {"width": 220, "height": 30, "font-size": 17}},
]


def construir_stylesheet(plan: Plan, sit: dict[str, Situacion], seleccion: str | None = None,
                         compacta: bool = False, consecuencias: frozenset[str] | set[str] = frozenset(),
                         hipotesis: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """Estilos según el estado calculado y la materia seleccionada.

    Las flechas están atenuadas; las de la materia seleccionada se resaltan.
    Una flecha roja punteada marca un final que te falta (te frena).
    """
    reglas = list(_BASE) + (_COMPACTA if compacta else [])
    for i, s in sit.items():
        reglas.append({"selector": f'node[id = "{i}"]', "style": _estilo_nodo(s.visible)})

    for y, s in sit.items():
        if s.visible in (Visible.PROMOCIONADA_SIN_VALIDAR, Visible.FINAL_BLOQUEADO):
            for c in s.bloqueada_por:
                reglas.append({"selector": f'edge[source = "{c}"][target = "{y}"]', "style": {
                    "line-color": COLOR_FRENO, "target-arrow-color": COLOR_FRENO,
                    "line-style": "dashed", "opacity": 0.55, "width": 2}})

    # simulación: en violeta lo que cambiaste, en amarillo lo que eso provoca
    for i in consecuencias:
        reglas.append({"selector": f'node[id = "{i}"]', "style": {
            "underlay-color": "#fbc02d", "underlay-opacity": 0.65, "underlay-padding": 9,
            "underlay-shape": "round-rectangle"}})
    for i in hipotesis:
        reglas.append({"selector": f'node[id = "{i}"]', "style": {
            "underlay-color": "#8e24aa", "underlay-opacity": 0.55, "underlay-padding": 9,
            "underlay-shape": "round-rectangle"}})

    if seleccion in plan.materias:
        # indirectas: un resaltado más suave que las directas
        for c in correlativas_indirectas(plan, seleccion):
            reglas.append({"selector": f'node[id = "{c}"]', "style": {
                "underlay-color": COLOR_PREVIA, "underlay-opacity": 0.14, "underlay-padding": 5,
                "underlay-shape": "round-rectangle"}})
        for h in habilitadas_indirectas(plan, seleccion):
            reglas.append({"selector": f'node[id = "{h}"]', "style": {
                "underlay-color": COLOR_HABILITA, "underlay-opacity": 0.14, "underlay-padding": 5,
                "underlay-shape": "round-rectangle"}})
        resaltado = {"opacity": 1, "width": 3.5, "z-index": 10}
        reglas.append({"selector": f'edge[target = "{seleccion}"]', "style": {
            **resaltado, "line-color": COLOR_PREVIA, "target-arrow-color": COLOR_PREVIA}})
        reglas.append({"selector": f'edge[source = "{seleccion}"]', "style": {
            **resaltado, "line-color": COLOR_HABILITA, "target-arrow-color": COLOR_HABILITA}})
        for c in plan.materias[seleccion].correlativas:
            reglas.append({"selector": f'node[id = "{c}"]', "style": {
                "underlay-color": COLOR_PREVIA, "underlay-opacity": 0.3, "underlay-padding": 6,
                "underlay-shape": "round-rectangle"}})
        for h in plan.grafo.successors(seleccion):
            reglas.append({"selector": f'node[id = "{h}"]', "style": {
                "underlay-color": COLOR_HABILITA, "underlay-opacity": 0.3, "underlay-padding": 6,
                "underlay-shape": "round-rectangle"}})
        reglas.append({"selector": f'node[id = "{seleccion}"]', "style": {
            "underlay-color": "#212121", "underlay-opacity": 0.35, "underlay-padding": 8,
            "underlay-shape": "round-rectangle", "border-width": 4}})
    return reglas


# ------------------------------------------------------------------ textos
def explicacion(plan: Plan, sit: dict[str, Situacion], id_: str) -> str:
    s = sit[id_]
    def nombres(ids):
        return ", ".join(f"{plan.nombre(i)} ({i})" for i in ids)
    if s.visible == Visible.BLOQUEADA:
        if s.motivos:
            return " · ".join(s.motivos)
        return f"Para cursarla te falta la cursada de: {nombres(s.bloqueada_por)}."
    if s.visible == Visible.DISPONIBLE:
        return s.motivos[0] if s.motivos else "Ya podés cursarla."
    if s.visible == Visible.CURSANDO:
        return "La estás cursando."
    if s.visible == Visible.FINAL_HABILITADO:
        return "Tenés la cursada aprobada y ya podés rendir el final."
    if s.visible == Visible.FINAL_BLOQUEADO:
        return f"Tenés la cursada, pero para rendir el final te falta el final de: {nombres(s.bloqueada_por)}."
    if s.visible == Visible.PROMOCIONADA_SIN_VALIDAR:
        return f"Promocionada, pero sin validar: te falta el final de {nombres(s.bloqueada_por)}."
    if s.visible == Visible.PROMOCIONADA_VALIDADA:
        return "Promocionada y validada: cuenta como aprobada."
    return "Aprobada."
