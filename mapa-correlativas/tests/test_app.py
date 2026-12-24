"""Pruebas de la interfaz sin navegador: se llama a los callbacks por HTTP (cliente de prueba de Flask)."""
from pathlib import Path

import networkx as nx
import pytest

from tests.helpers import SALIDAS_ESTADO, acc, llamar, respuesta
from mapa_correlativas import Estado
from mapa_correlativas.estado import Visible
from mapa_correlativas.interfaz import ANCHO_MOVIL, ASSETS, PREFIJO_BOTON, crear_app, verificar_assets
from mapa_correlativas.vista import ANCHO_COL_COMPACTA, COLORES, elementos, layout

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PLAN = RAIZ / "data" / "plan_cdo_2024.yaml"
SALIDAS_DETALLE = ([("detalle-titulo", "children"), ("detalle-situacion", "children"), ("detalle-relaciones", "children")]
                   + [(f"{PREFIJO_BOTON}{e.value}", "style") for e in Estado]
                   + [(f"{PREFIJO_BOTON}{e.value}", "disabled") for e in Estado])
SALIDAS_SIM = [(i, p) for i, p in (("btn-simular", "children"), ("btn-sim-descartar", "style"), ("btn-sim-confirmar", "style"),
                                   ("sim-ayuda", "children"), ("sim-resultados", "children"), ("sim-caja", "className"),
                                   ("mapa-caja", "className"), ("sim-badge", "children"))]
SIM_ACTIVA = {"activa": True, "hip": {}}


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


# ------------------------------------------------------------------ estilos del grafo
def _estilos(app, estado, nodo=None, modo="grilla", ancho=None, sim=None):
    return respuesta(llamar(app, [("grafo", "stylesheet")],
                            [("estado", "data", estado), ("sim", "data", sim or {"activa": False, "hip": {}}),
                             ("grafo", "tapNodeData", nodo), ("modo", "value", modo)],
                            estados=[("ancho", "data", ancho)]))["grafo"]["stylesheet"]


def test_stylesheet_resalta_la_seleccion(app):
    selectores = [x["selector"] for x in _estilos(app, {"E203": "cursada_aprobada", "E106": "aprobada"}, {"id": "E206"})]
    assert 'edge[target = "E206"]' in selectores
    assert 'edge[source = "E206"]' in selectores


def test_stylesheet_resalta_tambien_las_indirectas(app):
    reglas = _estilos(app, {}, {"id": "X207"})
    suaves = {x["selector"] for x in reglas if x["style"].get("underlay-opacity") == 0.14}
    assert {'node[id = "X102"]', 'node[id = "X105"]'} <= suaves     # Matemática A y B, indirectas de Matemática D
    assert 'node[id = "X204"]' not in suaves                        # la directa tiene su propio resaltado


def test_la_letra_de_la_vista_de_celular_es_mas_grande(app):
    def tamanios(modo, ancho):
        return {x["style"].get("font-size") for x in _estilos(app, {}, None, modo, ancho) if "font-size" in x["style"]}
    assert 16 in tamanios("vertical", 390)
    assert 16 in tamanios("grilla", 390) and 16 in tamanios("grafo", 390)
    assert 16 not in tamanios("vertical", 1400) and 16 not in tamanios("grilla", 1400)


# ------------------------------------------------------------------ cambios de estado
def test_cambiar_estado_con_boton(app):
    r = acc(app, "btn-e-aprobada", estado={"I101": "aprobada"}, nodo={"id": "X102"})
    assert respuesta(r)["estado"]["data"] == {"I101": "aprobada", "X102": "aprobada"}


def test_volver_a_pendiente_borra_la_entrada(app):
    r = acc(app, "btn-e-pendiente", estado={"X102": "aprobada"}, nodo={"id": "X102"})
    assert respuesta(r)["estado"]["data"] == {}


def test_mismo_valor_no_actualiza(app):
    assert acc(app, "btn-e-aprobada", estado={"X102": "aprobada"}, nodo={"id": "X102"}).status_code == 204


def test_ingles_no_admite_cursando(app):
    assert acc(app, "btn-e-cursando", nodo={"id": "O208"}).status_code == 204


def test_click_sin_materia_seleccionada_no_hace_nada(app):
    assert acc(app, "btn-e-aprobada", nodo=None).status_code == 204


def test_reiniciar_vacia_el_estado_y_la_simulacion(app):
    r = respuesta(acc(app, "btn-reiniciar", estado={"X102": "aprobada"}, sim={"activa": True, "hip": {"X204": "aprobada"}}))
    assert r["estado"]["data"] == {} and r["sim"]["data"] == {"activa": False, "hip": {}}


