"""Mapa interactivo de correlativas: lógica del plan de estudios (sin UI)."""
from .plan import Plan, Materia, PlanInvalido, cargar_plan
from .estado import Estado, Visible, Situacion, evaluar, cargar_estado, guardar_estado, validar_estado

__all__ = [
    "Plan", "Materia", "PlanInvalido", "cargar_plan",
    "Estado", "Visible", "Situacion", "evaluar",
    "cargar_estado", "guardar_estado", "validar_estado",
]
