"""Interfaz web: Dash + Cytoscape. Toda la lógica vive en el core; acá solo se dibuja."""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import dash_cytoscape as cyto
from dash import ClientsideFunction, Dash, Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

from . import Estado, cargar_estado, cargar_plan, evaluar
from .analisis import (camino_critico, correlativas_indirectas, cuellos_de_botella,
                       disponibles, finales_que_destraban, habilitadas_indirectas, ordenar)
from .estado import Visible, progreso_pps
from .importador import Resultado, importar_pdf
from .rutas import RUTA_PLAN, ruta_estado_por_defecto
from .simulador import Comparacion, comparar
from .vista import (COLOR_FRENO, COLOR_HABILITA, COLOR_PREVIA, COLORES,
                    ETIQUETA, construir_stylesheet, elementos, explicacion,
                    layout)

NOMBRE_ESTADO = {
    Estado.PENDIENTE: "Pendiente",
    Estado.CURSANDO: "Cursando",
    Estado.CURSADA_APROBADA: "Cursada aprobada",
    Estado.PROMOCIONADA: "Promocionada",
    Estado.APROBADA: "Aprobada (final)",
}
PREFIJO_BOTON = "btn-e-"
cyto.load_extra_layouts()      # sin esto la vista «Grafo» (dagre) no existe en el navegador

ANCHO_MOVIL = 820   # px. Debe coincidir con el @media de assets/estilos.css y con assets/navegacion.js
ASSETS = Path(__file__).resolve().parent / "assets"
ARCHIVOS_ASSETS = ("estilos.css", "navegacion.js")


def verificar_assets(carpeta: Path = ASSETS) -> None:
    """Falla al arrancar, con un mensaje claro, si falta el CSS o el JavaScript de la interfaz."""
    faltan = [a for a in ARCHIVOS_ASSETS if not (carpeta / a).is_file()]
    if faltan:
        raise FileNotFoundError(
            f"Faltan archivos de la interfaz en {carpeta}: {', '.join(faltan)}. "
            "Copiá el proyecto completo (incluida la carpeta mapa_correlativas/assets) o actualizalo con git.")


# ---------------------------------------------------------------- estilos de la página
CAJA = {"background": "#fff", "border": "1px solid #dde3e8", "borderRadius": "8px",
        "padding": "14px", "marginBottom": "12px"}
BOTON = {"padding": "7px 12px", "border": "1px solid #90a4ae", "borderRadius": "6px",
         "background": "#fff", "cursor": "pointer", "fontSize": "14px"}
OCULTO = {**BOTON, "display": "none"}
GRIS = "#546e7a"


def _punto(visible: Visible) -> html.Span:
    c = COLORES[visible]
    return html.Span(style={"display": "inline-block", "width": "14px", "height": "14px",
                            "borderRadius": "3px", "background": c["fondo"],
                            "border": f"{min(c.get('ancho', 2), 3)}px {c.get('estilo', 'solid')} {c['borde']}",
                            "marginRight": "7px", "verticalAlign": "middle"})


def _validos(tipo: str) -> list[Estado]:
    """Estados que tiene sentido cargar según el tipo de materia."""
    if tipo == "idioma":
        return [Estado.PENDIENTE, Estado.APROBADA]
    if tipo == "pps":
        return [Estado.PENDIENTE, Estado.CURSANDO, Estado.APROBADA]
    return list(Estado)


def _estilo_boton(e: Estado, actual: Estado | None, permitido: bool) -> dict:
    base = {**BOTON, "margin": "0 6px 6px 0"}
    if not permitido:
        return {**base, "display": "none"}
    if e == actual:
        return {**base, "background": "#263238", "color": "#fff", "borderColor": "#263238", "fontWeight": 600}
    return base


def _plural(n: int, s: str, p: str) -> str:
    return f"{n} {s if n == 1 else p}"


def _sim_vacia() -> dict:
    return {"activa": False, "hip": {}}


def _caja_aviso(titulo: str, lineas: list[str], color: str) -> html.Div:
    return html.Div(style={**CAJA, "borderLeft": f"5px solid {color}", "fontSize": "14px"}, children=[
        html.B(titulo),
        *[html.Div(l, style={"margin": "4px 0 0 4px", "color": GRIS}) for l in lineas]])