# ------------------------------------------------------------------ panel de detalle
def _detalle(app, nodo, estado, sim=None):
    return respuesta(llamar(app, SALIDAS_DETALLE,
                            [("grafo", "tapNodeData", nodo), ("estado", "data", estado),
                             ("sim", "data", sim or {"activa": False, "hip": {}})]))


def test_panel_de_detalle_marca_el_estado_actual(app):
    resp = _detalle(app, {"id": "O208"}, {"O208": "aprobada"})
    assert resp[f"{PREFIJO_BOTON}aprobada"]["style"]["background"] == "#263238"     # estado actual resaltado
    assert resp[f"{PREFIJO_BOTON}cursando"]["style"]["display"] == "none"           # Inglés no se "cursa"
    assert resp[f"{PREFIJO_BOTON}aprobada"]["disabled"] is False


def test_panel_de_detalle_muestra_las_correlativas_indirectas(app):
    """Matemática D (X207): directa Matemática C; indirectas Matemática A y B."""
    texto = str(_detalle(app, {"id": "X207"}, {})["detalle-relaciones"])
    assert "Correlativas directas" in texto and "Matemática C (X204)" in texto
    assert "Correlativas indirectas" in texto
    assert "Matemática A (X102)" in texto and "Matemática B (X105)" in texto
    assert "Habilita más adelante" in texto


def test_materia_sin_indirectas_no_muestra_esa_seccion(app):
    texto = str(_detalle(app, {"id": "I104"}, {})["detalle-relaciones"])    # solo depende de I101
    assert "Correlativas indirectas" not in texto


# ------------------------------------------------------------------ resumen
def test_resumen_muestra_contador_pps(app):
    r = llamar(app, [("resumen-pps", "children"), ("analisis", "children")],
               [("estado", "data", {"I101": "aprobada", "O208": "aprobada"}), ("sim", "data", {"activa": False, "hip": {}})])
    assert "Te faltan 11 materias para la PPS" in r.get_data(as_text=True)


# ------------------------------------------------------------------ simulador
ESTADO = {"I101": "aprobada", "E103": "aprobada", "X102": "aprobada", "E106": "promocionada", "E203": "cursada_aprobada",
          "E206": "promocionada", "E304": "cursada_aprobada", "O208": "aprobada", "X105": "aprobada"}


def test_activar_y_salir_de_la_simulacion(app):
    assert respuesta(acc(app, "btn-simular"))["sim"]["data"] == {"activa": True, "hip": {}}
    r = respuesta(acc(app, "btn-simular", sim={"activa": True, "hip": {"E203": "aprobada"}}))
    assert r["sim"]["data"] == {"activa": False, "hip": {}}             # salir descarta las hipótesis


def test_en_simulacion_el_cambio_va_a_la_hipotesis_y_no_toca_lo_real(app):
    r = respuesta(acc(app, "btn-e-aprobada", estado=ESTADO, nodo={"id": "E203"}, sim=SIM_ACTIVA))
    assert r["sim"]["data"] == {"activa": True, "hip": {"E203": "aprobada"}}
    assert "estado" not in r                                            # el avance real no cambia


def test_volver_al_valor_real_quita_la_hipotesis(app):
    sim = {"activa": True, "hip": {"E203": "aprobada"}}
    r = respuesta(acc(app, "btn-e-cursada_aprobada", estado=ESTADO, nodo={"id": "E203"}, sim=sim))
    assert r["sim"]["data"] == {"activa": True, "hip": {}}


def test_en_simulacion_repetir_la_misma_hipotesis_no_hace_nada(app):
    sim = {"activa": True, "hip": {"E203": "aprobada"}}
    assert acc(app, "btn-e-aprobada", estado=ESTADO, nodo={"id": "E203"}, sim=sim).status_code == 204


def test_descartar_borra_solo_las_hipotesis(app):
    sim = {"activa": True, "hip": {"E203": "aprobada"}}
    r = respuesta(acc(app, "btn-sim-descartar", estado=ESTADO, sim=sim))
    assert r["sim"]["data"] == {"activa": True, "hip": {}} and "estado" not in r


def test_confirmar_guarda_las_hipotesis_en_el_avance_y_sale(app):
    sim = {"activa": True, "hip": {"E203": "aprobada", "E304": "pendiente"}}
    r = respuesta(acc(app, "btn-sim-confirmar", estado=ESTADO, sim=sim))
    assert r["estado"]["data"]["E203"] == "aprobada" and "E304" not in r["estado"]["data"]
    assert r["sim"]["data"] == {"activa": False, "hip": {}}
    assert "Simulación confirmada" in str(r["aviso-importacion"])


