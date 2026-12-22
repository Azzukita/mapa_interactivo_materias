"""Antes de correr los tests: verifica que el proyecto esté completo."""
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
