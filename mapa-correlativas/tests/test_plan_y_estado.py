from pathlib import Path

import pytest

from mapa_correlativas import (Estado, PlanInvalido, Visible, cargar_estado,
                               cargar_plan, evaluar, validar_estado)
from mapa_correlativas.analisis import (camino_critico, disponibles,
                                        finales_que_destraban)
from mapa_correlativas.estado import progreso_pps

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def plan():
    return cargar_plan(RAIZ / "data" / "plan_cdo_2024.yaml")


@pytest.fixture(scope="module")
def sit(plan):
    return evaluar(plan, cargar_estado(RAIZ / "data" / "estado_ejemplo.json"))


def test_plan_tiene_29_espacios(plan):
    # 26 obligatorias + optativa + inglés + PPS (el DAG se valida al cargar)
    assert len(plan.materias) == 29


def test_promocionada_validada_vs_sin_validar(sit):
    assert sit["E106"].visible == Visible.PROMOCIONADA_VALIDADA   # X102 y E103 con final
    assert sit["E206"].visible == Visible.PROMOCIONADA_SIN_VALIDAR  # falta final de E203
    assert sit["E206"].bloqueada_por == ("E203",)


def test_disponibles(sit):
    assert set(disponibles(sit)) == {"I202", "E303", "O407"}


def test_pps_contador(plan, sit):
    p = progreso_pps(plan, sit)
    assert (p["aprobadas"], p["faltan"], p["cumple"]) == (6, 7, False)


def test_final_que_mas_destraba(plan, sit):
    assert finales_que_destraban(plan, sit)[0]["id"] == "E203"


def test_camino_critico(plan, sit):
    assert len(camino_critico(plan, sit)) == 3


def test_promocionar_sin_final_de_ancestro_lejano_es_valido(plan):
    # Caso real: se puede cursar y promocionar Minería (I306) con X207 solo cursada.
    estado = {"I101": Estado.APROBADA, "I104": Estado.APROBADA, "I201": Estado.APROBADA,
              "X102": Estado.APROBADA, "X105": Estado.APROBADA, "O208": Estado.APROBADA,
              "X204": Estado.CURSADA_APROBADA, "X207": Estado.CURSADA_APROBADA,
              "I306": Estado.PROMOCIONADA}
    sit = evaluar(plan, estado)
    assert sit["I306"].visible == Visible.PROMOCIONADA_SIN_VALIDAR
    assert sit["I306"].bloqueada_por == ("X207",)
    assert validar_estado(plan, estado) == []


def test_aprobar_final_valida_en_cadena(plan):
    estado = {"X102": Estado.APROBADA, "E103": Estado.APROBADA,
              "E106": Estado.PROMOCIONADA}
    assert evaluar(plan, estado)["E106"].visible == Visible.PROMOCIONADA_VALIDADA
    estado["E103"] = Estado.CURSADA_APROBADA   # si le falta el final, deja de validar
    assert evaluar(plan, estado)["E106"].visible == Visible.PROMOCIONADA_SIN_VALIDAR


def test_pps_cumple_con_13_e_ingles(plan):
    ids = ["I101", "X102", "E103", "I104", "X105", "E106", "I201", "I202",
           "E203", "X204", "I205", "E206", "O208"]
    estado = {i: Estado.APROBADA for i in ids}
    assert progreso_pps(plan, evaluar(plan, estado))["cumple"]
    del estado["O208"]
    estado["X207"] = Estado.APROBADA   # 13 materias, pero sin inglés
    assert not progreso_pps(plan, evaluar(plan, estado))["cumple"]


def test_detecta_estado_imposible(plan):
    avisos = validar_estado(plan, {"I306": Estado.CURSANDO})
    assert any("falta la cursada" in a for a in avisos)


def test_plan_con_ciclo_se_rechaza(tmp_path):
    f = tmp_path / "ciclo.yaml"
    f.write_text("""carrera: x
materias:
  - {id: A, nombre: A, tipo: obligatoria, correlativas: [B]}
  - {id: B, nombre: B, tipo: obligatoria, correlativas: [A]}
""", encoding="utf-8")
    with pytest.raises(PlanInvalido):
        cargar_plan(f)


def test_correlativa_inexistente_se_rechaza(tmp_path):
    f = tmp_path / "mal.yaml"
    f.write_text("""carrera: x
materias:
  - {id: A, nombre: A, tipo: obligatoria, correlativas: [Z]}
""", encoding="utf-8")
    with pytest.raises(PlanInvalido):
        cargar_plan(f)
