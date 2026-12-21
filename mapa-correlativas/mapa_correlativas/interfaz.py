"""Interfaz web: Dash + Cytoscape. Toda la lógica vive en el core; acá solo se dibuja."""
from __future__ import annotations

import base64
import json
from pathlib import Path

import dash_cytoscape as cyto
from dash import Dash, Input, Output, State, ctx, dcc, html
from dash.exceptions import PreventUpdate

from . import Estado, cargar_estado, cargar_plan, evaluar
from .analisis import (camino_critico, cuellos_de_botella, disponibles,
                       finales_que_destraban)
from .estado import Visible, progreso_pps
from .vista import (COLOR_FRENO, COLOR_HABILITA, COLOR_PREVIA, COLORES,
                    ETIQUETA, construir_stylesheet, elementos, explicacion,
                    layout)

cyto.load_extra_layouts()   # habilita el layout jerárquico "dagre"

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PLAN = RAIZ / "data" / "plan_cdo_2024.yaml"
RUTA_ESTADO = RAIZ / "data" / "estado.json"

NOMBRE_ESTADO = {
    Estado.PENDIENTE: "Pendiente",
    Estado.CURSANDO: "Cursando",
    Estado.CURSADA_APROBADA: "Cursada aprobada",
    Estado.PROMOCIONADA: "Promocionada",
    Estado.APROBADA: "Aprobada (final)",
}
PREFIJO_BOTON = "btn-e-"

# ---------------------------------------------------------------- estilos de la página
CAJA = {"background": "#fff", "border": "1px solid #dde3e8", "borderRadius": "8px",
        "padding": "14px", "marginBottom": "12px"}
BOTON = {"padding": "7px 12px", "border": "1px solid #90a4ae", "borderRadius": "6px",
         "background": "#fff", "cursor": "pointer", "fontSize": "14px"}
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


