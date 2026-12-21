"""Punto de entrada: `python app.py` (local) o `gunicorn app:server` (despliegue)."""
from mapa_correlativas.interfaz import crear_app

app = crear_app()
server = app.server

if __name__ == "__main__":
    app.run(debug=True)
