"""Importador del PDF del SIU Guaraní. Se usan datos inventados: nunca se versiona un PDF real."""
import base64
import io
from pathlib import Path

import pytest

from mapa_correlativas import Estado, cargar_plan
from mapa_correlativas.importador import ImportacionInvalida, importar_pdf, parsear_texto
from tests.test_app import SALIDAS_ESTADO, app, llamar  # noqa: F401  (fixture app)

RAIZ = Path(__file__).resolve().parent.parent

LINEAS = """\
Plan de estudios
Alumno: Pérez, Ana Legajo: 99999/9
Propuesta: (CDO) Ciencia de Datos en Organizaciones Plan: (2024)
Algoritmos y Programación I (I101) Materia 8 (Aprobado) Examen
Algoritmos y Programación II (I104) Materia A (Aprobado) Regularidad
Economía y Medición Económica (E106) Materia 9 (Promocionado) Promoción
Taller de Lenguajes (I201) Materia En Curso
Introducción a Base de Datos (I202) Materia
Inglés (Prueba Lecto-Comprensión y Traducción) (O208) Materia A (Aprobado) Examen
Práctica Profesional Supervisada (PPS) (O408) Materia
"""


@pytest.fixture(scope="module")
def plan():
    return cargar_plan(RAIZ / "data" / "plan_cdo_2024.yaml")


def test_traduce_el_origen_al_estado(plan):
    r = parsear_texto(LINEAS, plan)
    assert r.estado == {"I101": Estado.APROBADA, "I104": Estado.CURSADA_APROBADA,
                        "E106": Estado.PROMOCIONADA, "I201": Estado.CURSANDO, "O208": Estado.APROBADA}


def test_codigo_correcto_aunque_el_nombre_tenga_parentesis(plan):
    assert parsear_texto(LINEAS, plan).estado["O208"] == Estado.APROBADA


def test_materia_sin_estado_no_se_carga(plan):
    assert "I202" not in parsear_texto(LINEAS, plan).estado


def test_no_filtra_nombre_ni_legajo(plan):
    r = parsear_texto(LINEAS, plan)
    texto = repr(r)
    assert "Pérez" not in texto and "99999" not in texto


def test_avisa_si_el_pdf_es_de_otro_plan(plan):
    r = parsear_texto(LINEAS.replace("Plan: (2024)", "Plan: (2018)"), plan)
    assert "plan 2018" in r.avisos[0]


def test_avisa_de_materias_ajenas_y_ausentes(plan):
    r = parsear_texto(LINEAS + "Optativa Rara (ZZ999) Materia 8 (Aprobado) Examen\n", plan)
    assert any("ZZ999" in a for a in r.avisos)
    assert any("No figuran en el PDF" in a for a in r.avisos)


def test_reprobada_se_considera_pendiente(plan):
    r = parsear_texto("Matemática A (X102) Materia 2 (Reprobado) Examen\n", plan)
    assert "X102" not in r.estado and any("reprobada" in a for a in r.avisos)


def test_pdf_sin_materias_del_plan_falla(plan):
    with pytest.raises(ImportacionInvalida):
        parsear_texto("Hola mundo, esto no es un plan de estudios", plan)


def test_archivo_que_no_es_pdf_falla(plan):
    with pytest.raises(ImportacionInvalida):
        importar_pdf(b"esto no es un pdf", plan)


def _pdf_de_prueba() -> bytes:
    reportlab = pytest.importorskip("reportlab")  # noqa: F841
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 8)
    y = 800
    for linea in LINEAS.splitlines():
        c.drawString(30, y, linea)
        y -= 14
    c.save()
    return buf.getvalue()


def test_lee_un_pdf_de_verdad(plan):
    r = importar_pdf(_pdf_de_prueba(), plan)
    assert r.estado["I104"] == Estado.CURSADA_APROBADA and r.leidas == 7


def test_subir_el_pdf_en_la_app_conserva_lo_cargado_a_mano(app):
    """Lo que el PDF muestra sin estado no pisa lo que ya tenías (p. ej. una promocionada sin validar)."""
    contenido = "data:application/pdf;base64," + base64.b64encode(_pdf_de_prueba()).decode()
    entradas = [(f"btn-e-{e.value}", "n_clicks", 0) for e in Estado]
    entradas += [("subida-json", "contents", None), ("subida-pdf", "contents", contenido), ("btn-reiniciar", "n_clicks", None)]
    previo = {"I202": "promocionada", "I101": "pendiente"}
    r = llamar(app, SALIDAS_ESTADO, entradas,
               estados=[("estado", "data", previo), ("grafo", "tapNodeData", None)], cambio="subida-pdf.contents")
    assert r.status_code == 200
    nuevo = r.get_json()["response"]["estado"]["data"]
    assert nuevo["I202"] == "promocionada"          # conservada
    assert nuevo["I101"] == "aprobada"              # actualizada por el PDF
    assert "PDF importado" in r.get_data(as_text=True)


def test_pdf_invalido_en_la_app_muestra_error_sin_tocar_el_estado(app):
    contenido = "data:application/pdf;base64," + base64.b64encode(b"basura").decode()
    entradas = [(f"btn-e-{e.value}", "n_clicks", 0) for e in Estado]
    entradas += [("subida-json", "contents", None), ("subida-pdf", "contents", contenido), ("btn-reiniciar", "n_clicks", None)]
    r = llamar(app, SALIDAS_ESTADO, entradas,
               estados=[("estado", "data", {"I101": "aprobada"}), ("grafo", "tapNodeData", None)], cambio="subida-pdf.contents")
    resp = r.get_json()["response"]
    assert "estado" not in resp                      # no se modificó
    assert "No se pudo importar" in r.get_data(as_text=True)
