# Mapa de correlativas

Mapa interactivo del plan de estudios de **Ciencia de Datos en Organizaciones** (UNLP, plan 2024).
Muestra de un vistazo qué podés cursar, qué final te está frenando y cuánto falta para la PPS.

<!-- Agregar una captura: docs/captura.png -->
<!-- ![Captura](docs/captura.png) -->

## Qué hace

- Dibuja las materias y sus correlativas en tres vistas: **Cuadrícula** (por año y cuatrimestre), **Vertical** y **Grafo** automático.
- Calcula la situación real de cada materia a partir de tu avance y la colorea.
- Al hacer click en una materia resalta lo que necesita y lo que habilita, **directo e indirecto** (p. ej. Matemática D: directa Matemática C; indirectas Matemática A y B), y te deja cambiar su estado.
- **Simulador «qué pasa si…»**: probás estados sin guardarlos y ves qué podrías cursar, qué se valida, qué finales se habilitan y cómo cambian el contador de la PPS y el camino crítico. Después descartás o confirmás.
- Cuenta cuántas materias faltan para la **PPS** (13 aprobadas + Inglés).
- Sugiere qué final conviene rendir primero, calcula el camino crítico y las materias que más habilitan.
- **Se adapta al celular**: el panel pasa debajo del mapa, hay una vista vertical angosta y los botones son cómodos para el dedo.
- Botones para **ajustar a pantalla** y **centrar** en la materia elegida; el zoom mínimo se adapta a tu pantalla.
- **Importa tu avance desde el PDF «Plan de estudios» del SIU Guaraní** (botón «Importar PDF del SIU Guaraní»).
- Guarda tu avance en el navegador y permite descargarlo y cargarlo como JSON.

## Estados

Vos cargás uno de estos cinco:

| Estado | Significa |
|---|---|
| Pendiente | Todavía no la cursaste |
| Cursando | La estás cursando |
| Cursada aprobada | Tenés la regularidad; falta el final |
| Promocionada | La promocionaste |
| Aprobada | Final aprobado |

El mapa calcula el resto:

- **Promocionada validada / sin validar**: queda sin validar mientras a alguna correlativa le falte el final.
- **Final habilitado / bloqueado**: podés rendir el final solo si las correlativas ya tienen el suyo.
- **Disponible / bloqueada**: para cursar alcanza con la **cursada** aprobada de las correlativas.

## Cómo usarlo

Requiere Python 3.10 o superior.

```bash
git clone <url-del-repo>
cd mapa-correlativas
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash). En Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py                      # abrir http://127.0.0.1:8050
```

Otros comandos:

```bash
python -m mapa_correlativas        # reporte por consola
pip install -r requirements-dev.txt
pytest                             # tests
mypy mapa_correlativas             # chequeo de tipos
```

## Tu avance

**Desde el SIU Guaraní:** en el autogestión bajá el reporte «Plan de estudios» (PDF) y subilo con el botón *Importar PDF del SIU Guaraní*. Se traduce así: Examen → aprobada, Regularidad → cursada aprobada, Promoción → promocionada, En Curso → cursando. Las materias que el PDF muestra sin estado conservan lo que ya tenías cargado, así que podés marcar a mano las promocionadas sin validar. El PDF se lee en memoria, no se guarda, y no se leen tu nombre ni tu legajo.

- La app arranca con `data/estado_ejemplo.json`. Si existe `data/estado.json` (ignorado por git), usa ese.
- Lo que cambies en la página se guarda en el navegador. Con **Descargar mi avance** y **Cargar avance** lo pasás de un equipo a otro.

## Estructura

```
app.py                      punto de entrada
mapa_correlativas/
  plan.py                   carga y valida el plan (YAML) y arma el grafo
  estado.py                 estados y cálculo de la situación de cada materia
  simulador.py              compara tu situación real con una hipotética («qué pasa si…»)
  importador.py             lee el PDF del SIU Guaraní y lo traduce a estados
  analisis.py               disponibles, frenos, camino crítico, cuellos de botella, correlativas indirectas
  vista.py                  posiciones, colores y estilos del grafo (sin Dash)
  interfaz.py               la web (Dash + Cytoscape)
  rutas.py                  rutas y estado inicial (según MAPA_ESTADO_INICIAL)
  assets/estilos.css        estilos de la página, incluido el diseño para celular
  assets/navegacion.js      JavaScript del navegador: zoom mínimo y botones del mapa
data/
  plan_cdo_2024.yaml        el plan de estudios
  estado_ejemplo.json       avance de ejemplo
tests/
```

La lógica no depende de la interfaz, así que se puede cambiar una sin tocar la otra.

## Publicarlo en Render

El repo ya trae todo lo necesario: `render.yaml`, `.python-version` y `gunicorn` en `requirements.txt`.

1. Subí el proyecto a un repositorio de GitHub (el `.gitignore` deja afuera tu `data/estado.json`).
2. En [Render](https://render.com) → **New → Blueprint**, conectá GitHub y elegí el repositorio.
3. Render lee `render.yaml`, instala las dependencias y arranca con `gunicorn app:server`.
4. Cada `git push` a la rama conectada vuelve a desplegar solo.

Detalles de la versión pública:

- Arranca **vacía** (`MAPA_ESTADO_INICIAL=vacio`): cada persona carga lo suyo y se guarda en su propio navegador, no en el servidor.
- En el plan gratis, la app se duerme tras 15 minutos sin visitas y la primera visita tarda cerca de un minuto en despertarla.
- El PDF del SIU Guaraní viaja al servidor para leerse, pero se procesa en memoria, no se guarda y no se leen el nombre ni el legajo.

Para probarlo localmente como en Render: `MAPA_ESTADO_INICIAL=vacio gunicorn app:server`.

## Usarlo con otra carrera

Todo sale de un archivo YAML. Cada materia lleva sus **correlativas inmediatas**, tal como figuran en el plan:

```yaml
materias:
  - {id: I104, nombre: "Algoritmos y Programación II", anio: 1, semestre: 2,
     area: informatica, tipo: obligatoria, correlativas: [I101]}
```

Al cargarlo se valida que no haya ciclos ni correlativas inexistentes. Las reglas de la PPS están en la sección `reglas` del mismo archivo.

## Pendiente

Exportar el mapa a imagen/PDF/Excel, un chequeo automático en GitHub (tests y `mypy` en cada push) y soporte para otras carreras.

## Licencia

[MIT](LICENSE). Proyecto personal y no oficial, sin vínculo con la UNLP: el plan de estudios se transcribió del plan publicado
por las Facultades de Informática y de Ciencias Económicas, y conviene verificarlo contra la versión vigente.
