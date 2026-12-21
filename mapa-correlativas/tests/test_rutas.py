from mapa_correlativas.rutas import RUTA_EJEMPLO, RUTA_PERSONAL, ruta_estado_por_defecto


def test_vacio_no_devuelve_ruta(monkeypatch):
    monkeypatch.setenv("MAPA_ESTADO_INICIAL", "vacio")
    assert ruta_estado_por_defecto() is None


def test_ejemplo(monkeypatch):
    monkeypatch.setenv("MAPA_ESTADO_INICIAL", "ejemplo")
    assert ruta_estado_por_defecto() == RUTA_EJEMPLO


def test_sin_variable_usa_el_personal_si_existe_o_el_ejemplo(monkeypatch):
    monkeypatch.delenv("MAPA_ESTADO_INICIAL", raising=False)
    assert ruta_estado_por_defecto() == (RUTA_PERSONAL if RUTA_PERSONAL.exists() else RUTA_EJEMPLO)
