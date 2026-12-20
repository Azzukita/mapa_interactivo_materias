# Mapa de correlativas

Mapa interactivo del plan de estudios (Ciencia de Datos en Organizaciones, UNLP, plan 2024):
qué podés cursar, qué final te frena, y cuánto falta para la PPS.

## Estados
Cargás: `pendiente`, `cursando`, `cursada_aprobada`, `promocionada`, `aprobada`.
El mapa calcula: `promocionada_validada` / `promocionada_sin_validar`,
`final_habilitado` / `final_bloqueado`, `disponible` y `bloqueada`.

## Uso
    pip install -r requirements.txt
    python -m mapa_correlativas            # reporte con data/estado.json
    pip install -r requirements-dev.txt && pytest
