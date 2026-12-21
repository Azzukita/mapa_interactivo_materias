"""JavaScript que corre en el navegador: zoom mínimo, botones del mapa y ajustes para celular.

Va como texto dentro del código (Dash lo inserta en la página), así que no depende de
ninguna carpeta de archivos estáticos.
"""
from .estilos import ANCHO_MOVIL

_AYUDAS = """
var FACTOR_ALEJAR = 0.8;      // 1 = no se puede alejar más que el encuadre; menor = más libertad
var PADDING = 30;
var ZOOM_AL_CENTRAR = 1.0;    // zoom mínimo con el que se muestra la materia centrada

function getCy() {
  var el = document.getElementById("grafo");
  return (el && el._cyreg && el._cyreg.cy) || window.cy || null;
}
function esperarCy(fn, intentos) {
  var cy = getCy();
  if (cy && cy.nodes().length > 0) { fn(cy); return; }
  if (intentos > 0) { setTimeout(function () { esperarCy(fn, intentos - 1); }, 150); }
}
"""

# layout: propiedad "layout" del grafo (trae fitAncho cuando es la vista compacta de celular)
JS_AJUSTAR = (
    "function (layout, clicks) {"
    + _AYUDAS
    + """
  function ajustar(cy, fitAncho) {
    cy.resize();
    cy.minZoom(0.01);                 // el encuadre no puede estar limitado por el mínimo anterior
    if (fitAncho) {
      // vista larga y angosta (celular): se ajusta al ANCHO y se recorre hacia abajo
      var bb = cy.elements().boundingBox(), w = cy.width(), m = 12;
      var z = Math.max(0.05, (w - 2 * m) / bb.w);
      cy.zoom(z);
      cy.pan({ x: (w - bb.w * z) / 2 - bb.x1 * z, y: m - bb.y1 * z });
    } else {
      cy.fit(undefined, PADDING);
    }
    cy.minZoom(cy.zoom() * FACTOR_ALEJAR);
  }

  var ctx = window.dash_clientside.callback_context || {};
  var quien = (ctx.triggered && ctx.triggered.length) ? ctx.triggered[0].prop_id : "";
  var demora = quien.indexOf("btn-ajustar") === 0 ? 0 : 450;   // esperar a que termine el layout
  window.__mcFitAncho = !!(layout && layout.fitAncho);

  // al girar el celular o cambiar el ancho de la ventana, se vuelve a encuadrar
  if (!window.__mcResize) {
    window.__mcResize = true;
    var ultimo = window.innerWidth, t = null;
    window.addEventListener("resize", function () {
      clearTimeout(t);
      t = setTimeout(function () {
        if (Math.abs(window.innerWidth - ultimo) > 50) {   // ignora el cambio de alto por la barra del navegador
          ultimo = window.innerWidth;
          esperarCy(function (cy) { ajustar(cy, window.__mcFitAncho); }, 5);
        }
      }, 300);
    });
  }
  setTimeout(function () { esperarCy(function (cy) { ajustar(cy, window.__mcFitAncho); }, 40); }, demora);
  return window.dash_clientside.no_update;
}"""
)

JS_CENTRAR = (
    "function (clicks, nodo) {"
    + _AYUDAS
    + """
  if (!nodo || !nodo.id) { return window.dash_clientside.no_update; }
  esperarCy(function (cy) {
    var n = cy.getElementById(nodo.id);
    if (n.empty()) { return; }
    cy.animate({ center: { eles: n }, zoom: Math.max(cy.zoom(), ZOOM_AL_CENTRAR) }, { duration: 300 });
  }, 5);
  return window.dash_clientside.no_update;
}"""
)

# Ancho de pantalla al abrir (el servidor lo usa para elegir la vista compacta)
JS_ANCHO = "function (_) { return window.innerWidth; }"

# En celular se abre directo en la vista Vertical
JS_MODO_INICIAL = (
    "function (ancho) { return (ancho && ancho <= %d) ? 'vertical' : window.dash_clientside.no_update; }" % ANCHO_MOVIL
)

# En celular, al tocar una materia se baja lo justo para ver su panel de detalle
JS_VER_DETALLE = (
    """function (nodo) {
  if (nodo && nodo.id && window.innerWidth <= %d) {
    var el = document.getElementById("detalle-caja");
    if (el) { el.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
  }
  return window.dash_clientside.no_update;
}""" % ANCHO_MOVIL
)
