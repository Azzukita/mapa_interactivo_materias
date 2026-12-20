"""Reporte por consola: python -m mapa_correlativas [estado.json]"""
from __future__ import annotations

import sys
from pathlib import Path

from . import cargar_plan, cargar_estado, evaluar, validar_estado
from .analisis import (camino_critico, cuellos_de_botella, disponibles,
                       finales_que_destraban, frenos)
from .estado import Visible, progreso_pps

RAIZ = Path(__file__).resolve().parent.parent

ETIQUETA = {
    Visible.APROBADA: "Aprobada",
    Visible.PROMOCIONADA_VALIDADA: "Promocionada (validada)",
    Visible.PROMOCIONADA_SIN_VALIDAR: "Promocionada SIN validar",
    Visible.FINAL_HABILITADO: "Cursada aprobada - final habilitado",
    Visible.FINAL_BLOQUEADO: "Cursada aprobada - final bloqueado",
    Visible.CURSANDO: "Cursando",
    Visible.DISPONIBLE: "Disponible para cursar",
    Visible.BLOQUEADA: "Bloqueada",
}


def main() -> None:
    ruta_estado = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "data" / "estado.json"
    plan = cargar_plan(RAIZ / "data" / "plan_cdo_2024.yaml")
    estado = cargar_estado(ruta_estado)
    sit = evaluar(plan, estado)
    n = plan.nombre

    for aviso in validar_estado(plan, estado):
        print(f"[aviso] {aviso}")

    print("\n== Estado por materia ==")
    for v in Visible:
        ids = [i for i, s in sit.items() if s.visible == v]
        if ids:
            print(f"\n{ETIQUETA[v]} ({len(ids)})")
            for i in ids:
                extra = f"  <- espera: {', '.join(sit[i].bloqueada_por)}" if sit[i].bloqueada_por else ""
                print(f"  {i}  {n(i)}{extra}")

    p = progreso_pps(plan, sit)
    print("\n== PPS ==")
    if p["cumple"]:
        print("Cumple requisito para la PPS")
    else:
        print(f"Aprobadas: {p['aprobadas']}/{p['requeridas']} -> faltan {p['faltan']}")
        for i in p["requisitos_pendientes"]:
            print(f"Falta aprobar: {n(i)}")

    print("\n== Qué final conviene rendir ==")
    for r in finales_que_destraban(plan, sit):
        print(f"  {r['id']} {n(r['id'])}: destraba {r['destraba'] or '-'}  (libera del todo: {r['completa'] or '-'})")

    print("\n== Frenos ==")
    for i, motivos in frenos(plan, sit).items():
        print(f"  {i} {n(i)} <- falta final de: {', '.join(motivos)}")

    cc = camino_critico(plan, sit)
    print(f"\n== Camino crítico: {len(cc)} cuatrimestres mínimo ==")
    print("  " + " -> ".join(cc))

    print("\n== Cuellos de botella pendientes (materias que habilitan más) ==")
    pendientes = [(i, c) for i, c in cuellos_de_botella(plan) if not sit[i].cuenta_aprobada]
    for i, c in pendientes[:6]:
        print(f"  {i} {n(i)}: {c} dependientes")


if __name__ == "__main__":
    main()
