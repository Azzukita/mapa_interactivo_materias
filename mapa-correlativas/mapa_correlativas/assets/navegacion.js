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
  var ESCALA_VERTICAL = 0.6;    // Vertical en celular: 1 = ocupa todo el ancho; menor = más alejado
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

  var ZOOM_CELULAR = 0.72;      // Cuadrícula y Grafo en celular: entran unas 2 columnas y se lee

  function ajustar(cy, fitAncho, inicio) {
    cy.resize();
    cy.minZoom(0.01);              // el encuadre no puede estar limitado por el mínimo anterior
    if (fitAncho) {
      var bb = cy.elements().boundingBox(), w = cy.width(), m = MARGEN_CELULAR;
      var z = Math.max(0.05, ESCALA_VERTICAL * (w - 2 * m) / bb.w);
      cy.zoom(z);
      cy.pan({ x: (w - bb.w * z) / 2 - bb.x1 * z, y: m - bb.y1 * z });
      // con los dedos se puede alejar hasta ver el plan entero
      cy.minZoom(Math.min(z, (cy.height() - 2 * m) / bb.h) * FACTOR_ALEJAR);
      return;
    } else if (inicio) {
      cy.fit(undefined, MARGEN_CELULAR);
      var completo = cy.zoom(), caja = cy.elements().boundingBox();
      cy.zoom(ZOOM_CELULAR);
      // se centra en la primera columna de materias, no en el alto total (el Grafo es muy alto)
      var primeras = [], minX = Infinity;
      cy.nodes().forEach(function (n) {
        if (n.hasClass("encabezado")) { return; }
        var p = n.position();
        if (p.x < minX - 1) { minX = p.x; primeras = [p.y]; }
        else if (p.x < minX + 1) { primeras.push(p.y); }
      });
      var medio = (Math.min.apply(null, primeras) + Math.max.apply(null, primeras)) / 2;
      cy.pan({ x: MARGEN_CELULAR - caja.x1 * ZOOM_CELULAR, y: cy.height() / 2 - medio * ZOOM_CELULAR });
      cy.minZoom(completo * FACTOR_ALEJAR);
      return;
    } else {
      cy.fit(undefined, PADDING);
    }
    cy.minZoom(cy.zoom() * FACTOR_ALEJAR);
  }

  var fitAncho = false;
  var inicio = false;

  // celular: menú «Mi avance» y botón para cerrar el panel de la materia
  if (typeof document.addEventListener === "function") document.addEventListener("click", function (e) {
    if (e.target.id === "btn-menu") { e.target.classList.toggle("mc-abierto"); }
    if (e.target.id === "btn-cerrar") { document.getElementById("detalle-caja").classList.remove("mc-abierto"); }
    if (e.target.id === "btn-leyenda") {
      var leyenda = document.getElementById("leyenda");
      leyenda.open = document.body.classList.toggle("mc-ver-leyenda");
    }
    if (e.target.id === "btn-completo") {
      var completa = document.body.classList.toggle("mc-completa");
      e.target.textContent = completa ? "✕" : "⛶";
      e.target.title = completa ? "Salir de pantalla completa" : "Pantalla completa";
      // el mapa cambió de tamaño: se vuelve a encuadrar
      esperarCy(function (cy) { ajustar(cy, fitAncho, inicio); }, 5);
    }
  });
  var resizeActivo = false;

  function alCambiarAncho() {
    var ultimo = window.innerWidth, t = null;
    window.addEventListener("resize", function () {
      clearTimeout(t);
      t = setTimeout(function () {
        // ignora los cambios de alto (la barra del navegador del celular aparece y desaparece)
        if (Math.abs(window.innerWidth - ultimo) > 50) {
          ultimo = window.innerWidth;
          esperarCy(function (cy) { ajustar(cy, fitAncho, inicio); }, 5);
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
        inicio = !!(layout && layout.inicio);
        if (!resizeActivo) { resizeActivo = true; alCambiarAncho(); }
        setTimeout(function () { esperarCy(function (cy) { ajustar(cy, fitAncho, inicio); }, 40); }, demora);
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

      // en celular, al tocar una materia se abre su panel desde abajo y la materia queda a la vista
      verDetalle: function (nodo) {
        if (nodo && nodo.id && window.innerWidth <= ANCHO_MOVIL) {
          var el = document.getElementById("detalle-caja");
          if (el) {
            el.classList.add("mc-abierto");
            el.scrollTop = 0;
            document.getElementById("mapa-caja").scrollIntoView({ block: "start" });
            esperarCy(function (cy) {
              var n = cy.getElementById(nodo.id);
              if (n.empty()) { return; }
              // queda centrada en la franja del mapa que no tapa el panel
              var z = cy.zoom(), p = n.position();
              var alto = Math.min(cy.height(), window.innerHeight * 0.5);
              cy.animate({ pan: { x: cy.width() / 2 - p.x * z, y: alto / 2 - p.y * z } }, { duration: 250 });
            }, 5);
          }
        }
        return window.dash_clientside.no_update;
      }
    }
  });
})();
