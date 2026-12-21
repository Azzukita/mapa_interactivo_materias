/* Navegación del mapa en el navegador (Dash carga este archivo solo, desde assets/).
 *
 * - ajustar: encuadra el mapa y fija el zoom mínimo en FACTOR_ALEJAR veces el zoom de
 *   encuadre, para que no se pueda alejar de más (se adapta a cada pantalla).
 *   En la vista compacta de celular (layout.fitAncho) se ajusta al ANCHO y se recorre hacia abajo.
 * - centrar: lleva la vista a la materia seleccionada.
 * - ancho / verDetalle: ayudas para el celular.
 *
 * ANCHO_MOVIL debe coincidir con ANCHO_MOVIL de interfaz.py y con el @media de estilos.css.
 */
(function () {
  var ANCHO_MOVIL = 820;
  var FACTOR_ALEJAR = 0.8;      // 1 = no se puede alejar más que el encuadre; menor = más libertad
  var PADDING = 30;
  var MARGEN_CELULAR = 12;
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

  function ajustar(cy, fitAncho) {
    cy.resize();
    cy.minZoom(0.01);              // el encuadre no puede estar limitado por el mínimo anterior
    if (fitAncho) {
      var bb = cy.elements().boundingBox(), w = cy.width(), m = MARGEN_CELULAR;
      var z = Math.max(0.05, (w - 2 * m) / bb.w);
      cy.zoom(z);
      cy.pan({ x: (w - bb.w * z) / 2 - bb.x1 * z, y: m - bb.y1 * z });
    } else {
      cy.fit(undefined, PADDING);
    }
    cy.minZoom(cy.zoom() * FACTOR_ALEJAR);
  }

  var fitAncho = false;
  var resizeActivo = false;

  function alCambiarAncho() {
    var ultimo = window.innerWidth, t = null;
    window.addEventListener("resize", function () {
      clearTimeout(t);
      t = setTimeout(function () {
        // ignora los cambios de alto (la barra del navegador del celular aparece y desaparece)
        if (Math.abs(window.innerWidth - ultimo) > 50) {
          ultimo = window.innerWidth;
          esperarCy(function (cy) { ajustar(cy, fitAncho); }, 5);
        }
      }, 300);
    });
  }

  window.dash_clientside = Object.assign({}, window.dash_clientside, {
    mc: {
      // ancho de pantalla al abrir: el servidor lo usa para elegir la vista compacta
      ancho: function () { return window.innerWidth; },

      // se dispara al cargar, al cambiar de vista (cambia "layout") y con el botón
      ajustar: function (layout, clicks) {
        var ctx = window.dash_clientside.callback_context || {};
        var quien = (ctx.triggered && ctx.triggered.length) ? ctx.triggered[0].prop_id : "";
        var demora = quien.indexOf("btn-ajustar") === 0 ? 0 : 450;   // esperar a que termine el layout
        fitAncho = !!(layout && layout.fitAncho);
        if (!resizeActivo) { resizeActivo = true; alCambiarAncho(); }
        setTimeout(function () { esperarCy(function (cy) { ajustar(cy, fitAncho); }, 40); }, demora);
        return window.dash_clientside.no_update;
      },

      centrar: function (clicks, nodo) {
        if (!nodo || !nodo.id) { return window.dash_clientside.no_update; }
        esperarCy(function (cy) {
          var n = cy.getElementById(nodo.id);
          if (n.empty()) { return; }
          cy.animate({ center: { eles: n }, zoom: Math.max(cy.zoom(), ZOOM_AL_CENTRAR) }, { duration: 300 });
        }, 5);
        return window.dash_clientside.no_update;
      },

      // en celular, al tocar una materia se baja lo justo para ver su panel de detalle
      verDetalle: function (nodo) {
        if (nodo && nodo.id && window.innerWidth <= ANCHO_MOVIL) {
          var el = document.getElementById("detalle-caja");
          if (el) { el.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
        }
        return window.dash_clientside.no_update;
      }
    }
  });
})();
