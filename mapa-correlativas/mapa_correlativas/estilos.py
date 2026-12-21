"""CSS de la página (incluye el diseño para celular). Se inyecta en el HTML: no depende de archivos extra."""

ANCHO_MOVIL = 820   # px: por debajo de este ancho se usa el diseño de celular

_CSS = """
html, body { margin: 0; }
.mc-pagina { font-family: system-ui, sans-serif; padding: 12px; background: #f4f6f8;
             min-height: 100vh; box-sizing: border-box; }
.mc-cabecera { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 10px; }
.mc-cabecera h2 { margin: 0; font-size: 22px; }
.mc-tabs { width: 400px; }
.mc-acciones { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.mc-principal { display: flex; gap: 12px; align-items: flex-start; }
.mc-mapa { flex: 1; min-width: 0; position: relative; height: 84vh; box-sizing: border-box;
           background: #fff; border: 1px solid #dde3e8; border-radius: 8px; padding: 4px; }
.mc-controles { position: absolute; top: 12px; left: 12px; z-index: 5; display: flex; gap: 6px; }
.mc-lateral { width: 420px; flex-shrink: 0; max-height: 90vh; overflow-y: auto;
              display: flex; flex-direction: column; }
.mc-caja { background: #fff; border: 1px solid #dde3e8; border-radius: 8px; padding: 14px; margin-bottom: 12px; }
#grafo { touch-action: none; }

/* pantallas táctiles: botones cómodos para el dedo */
@media (pointer: coarse) { button { min-height: 44px; } }

/* celular y tablet angosta: el panel pasa debajo del mapa */
@media (max-width: __MOVIL__px) {
  .mc-pagina { padding: 8px; }
  .mc-cabecera { gap: 8px; }
  .mc-cabecera h2 { font-size: 18px; flex-basis: 100%; }
  .mc-tabs { width: 100%; }
  .mc-acciones { width: 100%; }
  .mc-acciones > * { flex: 1 1 45%; }
  .mc-acciones button { width: 100%; }
  .mc-principal { flex-direction: column; align-items: stretch; gap: 8px; }
  .mc-mapa { height: 58vh; flex: none; }
  .mc-lateral { width: 100%; max-height: none; overflow: visible; }
  .mc-detalle { order: -1; }
  .mc-controles { top: 8px; left: 8px; }
  .mc-controles button { font-size: 13px !important; padding: 6px 8px !important; }
}

/* celular acostado: el mapa ocupa casi toda la pantalla */
@media (max-height: 500px) and (max-width: 900px) { .mc-mapa { height: 85vh; } }
"""

CSS = _CSS.replace("__MOVIL__", str(ANCHO_MOVIL))

INDEX = (
    """<!DOCTYPE html>
<html lang="es">
<head>
{%metas%}
<title>{%title%}</title>
{%favicon%}
{%css%}
<style>"""
    + CSS
    + """</style>
</head>
<body>
{%app_entry%}
<footer>{%config%}{%scripts%}{%renderer%}</footer>
</body>
</html>"""
)
