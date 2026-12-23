"""Ayudas para probar los callbacks de Dash por HTTP, sin navegador."""
from mapa_correlativas import Estado

SALIDAS_ESTADO = [("estado", "data"), ("aviso-importacion", "children"), ("sim", "data")]
SIN_SIM = {"activa": False, "hip": {}}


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


def acc(app, disparador, *, estado=None, nodo=None, sim=None, contenido_json=None, contenido_pdf=None):
    """Simula una acción del usuario sobre el callback que actualiza el estado.

    disparador: 'btn-e-aprobada', 'btn-reiniciar', 'btn-simular', 'btn-sim-descartar',
                'btn-sim-confirmar', 'subida-json' o 'subida-pdf'.
    """
    entradas = [(f"btn-e-{e.value}", "n_clicks", 1 if disparador == f"btn-e-{e.value}" else 0) for e in Estado]
    entradas += [("subida-json", "contents", contenido_json), ("subida-pdf", "contents", contenido_pdf)]
    entradas += [(b, "n_clicks", 1 if disparador == b else 0)
                 for b in ("btn-reiniciar", "btn-simular", "btn-sim-descartar", "btn-sim-confirmar")]
    prop = "contents" if disparador.startswith("subida") else "n_clicks"
    return llamar(app, SALIDAS_ESTADO, entradas,
                  estados=[("estado", "data", estado or {}), ("grafo", "tapNodeData", nodo),
                           ("sim", "data", sim if sim is not None else SIN_SIM)],
                  cambio=f"{disparador}.{prop}")


def respuesta(r) -> dict:
    return r.get_json()["response"]
