"""Rutas por defecto del proyecto y elección del estado inicial."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PLAN = RAIZ / "data" / "plan_cdo_2024.yaml"
RUTA_EJEMPLO = RAIZ / "data" / "estado_ejemplo.json"
RUTA_PERSONAL = RAIZ / "data" / "estado.json"


def ruta_estado_por_defecto() -> Path | None:
    """Con qué avance arranca la app. Devuelve None si debe arrancar vacía.

    Variable de entorno MAPA_ESTADO_INICIAL:
      - "vacio"   -> arranca sin nada cargado (lo que se usa en el despliegue público)
      - "ejemplo" -> usa data/estado_ejemplo.json
      - sin definir -> data/estado.json (personal, fuera de git) si existe; si no, el de ejemplo
    """
    modo = os.environ.get("MAPA_ESTADO_INICIAL", "").strip().lower()
    if modo == "vacio":
        return None
    if modo == "ejemplo":
        return RUTA_EJEMPLO
    return RUTA_PERSONAL if RUTA_PERSONAL.exists() else RUTA_EJEMPLO