def test_confirmar_o_descartar_sin_simulacion_no_hace_nada(app):
    assert acc(app, "btn-sim-confirmar", estado=ESTADO).status_code == 204
    assert acc(app, "btn-sim-descartar", estado=ESTADO).status_code == 204


def test_panel_del_simulador_inactivo_y_activo(app):
    entradas = lambda sim: [("estado", "data", ESTADO), ("sim", "data", sim)]
    inactivo = respuesta(llamar(app, SALIDAS_SIM, entradas({"activa": False, "hip": {}})))
    assert inactivo["btn-simular"]["children"] == "Simular" and inactivo["btn-sim-confirmar"]["style"]["display"] == "none"
    assert inactivo["mapa-caja"]["className"] == "mc-mapa" and inactivo["sim-badge"]["children"] == ""

    activo = respuesta(llamar(app, SALIDAS_SIM, entradas({"activa": True, "hip": {"E203": "aprobada"}})))
    assert activo["btn-simular"]["children"] == "Salir de la simulación"
    assert "mc-simulando" in activo["mapa-caja"]["className"] and "SIMULACIÓN" in activo["sim-badge"]["children"]
    texto = str(activo["sim-resultados"])
    assert "Se validarían" in texto and "Procesos de Negocio (E206)" in texto      # E206 pasaría a validarse
    assert "Podrías rendir el final de" in texto and "Gestión de Personas y Equipos (E304)" in texto
    assert "PPS: 6/13 → 8/13" in texto


def test_panel_del_simulador_sin_cambios_invita_a_probar(app):
    activo = respuesta(llamar(app, SALIDAS_SIM, [("estado", "data", ESTADO), ("sim", "data", SIM_ACTIVA)]))
    assert "Todavía no cambiaste nada" in str(activo["sim-resultados"])


def test_en_simulacion_el_mapa_marca_lo_que_cambio_y_lo_que_provoca(app):
    reglas = _estilos(app, ESTADO, sim={"activa": True, "hip": {"E203": "aprobada"}})
    violeta = {x["selector"] for x in reglas if x["style"].get("underlay-color") == "#8e24aa"}
    amarillo = {x["selector"] for x in reglas if x["style"].get("underlay-color") == "#fbc02d"}
    assert violeta == {'node[id = "E203"]'}                       # lo que cambiaste
    assert 'node[id = "E206"]' in amarillo and 'node[id = "E203"]' not in amarillo
    sin_sim = _estilos(app, ESTADO)
    assert not any(x["style"].get("underlay-color") in ("#8e24aa", "#fbc02d") for x in sin_sim)


def test_en_simulacion_el_detalle_y_el_resumen_usan_el_estado_simulado(app):
    sim = {"activa": True, "hip": {"E203": "aprobada"}}
    detalle = _detalle(app, {"id": "E206"}, ESTADO, sim)
    assert "En la simulación" in str(detalle["detalle-situacion"]) and "validada" in str(detalle["detalle-situacion"])
    real = _detalle(app, {"id": "E206"}, ESTADO)
    assert "sin validar" in str(real["detalle-situacion"])
    r = llamar(app, [("resumen-pps", "children"), ("analisis", "children")], [("estado", "data", ESTADO), ("sim", "data", sim)])
    assert "(simulación)" in str(respuesta(r)["resumen-pps"])


# ------------------------------------------------------------------ página, assets y vistas
def test_la_pagina_carga_viewport_css_y_js(app):
    cliente = app.server.test_client()
    html = cliente.get("/").get_data(as_text=True)
    assert html.count('name="viewport"') == 1
    assert "/assets/estilos.css" in html and "/assets/navegacion.js" in html
    css = cliente.get("/assets/estilos.css").get_data(as_text=True)
    js = cliente.get("/assets/navegacion.js").get_data(as_text=True)
    assert ".mc-lateral" in css and "FACTOR_ALEJAR" in js


def test_el_ancho_de_celular_coincide_en_python_css_y_js():
    assert f"max-width: {ANCHO_MOVIL}px" in (ASSETS / "estilos.css").read_text(encoding="utf-8")
    assert f"ANCHO_MOVIL = {ANCHO_MOVIL};" in (ASSETS / "navegacion.js").read_text(encoding="utf-8")


def test_si_faltan_los_assets_falla_al_arrancar_con_mensaje_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="navegacion.js"):
        verificar_assets(tmp_path)
    (tmp_path / "estilos.css").write_text("x")
    with pytest.raises(FileNotFoundError, match="navegacion.js"):
        verificar_assets(tmp_path)
    (tmp_path / "navegacion.js").write_text("x")
    verificar_assets(tmp_path)                       # ahora no falla


