"""Pruebas de la interfaz sin navegador: se llama a los callbacks por HTTP (cliente de prueba de Flask)."""
from pathlib import Path

import networkx as nx
import pytest

from mapa_correlativas import Estado, cargar_plan
from mapa_correlativas.interfaz import PREFIJO_BOTON, crear_app
from mapa_correlativas.estado import Visible
from mapa_correlativas.vista import COLORES, elementos, layout

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PLAN = RAIZ / "data" / "plan_cdo_2024.yaml"


@pytest.fixture(scope="module")
def app():
    return crear_app(RUTA_PLAN, RAIZ / "data" / "estado.json")


@pytest.fixture(scope="module")
def plan():
    return cargar_plan(RUTA_PLAN)


def llamar(app, salidas, entradas, estados=(), cambio=None):
    """Simula una llamada de callback. salidas: [(id, prop)], entradas/estados: [(id, prop, valor)]."""
    nombre = "...".join(f"{i}.{p}" for i, p in salidas)
    cuerpo = {
        "output": nombre if len(salidas) == 1 else f"..{nombre}..",
        "outputs": ([{"id": i, "property": p} for i, p in salidas] if len(salidas) > 1
                    else {"id": salidas[0][0], "property": salidas[0][1]}),
        "inputs": [{"id": i, "property": p, "value": v} for i, p, v in entradas],
        "state": [{"id": i, "property": p, "value": v} for i, p, v in estados],
        "changedPropIds": [cambio or f"{entradas[0][0]}.{entradas[0][1]}"],
    }
    return app.server.test_client().post("/_dash-update-component", json=cuerpo)


def click_estado(app, valor, estado, nodo, extra=None):
    entradas = [(f"{PREFIJO_BOTON}{e.value}", "n_clicks", 1 if e.value == valor else 0) for e in Estado]
    entradas += [("subida", "contents", None), ("btn-reiniciar", "n_clicks", None)]
    return llamar(app, [("estado", "data")], entradas,
                  estados=[("estado", "data", estado), ("grafo", "tapNodeData", nodo)],
                  cambio=f"{PREFIJO_BOTON}{valor}.n_clicks")


def test_no_hay_dependencias_circulares(app):
    """Regresión: el desplegable de estado generaba un ciclo entre callbacks."""
    g = nx.DiGraph()
    for clave, cb in app.callback_map.items():
        salidas = clave.strip(".").split("...")
        for entrada in cb["inputs"]:
            for salida in salidas:
                g.add_edge(f'{entrada["id"]}.{entrada["property"]}', salida)
    assert nx.is_directed_acyclic_graph(g), list(nx.simple_cycles(g))


def test_layout_inicial_se_sirve(app):
    assert app.server.test_client().get("/_dash-layout").status_code == 200


def test_stylesheet_resalta_la_seleccion(app):
    r = llamar(app, [("grafo", "stylesheet")],
               [("estado", "data", {"E203": "cursada_aprobada", "E106": "aprobada"}),
                ("grafo", "tapNodeData", {"id": "E206"})])
    assert r.status_code == 200
    selectores = [x["selector"] for x in r.get_json()["response"]["grafo"]["stylesheet"]]
    assert 'edge[target = "E206"]' in selectores
    assert 'edge[source = "E206"]' in selectores


def test_cambiar_estado_con_boton(app):
    r = click_estado(app, "aprobada", {"I101": "aprobada"}, {"id": "X102"})
    assert r.status_code == 200
    assert r.get_json()["response"]["estado"]["data"] == {"I101": "aprobada", "X102": "aprobada"}


def test_volver_a_pendiente_borra_la_entrada(app):
    r = click_estado(app, "pendiente", {"X102": "aprobada"}, {"id": "X102"})
    assert r.get_json()["response"]["estado"]["data"] == {}


def test_mismo_valor_no_actualiza(app):
    assert click_estado(app, "aprobada", {"X102": "aprobada"}, {"id": "X102"}).status_code == 204


def test_ingles_no_admite_cursando(app):
    assert click_estado(app, "cursando", {}, {"id": "O208"}).status_code == 204


def test_click_sin_materia_seleccionada_no_hace_nada(app):
    assert click_estado(app, "aprobada", {}, None).status_code == 204


def test_reiniciar_vacia_el_estado(app):
    entradas = [(f"{PREFIJO_BOTON}{e.value}", "n_clicks", 0) for e in Estado]
    entradas += [("subida", "contents", None), ("btn-reiniciar", "n_clicks", 1)]
    r = llamar(app, [("estado", "data")], entradas,
               estados=[("estado", "data", {"X102": "aprobada"}), ("grafo", "tapNodeData", None)],
               cambio="btn-reiniciar.n_clicks")
    assert r.get_json()["response"]["estado"]["data"] == {}


def test_panel_de_detalle_marca_el_estado_actual(app):
    salidas = ([("detalle-titulo", "children"), ("detalle-situacion", "children"), ("detalle-relaciones", "children")]
               + [(f"{PREFIJO_BOTON}{e.value}", "style") for e in Estado]
               + [(f"{PREFIJO_BOTON}{e.value}", "disabled") for e in Estado])
    r = llamar(app, salidas, [("grafo", "tapNodeData", {"id": "O208"}), ("estado", "data", {"O208": "aprobada"})])
    assert r.status_code == 200
    resp = r.get_json()["response"]
    assert resp[f"{PREFIJO_BOTON}aprobada"]["style"]["background"] == "#263238"   # estado actual resaltado
    assert resp[f"{PREFIJO_BOTON}cursando"]["style"]["display"] == "none"         # Inglés no se "cursa"
    assert resp[f"{PREFIJO_BOTON}aprobada"]["disabled"] is False


def test_resumen_muestra_contador_pps(app):
    r = llamar(app, [("resumen-pps", "children"), ("analisis", "children")],
               [("estado", "data", {"I101": "aprobada", "O208": "aprobada"})])
    assert "Te faltan 11 materias para la PPS" in r.get_data(as_text=True)


@pytest.mark.parametrize("modo", ["grilla", "vertical"])
def test_posiciones_sin_superposicion(plan, modo):
    pos = layout(plan, modo)["positions"]
    assert all(i in pos for i in plan.materias)
    xy = [(p["x"], p["y"]) for p in pos.values()]
    assert len(xy) == len(set(xy))
    assert all(i in {e["data"]["id"] for e in elementos(plan, modo)} for i in pos)


def test_vertical_baja_por_año_y_grilla_avanza_a_la_derecha(plan):
    v, g = layout(plan, "vertical")["positions"], layout(plan, "grilla")["positions"]
    assert v["I101"]["y"] < v["I201"]["y"] < v["I302"]["y"] < v["I405"]["y"]
    assert g["I101"]["x"] < g["I201"]["x"] < g["I302"]["x"] < g["I405"]["x"]


def test_modo_grafo_no_tiene_encabezados(plan):
    assert not any(e["data"]["id"].startswith("encabezado") for e in elementos(plan, "grafo"))


def test_promocionada_validada_es_verde_como_aprobada_con_borde_azul():
    a, p = COLORES[Visible.APROBADA], COLORES[Visible.PROMOCIONADA_VALIDADA]
    assert p["fondo"] == a["fondo"] and p["borde"] != a["borde"] and p["borde"].startswith("#1")
