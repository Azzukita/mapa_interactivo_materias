"""Simulador "qué pasa si" y correlativas indirectas (lógica pura, sin interfaz)."""
from mapa_correlativas import Estado
from mapa_correlativas.analisis import correlativas_indirectas, habilitadas_indirectas, ordenar
from mapa_correlativas.simulador import comparar


# ---------------------------------------------------------------- indirectas
def test_correlativas_indirectas_de_matematica_d(plan):
    assert plan.materias["X207"].correlativas == ("X204",)
    assert correlativas_indirectas(plan, "X207") == ["X102", "X105"]      # Matemática A y B, en orden del plan


def test_las_directas_no_se_repiten_como_indirectas(plan):
    assert "X204" not in correlativas_indirectas(plan, "X207")
    assert "X105" not in habilitadas_indirectas(plan, "X102")            # directa de X102
    assert "I306" in habilitadas_indirectas(plan, "X102")                # indirecta (X102 → … → X207 → I306)


def test_materia_de_primer_anio_no_tiene_indirectas(plan):
    assert correlativas_indirectas(plan, "I101") == [] and correlativas_indirectas(plan, "I104") == []


def test_ordenar_pone_ingles_primero_y_respeta_el_plan(plan):
    assert ordenar(plan, ["I405", "I101", "O208", "X204"]) == ["O208", "I101", "X204", "I405"]


# ---------------------------------------------------------------- simulador
def test_aprobar_un_final_valida_y_habilita_en_cadena(plan, real):
    c = comparar(plan, real, {"E203": Estado.APROBADA})
    assert c.hipotesis == ("E203",)
    assert c.se_validan == ("E206",)                  # la promocionada sin validar pasa a validarse
    assert c.finales_nuevos == ("E304",)              # ahora se puede rendir su final
    assert (c.pps_antes["aprobadas"], c.pps_despues["aprobadas"]) == (6, 8)   # E203 y E206 pasan a contar
    assert c.aprobadas == (6, 8)


def test_sacar_cursadas_habilita_materias_y_acorta_el_camino(plan, real):
    c = comparar(plan, real, {"I201": Estado.CURSADA_APROBADA, "X207": Estado.CURSADA_APROBADA})
    assert c.se_habilitan == ("I302", "I305", "I306", "E404", "I401")
    assert c.camino == (3, 2)


def test_perder_un_estado_muestra_los_retrocesos(plan, real):
    c = comparar(plan, real, {"E203": Estado.PENDIENTE})
    assert "E303" in c.retrocesos                      # dejaría de estar disponible


def test_las_hipotesis_no_cuentan_como_consecuencias(plan, real):
    c = comparar(plan, real, {"I202": Estado.CURSANDO})
    assert "I202" in c.cambian and "I202" not in (c.se_habilitan + c.retrocesos)


def test_una_hipotesis_igual_a_lo_real_se_ignora(plan, real):
    c = comparar(plan, real, {"I101": Estado.APROBADA, "X102": Estado.APROBADA})
    assert c.hipotesis == () and c.cambian == frozenset()
    assert c.pps_antes == c.pps_despues and c.camino[0] == c.camino[1]


def test_comparar_no_modifica_el_avance_real(plan, real):
    antes = dict(real)
    comparar(plan, real, {"E203": Estado.APROBADA})
    assert real == antes


def test_cumplir_el_requisito_de_la_pps_en_una_simulacion(plan, real):
    aprobar = {i: Estado.APROBADA for i in ("I104", "E203", "X204", "I201", "I202", "E304", "I301", "X207")}
    c = comparar(plan, real, aprobar)
    assert not c.pps_antes["cumple"] and c.pps_despues["cumple"]