def _buscar(nodo, id_):
    """Busca un componente por id en el árbol de _dash-layout."""
    if isinstance(nodo, dict):
        if nodo.get("props", {}).get("id") == id_:
            return nodo["props"]
        for v in nodo.values():
            r = _buscar(v, id_)
            if r:
                return r
    elif isinstance(nodo, list):
        for v in nodo:
            r = _buscar(v, id_)
            if r:
                return r
    return None


def test_las_pestanas_no_se_apilan_en_celular(app):
    props = _buscar(app.server.test_client().get("/_dash-layout").get_json(), "modo")
    assert props["mobile_breakpoint"] == 0 and len(props["children"]) == 3      # Cuadrícula, Vertical, Grafo


def test_estado_inicial_vacio_en_el_despliegue_publico(monkeypatch):
    monkeypatch.setenv("MAPA_ESTADO_INICIAL", "vacio")
    guardado = _buscar(crear_app().server.test_client().get("/_dash-layout").get_json(), "estado")
    assert guardado["data"] == {}


def test_estado_inicial_de_ejemplo(monkeypatch):
    monkeypatch.setenv("MAPA_ESTADO_INICIAL", "ejemplo")
    guardado = _buscar(crear_app().server.test_client().get("/_dash-layout").get_json(), "estado")
    assert guardado["data"]["I101"] == "aprobada"


def test_si_falta_el_archivo_de_avance_falla_con_mensaje_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="copiá el proyecto completo"):
        crear_app(RUTA_PLAN, tmp_path / "no_existe.json")


def test_boton_centrar_se_habilita_con_una_materia_seleccionada(app):
    for nodo, esperado in (({"id": "I306"}, False), (None, True)):
        r = llamar(app, [("btn-centrar", "disabled")], [("grafo", "tapNodeData", nodo)])
        assert respuesta(r)["btn-centrar"]["disabled"] is esperado


@pytest.mark.parametrize("ancho, modo, compacta", [(390, "vertical", True), (1400, "vertical", False),
                                                    (390, "grilla", False), (390, "grafo", False)])
def test_la_vista_compacta_solo_en_celular_y_vertical(app, ancho, modo, compacta):
    r = llamar(app, [("grafo", "elements"), ("grafo", "layout")], [("modo", "value", modo)], estados=[("ancho", "data", ancho)])
    lay = respuesta(r)["grafo"]["layout"]
    assert lay.get("fitAncho", False) is compacta
    assert (lay["name"] == "dagre") is (modo == "grafo")


@pytest.mark.parametrize("modo", ["grilla", "vertical"])
def test_posiciones_sin_superposicion(plan, modo):
    pos = layout(plan, modo)["positions"]
    assert all(i in pos for i in plan.materias)
    xy = [(p["x"], p["y"]) for p in pos.values()]
    assert len(xy) == len(set(xy))
    assert all(i in {e["data"]["id"] for e in elementos(plan, modo)} for i in pos)


def test_vertical_baja_por_anio_y_grilla_avanza_a_la_derecha(plan):
    v, g = layout(plan, "vertical")["positions"], layout(plan, "grilla")["positions"]
    assert v["I101"]["y"] < v["I201"]["y"] < v["I302"]["y"] < v["I405"]["y"]
    assert g["I101"]["x"] < g["I201"]["x"] < g["I302"]["x"] < g["I405"]["x"]


def test_modo_grafo_no_tiene_encabezados(plan):
    assert not any(e["data"]["id"].startswith("encabezado") for e in elementos(plan, "grafo"))


def test_promocionada_validada_es_verde_como_aprobada_con_borde_azul():
    a, p = COLORES[Visible.APROBADA], COLORES[Visible.PROMOCIONADA_VALIDADA]
    assert p["fondo"] == a["fondo"] and p["borde"] != a["borde"] and p["borde"].startswith("#1")


def test_vista_compacta_es_angosta_y_sin_superposicion(plan):
    pos = layout(plan, "vertical", compacta=True)["positions"]
    assert all(i in pos for i in plan.materias)
    assert max(p["x"] for p in pos.values()) <= ANCHO_COL_COMPACTA   # a lo sumo 2 materias por fila
    xy = [(p["x"], p["y"]) for p in pos.values()]
    assert len(xy) == len(set(xy))
    assert pos["I101"]["y"] < pos["I201"]["y"] < pos["I302"]["y"] < pos["I405"]["y"]
    nodos = [p for i, p in pos.items() if not i.startswith("encabezado")]      # nodos de 170 x 112: no se pisan
    for a in nodos:
        for b in nodos:
            if a is not b:
                assert abs(a["x"] - b["x"]) >= 170 or abs(a["y"] - b["y"]) >= 112
