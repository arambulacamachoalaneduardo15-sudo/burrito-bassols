"""Utilidades de prueba: carga app.py desde cero con el entorno que cada prueba necesite."""
import importlib
import logging
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAVES = ("APP_ENV", "SECRET_KEY", "DATABASE_URL", "SQLITE_PATH", "COOKIE_SECURE", "GEMINI_API_KEY",
          "PERMITIR_SQLITE_EN_PRODUCCION", "ORIGENES_PERMITIDOS", "LIMITE_POR_IP", "LIMITE_DIARIO", "LIMITE_AUTH")
H = {"X-Requested-With": "StudyHub"}          # cabecera que envía la página (defensa CSRF)


def cargar_app(**env):
    """Importa app.py de nuevo con ese entorno. Devuelve el módulo."""
    for k in CLAVES:
        os.environ.pop(k, None)
    for k, v in env.items():
        os.environ[k] = str(v)
    if RAIZ not in sys.path:
        sys.path.insert(0, RAIZ)
    sys.modules.pop("app", None)
    logging.getLogger("app").propagate = False
    return importlib.import_module("app")


class BaseApp(unittest.TestCase):
    """Cada prueba recibe una app nueva en modo desarrollo con SQLite temporal."""
    env = {}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = {"APP_ENV": "development", "SQLITE_PATH": os.path.join(self._tmp.name, "t.db"),
                "GEMINI_API_KEY": "clave-falsa"}
        base.update(self.env)
        self.m = cargar_app(**base)
        self.m.app.config["TESTING"] = False        # que se ejecuten los manejadores de error reales
        self.c = self.m.app.test_client()

    def registrar(self, email="a@correo.com", password="secreto123", client=None, nombre="Ana"):
        return (client or self.c).post("/api/registro", headers=H,
                                       json={"email": email, "password": password, "nombre": nombre, "acepto": True})

    def guardar(self, datos, client=None):
        return (client or self.c).put("/api/datos", headers=H, json={"datos": datos})
