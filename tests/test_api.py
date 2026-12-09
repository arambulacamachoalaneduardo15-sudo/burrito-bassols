"""Configuración de producción, errores JSON, protecciones de ruta y chat con Gemini simulado."""
import os
import unittest
from unittest import mock

from tests.helpers import BaseApp, H, cargar_app
import tempfile


class ConfiguracionProduccion(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.sqlite = os.path.join(self._tmp.name, "p.db")

    def test_sin_secret_key_en_produccion_no_arranca(self):
        with self.assertRaises(RuntimeError) as cm:
            cargar_app(SQLITE_PATH=self.sqlite, PERMITIR_SQLITE_EN_PRODUCCION="1")
        self.assertIn("SECRET_KEY", str(cm.exception))

    def test_sin_app_env_se_trata_como_produccion(self):
        with self.assertRaises(RuntimeError):
            cargar_app(SQLITE_PATH=self.sqlite)

    def test_sin_database_url_en_produccion_no_arranca(self):
        with self.assertRaises(RuntimeError) as cm:
            cargar_app(SECRET_KEY="k" * 40, SQLITE_PATH=self.sqlite)
        self.assertIn("DATABASE_URL", str(cm.exception))

    def test_sqlite_en_produccion_solo_con_permiso_explicito(self):
        m = cargar_app(SECRET_KEY="k" * 40, SQLITE_PATH=self.sqlite, PERMITIR_SQLITE_EN_PRODUCCION="1")
        self.assertTrue(m.PRODUCCION)

    def test_cookie_secure_en_produccion(self):
        m = cargar_app(SECRET_KEY="k" * 40, SQLITE_PATH=self.sqlite, PERMITIR_SQLITE_EN_PRODUCCION="1")
        self.assertTrue(m.app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(m.app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(m.app.config["SESSION_COOKIE_SAMESITE"], "Lax")
        r = m.app.test_client().post("/api/registro", headers=H, base_url="https://localhost",
                                     json={"email": "a@correo.com", "password": "secreto123", "acepto": True})
        self.assertEqual(r.status_code, 201)
        self.assertIn("Secure", r.headers["Set-Cookie"])

    def test_desarrollo_usa_clave_de_desarrollo_y_cookie_sin_secure(self):
        m = cargar_app(APP_ENV="development", SQLITE_PATH=self.sqlite)
        self.assertFalse(m.PRODUCCION)
        self.assertFalse(m.app.config["SESSION_COOKIE_SECURE"])

    def test_la_clave_no_aparece_en_los_logs(self):
        with self.assertLogs("app", level="WARNING") as logs:
            cargar_app(SECRET_KEY="clave-ultra-secreta-123", SQLITE_PATH=self.sqlite, PERMITIR_SQLITE_EN_PRODUCCION="1")
        self.assertNotIn("clave-ultra-secreta-123", "\n".join(logs.output))

    def test_la_clave_de_sesion_es_estable_entre_reinicios(self):
        env = dict(SECRET_KEY="k" * 40, SQLITE_PATH=self.sqlite, PERMITIR_SQLITE_EN_PRODUCCION="1")
        a = cargar_app(**env)
        cookie = a.app.test_client().post("/api/registro", headers=H, json={
            "email": "a@correo.com", "password": "secreto123", "acepto": True}, base_url="https://localhost"
        ).headers["Set-Cookie"].split(";")[0]
        b = cargar_app(**env)                      # "reinicio" del servidor
        c = b.app.test_client()
        c.set_cookie("session", cookie.split("=", 1)[1], domain="localhost")
        self.assertEqual(c.get("/api/yo", headers=H, base_url="https://localhost").get_json()["usuario"]["email"],
                         "a@correo.com")


class ErroresJSON(BaseApp):
    def test_404_api(self):
        r = self.c.get("/api/no-existe")
        self.assertEqual(r.status_code, 404)
        self.assertTrue(r.is_json)
        self.assertIn("error", r.get_json())

    def test_404_pagina_no_es_json(self):
        self.assertFalse(self.c.get("/no-existe").is_json)

    def test_405(self):
        r = self.c.get("/api/login")
        self.assertEqual(r.status_code, 405)
        self.assertIn("error", r.get_json())

    def test_json_invalido_400(self):
        self.registrar()
        r = self.c.put("/api/datos", headers=H, content_type="application/json", data="{no es json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["codigo"], "json_invalido")

    def test_cuerpo_que_no_es_objeto_400(self):
        self.registrar()
        for cuerpo in ("[1,2,3]", '"texto"', "5", "null"):
            r = self.c.put("/api/datos", headers=H, content_type="application/json", data=cuerpo)
            self.assertEqual(r.status_code, 400, cuerpo)

    def test_sin_content_type_json_415(self):
        self.registrar()
        r = self.c.put("/api/datos", headers=H, data='{"datos": {}}', content_type="text/plain")
        self.assertEqual(r.status_code, 415)
        self.assertIn("error", r.get_json())

    def test_solicitud_demasiado_grande_413(self):
        self.registrar()
        r = self.c.put("/api/datos", headers=H, content_type="application/json",
                       data='{"datos": {"m": [{"n": "' + "x" * (200 * 1024) + '"}]}}')
        self.assertEqual(r.status_code, 413)
        self.assertIn("error", r.get_json())

    def test_falta_cabecera_403(self):
        r = self.c.post("/api/logout")
        self.assertEqual(r.status_code, 403)
        self.assertIn("error", r.get_json())

    def test_error_interno_500_no_filtra_detalles(self):
        self.registrar()
        with mock.patch.object(self.m, "leer_datos", side_effect=ValueError("secreto-interno-xyz")):
            with self.assertLogs("app", level="ERROR"):
                r = self.c.get("/api/yo", headers=H)
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("secreto-interno-xyz", r.get_data(as_text=True))
        self.assertNotIn("Traceback", r.get_data(as_text=True))

    def test_base_caida_503(self):
        self.registrar()
        with mock.patch.object(self.m, "_conectar", side_effect=self.m.sqlite3.OperationalError("no abre")):
            with self.assertLogs("app", level="ERROR"):
                r = self.c.get("/api/yo", headers=H)
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.get_json()["codigo"], "base_no_disponible")

    def test_api_sin_cache(self):
        self.assertEqual(self.c.get("/api/yo", headers=H).headers["Cache-Control"], "no-store")


class OrigenYSalud(BaseApp):
    def test_origen_ajeno_403(self):
        r = self.c.post("/api/logout", headers={**H, "Origin": "https://sitio-malo.example"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.get_json()["codigo"], "origen_no_permitido")

    def test_mismo_origen_pasa(self):
        r = self.c.post("/api/logout", headers={**H, "Origin": "http://localhost"})
        self.assertEqual(r.status_code, 200)

    def test_origen_extra_configurable(self):
        m = cargar_app(APP_ENV="development", SQLITE_PATH=self.m.SQLITE_PATH, ORIGENES_PERMITIDOS="mi-dominio.mx")
        r = m.app.test_client().post("/api/logout", headers={**H, "Origin": "https://mi-dominio.mx"})
        self.assertEqual(r.status_code, 200)

    def test_healthz(self):
        r = self.c.get("/healthz")
        self.assertEqual((r.status_code, r.get_json()), (200, {"ok": True, "db": True}))

    def test_healthz_con_base_caida(self):
        with mock.patch.object(self.m, "_conectar", side_effect=self.m.sqlite3.OperationalError("x")):
            with self.assertLogs("app", level="ERROR"):
                r = self.c.get("/healthz")
        self.assertEqual(r.status_code, 503)

    def test_la_base_se_recupera_si_fallo_al_arrancar(self):
        self.m._esquema["listo"] = False
        self.assertEqual(self.registrar().status_code, 201)


class Chat(BaseApp):
    def chat(self, historial, **kw):
        return self.c.post("/api/chat", json={"history": historial}, **kw)

    def test_mensaje_valido(self):
        with mock.patch.object(self.m, "llamar_gemini", return_value=("¡Hola!", None, 200)) as g:
            r = self.chat([{"role": "user", "text": "hola"}])
        self.assertEqual((r.status_code, r.get_json()), (200, {"reply": "¡Hola!"}))
        self.assertEqual(g.call_args[0][0]["contents"][0]["parts"][0]["text"], "hola")

    def test_entradas_invalidas_400(self):
        for h in ([], [{"role": "model", "text": "x"}], [{"role": "user", "text": "  "}], [None], "hola", 5, {"a": 1}):
            with self.subTest(h=repr(h)):
                self.assertEqual(self.chat(h).status_code, 400)

    def test_sin_json_o_con_json_raro(self):
        self.assertEqual(self.c.post("/api/chat", data="hola", content_type="text/plain").status_code, 415)
        self.assertEqual(self.c.post("/api/chat", data="[1]", content_type="application/json").status_code, 400)
        self.assertEqual(self.c.post("/api/chat", data="{x", content_type="application/json").status_code, 400)

    def test_error_de_gemini_se_reporta_en_json(self):
        with mock.patch.object(self.m, "llamar_gemini", return_value=(None, "Google tiene mucha demanda.", 502)):
            r = self.chat([{"role": "user", "text": "hola"}])
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.get_json()["error"], "Google tiene mucha demanda.")

    def test_respuesta_vacia_de_gemini(self):
        with mock.patch.object(self.m, "llamar_gemini", return_value=("", None, 200)):
            r = self.chat([{"role": "user", "text": "hola"}])
        self.assertIn("reformular", r.get_json()["reply"])

    def test_limite_por_ip_429(self):
        self.m.LIMITE_POR_IP = 2
        with mock.patch.object(self.m, "llamar_gemini", return_value=("ok", None, 200)):
            codigos = [self.chat([{"role": "user", "text": "hola"}]).status_code for _ in range(3)]
        self.assertEqual(codigos, [200, 200, 429])

    def test_limite_diario_429(self):
        self.m.LIMITE_DIARIO = 1
        with mock.patch.object(self.m, "llamar_gemini", return_value=("ok", None, 200)):
            self.chat([{"role": "user", "text": "hola"}])
            r = self.chat([{"role": "user", "text": "otra"}])
        self.assertEqual((r.status_code, r.get_json()["codigo"]), (429, "limite_diario"))

    def test_peticion_invalida_no_gasta_cuota(self):
        self.m.LIMITE_POR_IP = 1
        self.chat([])
        with mock.patch.object(self.m, "llamar_gemini", return_value=("ok", None, 200)):
            self.assertEqual(self.chat([{"role": "user", "text": "hola"}]).status_code, 200)


class Asesor(BaseApp):
    def test_sin_calificaciones_400(self):
        self.registrar()
        r = self.c.post("/api/analizar", headers=H)
        self.assertEqual(r.status_code, 400)

    def test_analisis_valido_y_privacidad(self):
        self.registrar(email="privado@correo.com", nombre="Nombre Secreto")
        self.guardar({"m": [{"n": "Mate", "p": "Prof Secreto", "s": "Salon9", "c": 5}]})
        respuesta = '{"resumen": "Vas bien", "prioridades": [{"materia": "Mate", "motivo": "5", "accion": "repasar"}], ' \
                    '"plan_semanal": [{"dia": "Lunes", "actividad": "ejercicios"}], "animo": "¡Tú puedes!"}'
        with mock.patch.object(self.m, "llamar_gemini", return_value=(respuesta, None, 200)) as g:
            r = self.c.post("/api/analizar", headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["analisis"]["prioridades"][0]["materia"], "Mate")
        enviado = str(g.call_args[0][0])
        for secreto in ("privado@correo.com", "Nombre Secreto", "Prof Secreto", "Salon9"):
            self.assertNotIn(secreto, enviado)
        self.assertIn(self.m.hoy_mx(), enviado)

    def test_respuesta_de_ia_mal_formada_502(self):
        self.registrar()
        self.guardar({"m": [{"n": "Mate", "c": 5}]})
        for malo in ("no es json", "[1,2]", ""):
            with mock.patch.object(self.m, "llamar_gemini", return_value=(malo, None, 200)):
                self.assertEqual(self.c.post("/api/analizar", headers=H).status_code, 502, malo)

    def test_campos_de_ia_con_tipos_raros_no_rompen(self):
        self.registrar()
        self.guardar({"m": [{"n": "Mate", "c": 5}]})
        raro = '{"resumen": 5, "prioridades": "x", "plan_semanal": [1, {"dia": 7}], "animo": null}'
        with mock.patch.object(self.m, "llamar_gemini", return_value=(raro, None, 200)):
            r = self.c.post("/api/analizar", headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["analisis"]["prioridades"], [])


if __name__ == "__main__":
    unittest.main()