def _resumen_importacion(r: Resultado) -> html.Div:
    cuenta = {e: sum(1 for v in r.estado.values() if v == e) for e in Estado}
    partes = [f"{n} {NOMBRE_ESTADO[e].lower()}" for e, n in cuenta.items() if n]
    lineas = ["Las materias que el PDF muestra sin estado conservan lo que ya tenías cargado."]
    lineas += r.avisos
    titulo = f"PDF importado: {len(r.estado)} materias con estado ({', '.join(partes)})."
    return _caja_aviso(titulo, lineas, "#f9a825" if r.avisos else "#2e7d32")


# ---------------------------------------------------------------- app
def crear_app(ruta_plan: Path = RUTA_PLAN, ruta_estado: Path | None = None) -> Dash:
    verificar_assets()
    plan = cargar_plan(ruta_plan)
    if ruta_estado is None:
        ruta_estado = ruta_estado_por_defecto()      # puede seguir siendo None: arranca vacía
    if ruta_estado is not None and not Path(ruta_estado).is_file():
        raise FileNotFoundError(
            f"No encuentro el archivo de avance {ruta_estado}. Si es data/estado_ejemplo.json, "
            "copiá el proyecto completo (o actualizalo con git).")
    inicial = {k: v.value for k, v in cargar_estado(ruta_estado).items()} if ruta_estado is not None else {}

    def a_estados(crudo) -> dict[str, Estado]:
        """Convierte lo guardado en el navegador en Estados válidos (ignora basura)."""
        resultado = {}
        for k, v in (crudo or {}).items():
            if k in plan.materias:
                try:
                    resultado[k] = Estado(v)
                except ValueError:
                    pass
        return resultado

    def efectivo(crudo, sim) -> dict[str, Estado]:
        """Tu avance real y, si la simulación está activa, con las hipótesis encima."""
        real = a_estados(crudo)
        if (sim or {}).get("activa"):
            real = {**real, **a_estados(sim.get("hip"))}
        return real

    app = Dash(__name__, title="Mapa de correlativas", assets_folder=str(ASSETS),
               meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}])

    # ------------------------------------------------------------ layout
    leyenda = [html.Div([_punto(v), ETIQUETA[v]], style={"fontSize": "14px", "margin": "4px 0"})
               for v in Visible]
    leyenda += [
        html.Div([html.Span("━ ", style={"color": COLOR_PREVIA}), "Flecha azul: lo que necesita la materia elegida"],
                 style={"fontSize": "14px", "marginTop": "8px"}),
        html.Div([html.Span("━ ", style={"color": COLOR_HABILITA}), "Flecha naranja: lo que habilita"],
                 style={"fontSize": "14px"}),
        html.Div([html.Span("╍ ", style={"color": COLOR_FRENO}), "Flecha roja punteada: te falta ese final"],
                 style={"fontSize": "14px"}),
        html.Div("Resplandor azul/naranja suave: correlativas indirectas de la materia elegida.",
                 style={"fontSize": "14px", "marginTop": "6px"}),
        html.Div("En la simulación: resplandor violeta = lo que cambiaste; amarillo = lo que eso provoca.",
                 style={"fontSize": "14px"}),
    ]
    estilo_tab = {"padding": "7px", "fontSize": "14px"}
    estilo_tab_sel = {**estilo_tab, "fontWeight": 600, "borderTop": "3px solid #1565c0"}

    app.layout = html.Div(className="mc-pagina", children=[
        dcc.Store(id="estado", storage_type="local", data=inicial),
        dcc.Store(id="sim", data=_sim_vacia()),        # simulación: se pierde al recargar, a propósito
        dcc.Store(id="ancho", data=None),              # ancho de pantalla al abrir (lo llena el navegador)
        dcc.Download(id="descarga"),
        html.Div(id="js-inicio", children="x", hidden=True),
        html.Div(id="js-ajustar", hidden=True),
        html.Div(id="js-centrar", hidden=True),
        html.Div(id="js-detalle", hidden=True),

        html.Div(className="mc-cabecera", children=[
            html.H2([
                html.Span(f"Mapa de correlativas · {plan.carrera}", className="mc-titulo-largo"),
                # celular: título corto con las iniciales de la carrera
                html.Span("Correlativas · " + "".join(p[0] for p in plan.carrera.split() if p[0].isupper()),
                          className="mc-titulo-corto"),
            ]),
            dcc.Tabs(id="modo", value="grilla", parent_className="mc-tabs", mobile_breakpoint=0, children=[
                dcc.Tab(label="Cuadrícula", value="grilla", style=estilo_tab, selected_style=estilo_tab_sel),
                dcc.Tab(label="Vertical", value="vertical", style=estilo_tab, selected_style=estilo_tab_sel),
                dcc.Tab(label="Grafo", value="grafo", style=estilo_tab, selected_style=estilo_tab_sel),
            ]),
            html.Button("Mi avance ▾", id="btn-menu", className="mc-menu", title="Mi avance"),
            html.Div(className="mc-acciones", children=[
                html.Button("Descargar mi avance", id="btn-descargar", style=BOTON),
                dcc.Upload(id="subida-pdf", children=html.Button(
                    "Importar PDF del SIU Guaraní", style=BOTON,
                    title="El PDF se procesa en memoria, no se guarda y no se lee tu nombre ni tu legajo."),
                    multiple=False, accept=".pdf", max_size=5_000_000),
                dcc.Upload(id="subida-json", children=html.Button("Cargar avance (JSON)", style=BOTON),
                           multiple=False, accept=".json"),
                html.Button("Reiniciar (todo pendiente)", id="btn-reiniciar", style=BOTON),
            ]),
        ]),

        html.Div(id="aviso-importacion"),

        html.Div(className="mc-principal", children=[
            html.Div(id="mapa-caja", className="mc-mapa", children=[
                html.Div(className="mc-controles", children=[
                    html.Button("Ajustar a pantalla", id="btn-ajustar", n_clicks=0, style=BOTON, title="Ajustar a pantalla"),
                    html.Button("Centrar en la materia", id="btn-centrar", n_clicks=0, disabled=True, style=BOTON,
                                title="Centrar en la materia"),
                    html.Button("⛶", id="btn-completo", className="mc-solo-celular", style=BOTON,
                                title="Pantalla completa"),
                    html.Button("?", id="btn-leyenda", className="mc-solo-celular", style=BOTON,
                                title="Qué significa cada color"),
                ]),
                html.Div(id="sim-badge", className="mc-badge"),
                cyto.Cytoscape(
                    id="grafo", elements=elementos(plan, "grilla"), layout=layout(plan, "grilla"),
                    stylesheet=construir_stylesheet(plan, evaluar(plan, a_estados(inicial))),
                    style={"width": "100%", "height": "100%"},
                    minZoom=0.05, maxZoom=2.5, boxSelectionEnabled=False, responsive=True),
            ]),

            html.Div(className="mc-lateral", children=[
                html.Div(id="sim-caja", className="mc-caja mc-sim", children=[
                    html.Div([html.B("Simulador «qué pasa si…»")], style={"fontSize": "16px"}),
                    html.Div(id="sim-ayuda", style={"fontSize": "14px", "color": GRIS, "margin": "4px 0 8px"}),
                    html.Div([
                        html.Button("Simular", id="btn-simular", n_clicks=0, style={**BOTON, "margin": "0 6px 6px 0"}),
                        html.Button("Descartar cambios", id="btn-sim-descartar", n_clicks=0, style=OCULTO),
                        html.Button("Confirmar y guardar", id="btn-sim-confirmar", n_clicks=0, style=OCULTO),
                    ]),
                    html.Div(id="sim-resultados"),
                ]),
                html.Div(id="resumen-pps", className="mc-caja"),
                html.Div(id="detalle-caja", className="mc-caja mc-detalle", children=[
                    html.Button("Cerrar", id="btn-cerrar", className="mc-cerrar"),
                    html.H3(id="detalle-titulo", style={"margin": "0 0 8px", "fontSize": "18px"}),
                    html.Div(id="detalle-situacion", style={"fontSize": "14px", "marginBottom": "10px"}),
                    html.Div("Cambiar estado:", style={"fontSize": "14px", "color": GRIS, "marginBottom": "6px"}),
                    html.Div([html.Button(NOMBRE_ESTADO[e], id=f"{PREFIJO_BOTON}{e.value}", n_clicks=0,
                                          disabled=True, style=BOTON) for e in Estado]),
                    html.Div(id="detalle-relaciones", style={"marginTop": "10px"}),
                ]),
                html.Div(id="analisis", className="mc-caja"),
                html.Details(id="leyenda", className="mc-caja mc-leyenda", children=[
                    html.Summary("Leyenda", style={"cursor": "pointer", "fontSize": "15px"}), *leyenda]),
            ]),
        ]),
    ])

    # ------------------------------------------------------------ callbacks
    @app.callback(Output("grafo", "elements"), Output("grafo", "layout"), Input("modo", "value"),
                  Input("ancho", "data"), prevent_initial_call=True)
    def cambiar_modo(modo, ancho):
        compacta = bool(ancho) and ancho <= ANCHO_MOVIL      # celular: las tres vistas cambian
        if ctx.triggered_id == "ancho" and not compacta:
            raise PreventUpdate
        return elementos(plan, modo, compacta), layout(plan, modo, compacta)

    # Código del navegador (assets/navegacion.js): zoom mínimo, botones del mapa y ajustes para celular.
    app.clientside_callback(ClientsideFunction("mc", "ancho"), Output("ancho", "data"), Input("js-inicio", "children"))
    app.clientside_callback(ClientsideFunction("mc", "ajustar"), Output("js-ajustar", "children"),
                            Input("grafo", "layout"), Input("btn-ajustar", "n_clicks"))
    app.clientside_callback(ClientsideFunction("mc", "centrar"), Output("js-centrar", "children"),
                            Input("btn-centrar", "n_clicks"), State("grafo", "tapNodeData"), prevent_initial_call=True)
    app.clientside_callback(ClientsideFunction("mc", "verDetalle"), Output("js-detalle", "children"),
                            Input("grafo", "tapNodeData"), prevent_initial_call=True)

    @app.callback(Output("btn-centrar", "disabled"), Input("grafo", "tapNodeData"))
    def habilitar_centrar(nodo):
        return (nodo or {}).get("id") not in plan.materias

    @app.callback(Output("grafo", "stylesheet"), Input("estado", "data"), Input("sim", "data"),
                  Input("grafo", "tapNodeData"), Input("modo", "value"), Input("ancho", "data"))
    def estilos(crudo, sim, nodo, modo, ancho):
        real = a_estados(crudo)
        simulando = bool((sim or {}).get("activa"))
        hip = a_estados((sim or {}).get("hip")) if simulando else {}
        comp = comparar(plan, real, hip)
        sit = evaluar(plan, {**real, **hip})
        compacta = bool(ancho) and ancho <= ANCHO_MOVIL
        return construir_stylesheet(
            plan, sit, (nodo or {}).get("id"), compacta,
            consecuencias=comp.cambian - set(comp.hipotesis) if simulando else frozenset(),
            hipotesis=set(comp.hipotesis))

    @app.callback(
        Output("detalle-titulo", "children"), Output("detalle-situacion", "children"),
        Output("detalle-relaciones", "children"),
        *[Output(f"{PREFIJO_BOTON}{e.value}", "style") for e in Estado],
        *[Output(f"{PREFIJO_BOTON}{e.value}", "disabled") for e in Estado],
        Input("grafo", "tapNodeData"), Input("estado", "data"), Input("sim", "data"))
    def detalle(nodo, crudo, sim):
        id_ = (nodo or {}).get("id")
        if id_ not in plan.materias:
            estilos_b = [_estilo_boton(e, None, True) for e in Estado]
            return ("Seleccioná una materia",
                    "Hacé click en una materia del mapa para ver sus correlativas y cambiar su estado.",
                    [], *estilos_b, *[True] * len(Estado))
        estado = efectivo(crudo, sim)
        sit = evaluar(plan, estado)
        m = plan.materias[id_]

        def lista(titulo, ids, nota=None, ocultar_vacia=False):
            if not ids and ocultar_vacia:
                return None
            cabecera: list[Any] = [html.B(titulo, style={"fontSize": "15px"})]
            if nota:
                cabecera.append(html.Div(nota, style={"fontSize": "13px", "color": "#78909c"}))
            if not ids:
                return html.Div([*cabecera, html.Div("—", style={"fontSize": "14px"})], style={"marginBottom": "10px"})
            return html.Div([*cabecera, *[
                html.Div([_punto(sit[i].visible), f"{plan.nombre(i)} ({i})",
                          html.Span(f" · {ETIQUETA[sit[i].visible]}", style={"color": "#78909c"})],
                         style={"fontSize": "14px", "margin": "4px 0"}) for i in ids]],
                style={"marginBottom": "10px"})

        relaciones = [x for x in (
            lista("Correlativas directas", ordenar(plan, m.correlativas), "Hace falta su cursada aprobada para cursarla."),
            lista("Correlativas indirectas", correlativas_indirectas(plan, id_),
                  "También hacen falta sus finales para validarla o rendir su final.", ocultar_vacia=True),
            lista("Habilita directamente", ordenar(plan, plan.grafo.successors(id_))),
            lista("Habilita más adelante (indirectas)", habilitadas_indirectas(plan, id_), ocultar_vacia=True),
        ) if x is not None]

        titulo = [_punto(sit[id_].visible), f"{m.nombre} ({m.id})"]
        prefijo = "En la simulación: " if (sim or {}).get("activa") else ""
        situacion = [html.B(prefijo + ETIQUETA[sit[id_].visible] + ". "), explicacion(plan, sit, id_)]
        actual = estado.get(id_, Estado.PENDIENTE)
        permitidos = _validos(m.tipo)
        estilos_b = [_estilo_boton(e, actual, e in permitidos) for e in Estado]
        return titulo, situacion, relaciones, *estilos_b, *[False] * len(Estado)

    @app.callback(
        Output("estado", "data"), Output("aviso-importacion", "children"), Output("sim", "data"),
        *[Input(f"{PREFIJO_BOTON}{e.value}", "n_clicks") for e in Estado],
        Input("subida-json", "contents"), Input("subida-pdf", "contents"), Input("btn-reiniciar", "n_clicks"),
        Input("btn-simular", "n_clicks"), Input("btn-sim-descartar", "n_clicks"), Input("btn-sim-confirmar", "n_clicks"),
        State("estado", "data"), State("grafo", "tapNodeData"), State("sim", "data"),
        prevent_initial_call=True)
    def actualizar_estado(*args):
        n = len(Estado)
        contenido_json, contenido_pdf = args[n], args[n + 1]
        crudo, nodo, sim = args[n + 6], args[n + 7], args[n + 8]
        actual = {k: v.value for k, v in a_estados(crudo).items()}
        simulando = bool((sim or {}).get("activa"))
        hip = {k: v.value for k, v in a_estados((sim or {}).get("hip")).items()}
        quien = ctx.triggered_id

        # --- cambiar el estado de la materia elegida (real, o hipotético si se está simulando)
        if isinstance(quien, str) and quien.startswith(PREFIJO_BOTON):
            valor = quien[len(PREFIJO_BOTON):]
            id_ = (nodo or {}).get("id")
            if id_ not in plan.materias:
                raise PreventUpdate
            if valor not in [e.value for e in _validos(plan.materias[id_].tipo)]:
                raise PreventUpdate
            real_val = actual.get(id_, "pendiente")
            if simulando:
                if hip.get(id_, real_val) == valor:
                    raise PreventUpdate
                if valor == real_val:
                    hip.pop(id_, None)               # volver al valor real = quitar la hipótesis
                else:
                    hip[id_] = valor
                return no_update, no_update, {"activa": True, "hip": hip}
            if real_val == valor:
                raise PreventUpdate
            if valor == "pendiente":
                actual.pop(id_, None)
            else:
                actual[id_] = valor
            return actual, no_update, no_update

        # --- simulador
        if quien == "btn-simular":
            return no_update, no_update, {"activa": not simulando, "hip": {}}
        if quien == "btn-sim-descartar":
            if not simulando or not hip:
                raise PreventUpdate
            return no_update, no_update, {"activa": True, "hip": {}}
        if quien == "btn-sim-confirmar":
            if not simulando:
                raise PreventUpdate
            for k, v in hip.items():
                if v == "pendiente":
                    actual.pop(k, None)
                else:
                    actual[k] = v
            aviso = (_caja_aviso(f"Simulación confirmada: {_plural(len(hip), 'cambio guardado', 'cambios guardados')} en tu avance.",
                                 [], "#2e7d32") if hip else "")
            return actual, aviso, _sim_vacia()

        # --- cargas de archivos y reinicio
        if quien == "subida-json" and contenido_json:
            try:
                datos = json.loads(base64.b64decode(contenido_json.split(",", 1)[1]).decode("utf-8"))
                nuevo = {k: v.value for k, v in a_estados(datos["materias"]).items()}
            except (ValueError, KeyError, IndexError, TypeError):
                return no_update, _caja_aviso("No pude leer ese archivo.", ["Tiene que ser un JSON descargado con «Descargar mi avance»."], "#c62828"), no_update
            return nuevo, _caja_aviso(f"Avance cargado: {len(nuevo)} materias con estado.", [], "#2e7d32"), no_update
        if quien == "subida-pdf" and contenido_pdf:
            try:
                bruto = base64.b64decode(contenido_pdf.split(",", 1)[1])
                resultado = importar_pdf(bruto, plan)
            except (ValueError, IndexError) as e:      # ImportacionInvalida es un ValueError
                return no_update, _caja_aviso("No se pudo importar el PDF.", [str(e)], "#c62828"), no_update
            fusion = {**actual, **{k: v.value for k, v in resultado.estado.items()}}
            return fusion, _resumen_importacion(resultado), no_update
        if quien == "btn-reiniciar":
            return {}, "", _sim_vacia()
        raise PreventUpdate

    def _resultados(comp: Comparacion) -> list:
        n = plan.nombre

        def bloque(titulo, ids):
            if not ids:
                return None
            return html.Div([html.B(titulo, style={"fontSize": "14px"}), *[
                html.Div(f"{n(i)} ({i})", style={"fontSize": "14px", "margin": "2px 0 2px 12px"}) for i in ids]],
                style={"margin": "8px 0"})

        pa, pd = comp.pps_antes, comp.pps_despues
        if pd["cumple"] and not pa["cumple"]:
            pps = "PPS: ¡cumplirías el requisito!"
        elif pd["cumple"]:
            pps = "PPS: cumplís el requisito"
        else:
            pps = f"PPS: {pa['aprobadas']}/{pa['requeridas']} → {pd['aprobadas']}/{pd['requeridas']} (te faltarían {pd['faltan']})"
        indicadores = [pps,
                       f"Avance: {comp.aprobadas[0]} → {comp.aprobadas[1]} de {len(plan.materias)} aprobados",
                       f"Camino crítico: {comp.camino[0]} → {comp.camino[1]} cuatrimestres"]
        if not comp.hipotesis:
            return [html.Div("Todavía no cambiaste nada. Elegí una materia en el mapa y probá otro estado.",
                             style={"fontSize": "14px", "margin": "8px 0"})]
        return [x for x in (
            bloque("Podrías cursar", comp.se_habilitan),
            bloque("Se validarían (pasan a contar como aprobadas)", comp.se_validan),
            bloque("Podrías rendir el final de", comp.finales_nuevos),
            bloque("Dejarían de estar disponibles o validadas", comp.retrocesos),
        ) if x is not None] + [html.Div([html.Div(t, style={"fontSize": "14px", "margin": "2px 0"}) for t in indicadores],
                                         style={"borderTop": "1px solid #dde3e8", "paddingTop": "8px", "marginTop": "8px"})]

    @app.callback(
        Output("btn-simular", "children"), Output("btn-sim-descartar", "style"), Output("btn-sim-confirmar", "style"),
        Output("sim-ayuda", "children"), Output("sim-resultados", "children"),
        Output("sim-caja", "className"), Output("mapa-caja", "className"), Output("sim-badge", "children"),
        Input("estado", "data"), Input("sim", "data"))
    def panel_simulacion(crudo, sim):
        if not (sim or {}).get("activa"):
            return ("Simular", OCULTO, OCULTO,
                    "Probá cambios sin guardarlos y mirá qué se habilita, qué se valida y cuánto sube el contador de la PPS.",
                    [], "mc-caja mc-sim", "mc-mapa", "")
        real = a_estados(crudo)
        hip = a_estados(sim.get("hip"))
        comp = comparar(plan, real, hip)
        simulado = {**real, **hip}
        cambios = [html.Div(f"{plan.nombre(i)} ({i}): {NOMBRE_ESTADO[real.get(i, Estado.PENDIENTE)]} → {NOMBRE_ESTADO[simulado[i]]}",
                            style={"fontSize": "14px", "margin": "2px 0 2px 12px"}) for i in comp.hipotesis]
        resultados = ([html.B("Tus cambios de prueba", style={"fontSize": "14px"}), *cambios] if cambios else []) + _resultados(comp)
        return ("Salir de la simulación", {**BOTON, "margin": "0 6px 6px 0"}, {**BOTON, "margin": "0 6px 6px 0", "fontWeight": 600},
                "Modo simulación: elegí una materia y cambiale el estado. Nada se guarda hasta que confirmes.",
                resultados, "mc-caja mc-sim mc-sim-activa", "mc-mapa mc-simulando", "SIMULACIÓN · no se guarda")

    @app.callback(Output("descarga", "data"), Input("btn-descargar", "n_clicks"),
                  State("estado", "data"), prevent_initial_call=True)
    def descargar(_n, crudo):
        datos = {"materias": {k: v.value for k, v in sorted(a_estados(crudo).items())}}
        return dcc.send_string(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", "mi_avance.json")

    @app.callback(Output("resumen-pps", "children"), Output("analisis", "children"),
                  Input("estado", "data"), Input("sim", "data"))
    def resumen(crudo, sim):
        sit = evaluar(plan, efectivo(crudo, sim))
        p = progreso_pps(plan, sit)
        n = plan.nombre
        etiqueta_sim = " (simulación)" if (sim or {}).get("activa") else ""

        # --- contador de la PPS
        pct = 100 if not p["requeridas"] else min(100, round(100 * p["aprobadas"] / p["requeridas"]))
        mensajes: list[Any] = []
        if p["cumple"]:
            mensajes = [html.B("Cumple requisito para la PPS", style={"color": "#2e7d32", "fontSize": "16px"})]
        else:
            if p["faltan"]:
                mensajes.append(html.B(f"Te faltan {_plural(p['faltan'], 'materia', 'materias')} para la PPS",
                                       style={"fontSize": "16px"}))
            for i in p["requisitos_pendientes"]:
                mensajes.append(html.Div(f"Falta aprobar: {n(i)}", style={"fontSize": "14px", "color": "#c62828"}))
        total_aprobadas = sum(1 for s in sit.values() if s.cuenta_aprobada)
        tarjeta = [
            html.Div(f"PPS{etiqueta_sim}: {p['aprobadas']}/{p['requeridas']} materias aprobadas", style={"fontSize": "14px", "color": GRIS}),
            html.Div(html.Div(style={"width": f"{pct}%", "height": "100%", "background": "#2e7d32",
                                     "borderRadius": "4px"}),
                     style={"height": "8px", "background": "#e0e6ea", "borderRadius": "4px", "margin": "4px 0 8px"}),
            *mensajes,
            html.Div(f"Avance total{etiqueta_sim}: {total_aprobadas} de {len(plan.materias)} espacios aprobados",
                     style={"fontSize": "14px", "color": GRIS, "marginTop": "8px"}),
        ]

        # --- análisis
        def seccion(titulo, hijos, abierta=False):
            return html.Details([html.Summary(titulo, style={"cursor": "pointer", "fontWeight": 600, "fontSize": "15px"}), *hijos],
                                open=abierta, style={"marginBottom": "8px"})

        def item(texto):
            return html.Div(texto, style={"fontSize": "14px", "margin": "4px 0 4px 12px"})

        ids_disp = disponibles(sit)
        disp = [item(f"{n(i)} ({i})") for i in ids_disp] or [item("—")]
        finales = [item(f"{n(r['id'])} ({r['id']}): " + (
            f"destraba {', '.join(r['destraba'])}" if r["destraba"] else "todavía no destraba nada"))
            for r in finales_que_destraban(plan, sit)] or [item("—")]
        cc = camino_critico(plan, sit)
        pend = [(i, c) for i, c in cuellos_de_botella(plan) if not sit[i].cuenta_aprobada and c > 0][:5]
        analisis = [
            seccion(f"Podés cursar ya ({len(ids_disp)})", disp, True),
            seccion("Qué final conviene rendir", finales, True),
            seccion(f"Camino crítico: {len(cc)} cuatrimestres como mínimo",
                    [item(" → ".join(cc) or "—"), item("(cuenta el actual; no incluye finales ni PPS)")]),
            seccion("Materias que más habilitan (pendientes)",
                    [item(f"{n(i)} ({i}): {c} dependientes") for i, c in pend] or [item("—")]),
        ]
        return tarjeta, analisis

    return app
