"""Cuentas: registro, sesión, contraseñas, eliminación y aislamiento entre usuarios."""
import unittest

from tests.helpers import BaseApp, H


class Registro(BaseApp):
    def test_registro_correcto_abre_sesion(self):
        r = self.registrar()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["usuario"], {"email": "a@correo.com", "nombre": "Ana"})
        self.assertEqual(self.c.get("/api/yo", headers=H).get_json()["usuario"]["email"], "a@correo.com")

    def test_correo_se_normaliza(self):
        self.registrar(email="  Ana@Correo.COM ")
        self.assertEqual(self.registrar(email="ana@correo.com").status_code, 409)

    def test_correo_duplicado_409(self):
        self.registrar()
        r = self.registrar(client=self.m.app.test_client())
        self.assertEqual(r.status_code, 409)
        self.assertIn("error", r.get_json())

    def test_validaciones_400(self):
        casos = [{"email": "no-es-correo", "password": "secreto123", "acepto": True},
                 {"email": "a@correo.com", "password": "corta", "acepto": True},
                 {"email": "a@correo.com", "password": "x" * 129, "acepto": True},
                 {"email": "a@correo.com", "password": "secreto123"},
                 {"email": "a@correo.com", "password": "secreto123", "acepto": "si"},
                 {"email": ["a@correo.com"], "password": "secreto123", "acepto": True},
                 {"email": "a@correo.com", "password": 12345678, "acepto": True},
                 {"email": "a@correo.com", "password": {"x": 1}, "acepto": True},
                 {"email": "a@correo.com", "password": "secreto123", "nombre": 5, "acepto": True},
                 {}]
        for body in casos:
            with self.subTest(body=str(body)[:60]):
                self.assertEqual(self.c.post("/api/registro", headers=H, json=body).status_code, 400)

    def test_contrasena_guardada_con_hash(self):
        self.registrar(password="secreto123")
        with self.m.db() as con:
            h = self.m.run(con, "SELECT pass_hash FROM usuarios").fetchone()[0]
        self.assertNotIn("secreto123", h)
        self.assertTrue(h.startswith(("scrypt:", "pbkdf2:")))

    def test_limite_de_intentos_429(self):
        self.m.LIMITE_AUTH = 3
        codigos = [self.c.post("/api/login", headers=H, json={"email": "x@y.com", "password": "mala-clave"}).status_code
                   for _ in range(5)]
        self.assertEqual(codigos[:3], [401, 401, 401])
        self.assertEqual(codigos[3:], [429, 429])


class Login(BaseApp):
    def setUp(self):
        super().setUp()
        self.registrar(password="secreto123")
        self.c.post("/api/logout", headers=H)

    def test_login_correcto(self):
        r = self.c.post("/api/login", headers=H, json={"email": "A@correo.com", "password": "secreto123"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["usuario"]["nombre"], "Ana")

    def test_contrasena_incorrecta_y_correo_inexistente_dan_el_mismo_mensaje(self):
        a = self.c.post("/api/login", headers=H, json={"email": "a@correo.com", "password": "otra-clave"})
        b = self.c.post("/api/login", headers=H, json={"email": "nadie@correo.com", "password": "otra-clave"})
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.get_json()["error"], b.get_json()["error"])

    def test_login_con_tipos_invalidos_400(self):
        for body in ({"email": 5, "password": "x"}, {"email": "a@correo.com", "password": ["x"]}):
            self.assertEqual(self.c.post("/api/login", headers=H, json=body).status_code, 400)

    def test_login_reemplaza_la_sesion_anterior(self):
        otro = self.m.app.test_client()
        self.registrar(email="b@correo.com", client=otro, nombre="Beto")
        r = otro.post("/api/login", headers=H, json={"email": "a@correo.com", "password": "secreto123"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(otro.get("/api/yo", headers=H).get_json()["usuario"]["email"], "a@correo.com")


class SesionYLogout(BaseApp):
    def test_sin_sesion(self):
        self.assertEqual(self.c.get("/api/yo", headers=H).get_json(), {"usuario": None, "datos": None})

    def test_logout_cierra_sesion(self):
        self.registrar()
        self.assertEqual(self.c.post("/api/logout", headers=H).status_code, 200)
        self.assertIsNone(self.c.get("/api/yo", headers=H).get_json()["usuario"])
        r = self.guardar({"m": []})
        self.assertEqual(r.status_code, 401)

    def test_rutas_protegidas_sin_sesion_401(self):
        self.assertEqual(self.c.put("/api/datos", headers=H, json={"datos": {}}).status_code, 401)
        self.assertEqual(self.c.delete("/api/cuenta", headers=H).status_code, 401)
        self.assertEqual(self.c.post("/api/analizar", headers=H).status_code, 401)

    def test_cookie_de_sesion_httponly_samesite(self):
        r = self.registrar()
        cookie = r.headers.get("Set-Cookie", "")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertIn("Expires=", cookie)        # sesión permanente (30 días)

    def test_sesion_de_cuenta_borrada_deja_de_valer(self):
        self.registrar()
        with self.m.db() as con:
            self.m.run(con, "DELETE FROM usuarios")
        self.assertIsNone(self.c.get("/api/yo", headers=H).get_json()["usuario"])


class EliminarCuenta(BaseApp):
    def test_borra_cuenta_y_datos(self):
        self.registrar()
        self.guardar({"m": [{"n": "Mate", "c": 9}]})
        self.assertEqual(self.c.delete("/api/cuenta", headers=H).status_code, 200)
        with self.m.db() as con:
            self.assertEqual(self.m.run(con, "SELECT COUNT(*) FROM usuarios").fetchone()[0], 0)
            self.assertEqual(self.m.run(con, "SELECT COUNT(*) FROM datos").fetchone()[0], 0)
        r = self.c.post("/api/login", headers=H, json={"email": "a@correo.com", "password": "secreto123"})
        self.assertEqual(r.status_code, 401)

    def test_no_toca_a_otros_usuarios(self):
        otro = self.m.app.test_client()
        self.registrar()
        self.registrar(email="b@correo.com", client=otro, nombre="Beto")
        self.guardar({"m": [{"n": "A", "c": 6}]})
        self.guardar({"m": [{"n": "B", "c": 10}]}, client=otro)
        self.c.delete("/api/cuenta", headers=H)
        self.assertEqual(otro.get("/api/yo", headers=H).get_json()["datos"]["m"][0]["n"], "B")


class Aislamiento(BaseApp):
    def test_cada_usuario_ve_solo_sus_datos(self):
        otro = self.m.app.test_client()
        self.registrar()
        self.registrar(email="b@correo.com", client=otro, nombre="Beto")
        self.guardar({"m": [{"n": "Solo de Ana", "c": 7}]})
        self.guardar({"m": [{"n": "Solo de Beto", "c": 9}]}, client=otro)
        self.assertEqual(self.c.get("/api/yo", headers=H).get_json()["datos"]["m"][0]["n"], "Solo de Ana")
        self.assertEqual(otro.get("/api/yo", headers=H).get_json()["datos"]["m"][0]["n"], "Solo de Beto")

    def test_la_respuesta_publica_no_filtra_hash(self):
        r = self.registrar().get_data(as_text=True)
        self.assertNotIn("hash", r.lower())
        self.assertNotIn("scrypt", r)


if __name__ == "__main__":
    unittest.main()
