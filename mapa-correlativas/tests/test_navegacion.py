"""El JavaScript del navegador (assets/navegacion.js) se prueba con Node y un grafo simulado."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

node = shutil.which("node")
pytestmark = pytest.mark.skipif(node is None, reason="Node no está instalado")

JS = (Path(__file__).resolve().parent.parent / "mapa_correlativas" / "assets" / "navegacion.js").read_text(encoding="utf-8")

PRELUDIO = """
const log = [];
let z = 1, minZ = 0.05, pan = null;
const cy = {
  nodes: () => ({ length: 29 }),
  resize: () => log.push("resize"),
  minZoom: (v) => { if (v === undefined) return minZ; minZ = v; log.push("minZoom:" + v.toFixed(3)); },
  fit: (e, pad) => { log.push("fit:" + pad); z = Math.max(0.42, minZ); },
  zoom: (v) => { if (v === undefined) return z; z = Math.max(v, minZ); },
  pan: (p) => { pan = p; log.push("pan"); },
  width: () => 360,
  height: () => 500,
  elements: () => ({ boundingBox: () => ({ x1: -92, y1: 0, x2: 323, y2: 3421, w: 415, h: 3421 }) }),
  getElementById: (id) => ({ empty: () => id !== "I306", position: () => ({ x: 100, y: 200 }) }),
  animate: (o, t) => log.push("animate:" + (o.zoom || "pan") + ":" + t.duration),
};
const listeners = {};
global.window = { innerWidth: 390, innerHeight: 760, addEventListener: (ev, fn) => { listeners[ev] = fn; },
                  dash_clientside: { no_update: "NO_UPDATE", callback_context: { triggered: [{ prop_id: "btn-ajustar.n_clicks" }] } } };
global.document = { getElementById: (id) => id === "grafo" ? { _cyreg: { cy } } : { classList: { add: (c) => log.push("abre:" + c) }, scrollIntoView: (o) => log.push("scroll:" + o.block) } };
const esperar = (ms) => new Promise(r => setTimeout(r, ms));
"""


def correr(cuerpo: str) -> dict:
    guion = (PRELUDIO + "\n" + JS + "\nconst mc = window.dash_clientside.mc;\n(async () => {\n" + cuerpo +
             "\nconsole.log(JSON.stringify({log, minZ, z, pan}));\n})();")
    r = subprocess.run([node, "-e", guion], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_ajustar_normal_fija_zoom_minimo_adaptable():
    out = correr("mc.ajustar({ name: 'preset' }, 1); await esperar(80);")
    assert out["log"][:3] == ["resize", "minZoom:0.010", "fit:30"]
    assert out["minZ"] == pytest.approx(0.42 * 0.8)


def test_ajustar_en_celular_ajusta_al_ancho_y_arranca_arriba():
    out = correr("mc.ajustar({ name: 'preset', fitAncho: true }, 1); await esperar(80);")
    assert not any(x.startswith("fit:") for x in out["log"])
    assert out["z"] == pytest.approx(0.7 * (360 - 24) / 415)               # más alejado que el ancho completo
    assert out["pan"]["y"] == pytest.approx(12)                            # arriba del todo
    assert out["pan"]["x"] == pytest.approx((360 - 415 * out["z"]) / 2 + 92 * out["z"])
    assert out["minZ"] < out["z"] * 0.8                                      # se puede alejar más


def test_centrar_solo_con_una_materia_valida():
    out = correr("mc.centrar(1, { id: 'I306' }); mc.centrar(1, null); mc.centrar(1, { id: 'NO_EXISTE' }); await esperar(80);")
    assert out["log"] == ["animate:1:300"]


def test_ancho_y_scroll_al_detalle_solo_en_celular():
    out = correr("""
      log.push("ancho:" + mc.ancho());
      mc.verDetalle({ id: 'I306' }); mc.verDetalle(null);
      window.innerWidth = 1400; mc.verDetalle({ id: 'I306' });
      await esperar(80);
    """)
    assert out["log"] == ["ancho:390", "abre:mc-abierto", "scroll:start", "animate:pan:250"]


def test_el_archivo_expone_las_funciones_que_usa_la_interfaz():
    out = correr("log.push(Object.keys(mc).sort().join(','));")
    assert out["log"] == ["ajustar,ancho,centrar,verDetalle"]
