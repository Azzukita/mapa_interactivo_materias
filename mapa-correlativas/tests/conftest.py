"""Antes de correr los tests: verifica que el proyecto esté completo. Además, fixtures compartidos."""
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
REQUERIDOS = [
    "data/plan_cdo_2024.yaml",
    "data/estado_ejemplo.json",
    "mapa_correlativas/assets/estilos.css",
    "mapa_correlativas/assets/navegacion.js",
]


def pytest_sessionstart(session):
    faltan = [r for r in REQUERIDOS if not (RAIZ / r).is_file()]
    if faltan:
        pytest.exit("Faltan archivos del proyecto: " + ", ".join(faltan) +
                    ". Copiá el proyecto completo (o actualizalo con git) y volvé a correr los tests.", returncode=2)


@pytest.fixture(scope="session")
def plan():
    from mapa_correlativas import cargar_plan
    return cargar_plan(RAIZ / "data" / "plan_cdo_2024.yaml")


@pytest.fixture(scope="session")
def real():
    """Avance de ejemplo (el mismo que usan los tests del núcleo)."""
    from mapa_correlativas import cargar_estado
    return cargar_estado(RAIZ / "data" / "estado_ejemplo.json")


@pytest.fixture(scope="session")
def app():
    from mapa_correlativas.interfaz import crear_app
    return crear_app(RAIZ / "data" / "plan_cdo_2024.yaml", RAIZ / "data" / "estado_ejemplo.json")