# ---------------------------------------------------------------- app
def crear_app(ruta_plan: Path = RUTA_PLAN, ruta_estado: Path | None = RUTA_ESTADO) -> Dash:
    plan = cargar_plan(ruta_plan)
    inicial = ({k: v.value for k, v in cargar_estado(ruta_estado).items()}
               if ruta_estado and Path(ruta_estado).exists() else {})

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

    app = Dash(__name__, title="Mapa de correlativas")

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
    ]
    estilo_tab = {"padding": "7px", "fontSize": "14px"}
    estilo_tab_sel = {**estilo_tab, "fontWeight": 600, "borderTop": "3px solid #1565c0"}

    app.layout = html.Div(style={"fontFamily": "system-ui, sans-serif", "padding": "12px",
                                 "background": "#f4f6f8", "minHeight": "100vh"}, children=[
        dcc.Store(id="estado", storage_type="local", data=inicial),
        dcc.Download(id="descarga"),

        html.Div(style={"display": "flex", "alignItems": "center", "gap": "16px", "flexWrap": "wrap",
                        "marginBottom": "10px"}, children=[
            html.H2(f"Mapa de correlativas · {plan.carrera}", style={"margin": 0, "fontSize": "22px"}),
            dcc.Tabs(id="modo", value="grilla", style={"width": "400px", "height": "38px"}, children=[
                dcc.Tab(label="Cuadrícula", value="grilla", style=estilo_tab, selected_style=estilo_tab_sel),
                dcc.Tab(label="Vertical", value="vertical", style=estilo_tab, selected_style=estilo_tab_sel),
                dcc.Tab(label="Grafo", value="grafo", style=estilo_tab, selected_style=estilo_tab_sel),
            ]),
            html.Button("Descargar mi avance", id="btn-descargar", style=BOTON),
            dcc.Upload(id="subida", children=html.Button("Cargar avance", style=BOTON), multiple=False),
            html.Button("Reiniciar (todo pendiente)", id="btn-reiniciar", style=BOTON),
        ]),

        html.Div(style={"display": "flex", "gap": "12px", "alignItems": "flex-start"}, children=[
            html.Div(style={"flex": 1, "minWidth": 0, **CAJA, "padding": "4px"}, children=[
                cyto.Cytoscape(
                    id="grafo", elements=elementos(plan, "grilla"), layout=layout(plan, "grilla"),
                    stylesheet=construir_stylesheet(plan, evaluar(plan, a_estados(inicial))),
                    style={"width": "100%", "height": "84vh"},
                    minZoom=0.2, maxZoom=2.5, boxSelectionEnabled=False, responsive=True),
            ]),

            html.Div(style={"width": "420px", "flexShrink": 0, "maxHeight": "90vh", "overflowY": "auto"}, children=[
                html.Div(id="resumen-pps", style=CAJA),
                html.Div(style=CAJA, children=[
                    html.H3(id="detalle-titulo", style={"margin": "0 0 8px", "fontSize": "18px"}),
                    html.Div(id="detalle-situacion", style={"fontSize": "14px", "marginBottom": "10px"}),
                    html.Div("Cambiar estado:", style={"fontSize": "14px", "color": GRIS, "marginBottom": "6px"}),
                    html.Div([html.Button(NOMBRE_ESTADO[e], id=f"{PREFIJO_BOTON}{e.value}", n_clicks=0,
                                          disabled=True, style=BOTON) for e in Estado]),
                    html.Div(id="detalle-relaciones", style={"marginTop": "10px"}),
                ]),
                html.Div(id="analisis", style=CAJA),
                html.Details(style=CAJA, children=[
                    html.Summary("Leyenda", style={"cursor": "pointer", "fontSize": "15px"}), *leyenda]),
            ]),
        ]),
    ])

    # ------------------------------------------------------------ callbacks
    @app.callback(Output("grafo", "elements"), Output("grafo", "layout"), Input("modo", "value"),
                  prevent_initial_call=True)
    def cambiar_modo(modo):
        return elementos(plan, modo), layout(plan, modo)

    @app.callback(Output("grafo", "stylesheet"), Input("estado", "data"), Input("grafo", "tapNodeData"))
    def estilos(crudo, nodo):
        sit = evaluar(plan, a_estados(crudo))
        return construir_stylesheet(plan, sit, (nodo or {}).get("id"))

    @app.callback(
        Output("detalle-titulo", "children"), Output("detalle-situacion", "children"),
        Output("detalle-relaciones", "children"),
        *[Output(f"{PREFIJO_BOTON}{e.value}", "style") for e in Estado],
        *[Output(f"{PREFIJO_BOTON}{e.value}", "disabled") for e in Estado],
        Input("grafo", "tapNodeData"), Input("estado", "data"))
    def detalle(nodo, crudo):
        id_ = (nodo or {}).get("id")
        if id_ not in plan.materias:
            estilos_b = [_estilo_boton(e, None, True) for e in Estado]
            return ("Seleccioná una materia",
                    "Hacé click en una materia del mapa para ver sus correlativas y cambiar su estado.",
                    [], *estilos_b, *[True] * len(Estado))
        estado = a_estados(crudo)
        sit = evaluar(plan, estado)
        m = plan.materias[id_]

        def lista(titulo, ids):
            if not ids:
                return html.Div([html.B(titulo), html.Div("—", style={"fontSize": "14px"})])
            return html.Div([html.B(titulo, style={"fontSize": "15px"}), *[
                html.Div([_punto(sit[i].visible), f"{plan.nombre(i)} ({i})",
                          html.Span(f" · {ETIQUETA[sit[i].visible]}", style={"color": "#78909c"})],
                         style={"fontSize": "14px", "margin": "4px 0"}) for i in ids]],
                style={"marginBottom": "10px"})

        relaciones = [lista("Necesita (correlativas)", list(m.correlativas)),
                      lista("Habilita", list(plan.grafo.successors(id_)))]
        titulo = [_punto(sit[id_].visible), f"{m.nombre} ({m.id})"]
        situacion = [html.B(ETIQUETA[sit[id_].visible] + ". "), explicacion(plan, sit, id_)]
        actual = estado.get(id_, Estado.PENDIENTE)
        permitidos = _validos(m.tipo)
        estilos_b = [_estilo_boton(e, actual, e in permitidos) for e in Estado]
        return titulo, situacion, relaciones, *estilos_b, *[False] * len(Estado)

    @app.callback(
        Output("estado", "data"),
        *[Input(f"{PREFIJO_BOTON}{e.value}", "n_clicks") for e in Estado],
        Input("subida", "contents"), Input("btn-reiniciar", "n_clicks"),
        State("estado", "data"), State("grafo", "tapNodeData"),
        prevent_initial_call=True)
    def actualizar_estado(*args):
        n = len(Estado)
        contenido, crudo, nodo = args[n], args[n + 2], args[n + 3]
        actual = {k: v.value for k, v in a_estados(crudo).items()}
        quien = ctx.triggered_id

        if isinstance(quien, str) and quien.startswith(PREFIJO_BOTON):
            valor = quien[len(PREFIJO_BOTON):]
            id_ = (nodo or {}).get("id")
            if id_ not in plan.materias:
                raise PreventUpdate
            if valor not in [e.value for e in _validos(plan.materias[id_].tipo)]:
                raise PreventUpdate
            if actual.get(id_, "pendiente") == valor:
                raise PreventUpdate
            if valor == "pendiente":
                actual.pop(id_, None)
            else:
                actual[id_] = valor
            return actual
        if quien == "subida" and contenido:
            try:
                datos = json.loads(base64.b64decode(contenido.split(",", 1)[1]).decode("utf-8"))
                return {k: v.value for k, v in a_estados(datos["materias"]).items()}
            except (ValueError, KeyError, IndexError):
                raise PreventUpdate
        if quien == "btn-reiniciar":
            return {}
        raise PreventUpdate

    @app.callback(Output("descarga", "data"), Input("btn-descargar", "n_clicks"),
                  State("estado", "data"), prevent_initial_call=True)
    def descargar(_n, crudo):
        datos = {"materias": {k: v.value for k, v in sorted(a_estados(crudo).items())}}
        return dcc.send_string(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", "mi_avance.json")

    @app.callback(Output("resumen-pps", "children"), Output("analisis", "children"), Input("estado", "data"))
    def resumen(crudo):
        sit = evaluar(plan, a_estados(crudo))
        p = progreso_pps(plan, sit)
        n = plan.nombre

        # --- contador de la PPS
        pct = 100 if not p["requeridas"] else min(100, round(100 * p["aprobadas"] / p["requeridas"]))
        if p["cumple"]:
            mensajes = [html.B("Cumple requisito para la PPS", style={"color": "#2e7d32", "fontSize": "16px"})]
        else:
            mensajes = []
            if p["faltan"]:
                mensajes.append(html.B(f"Te faltan {_plural(p['faltan'], 'materia', 'materias')} para la PPS",
                                       style={"fontSize": "16px"}))
            for i in p["requisitos_pendientes"]:
                mensajes.append(html.Div(f"Falta aprobar: {n(i)}", style={"fontSize": "14px", "color": "#c62828"}))
        total_aprobadas = sum(1 for s in sit.values() if s.cuenta_aprobada)
        tarjeta = [
            html.Div(f"PPS: {p['aprobadas']}/{p['requeridas']} materias aprobadas", style={"fontSize": "14px", "color": GRIS}),
            html.Div(html.Div(style={"width": f"{pct}%", "height": "100%", "background": "#2e7d32",
                                     "borderRadius": "4px"}),
                     style={"height": "8px", "background": "#e0e6ea", "borderRadius": "4px", "margin": "4px 0 8px"}),
            *mensajes,
            html.Div(f"Avance total: {total_aprobadas} de {len(plan.materias)} espacios aprobados",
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
