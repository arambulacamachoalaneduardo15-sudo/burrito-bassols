"""Validación de calificaciones, datos de StudyHub e historial del chat."""
import json
import unittest

from tests.helpers import BaseApp, H


class Calificaciones(BaseApp):
    def test_validas(self):
        f = self.m._calificacion
        self.assertEqual(f(8), 8.0)
        self.assertEqual(f(0), 0.0)
        self.assertEqual(f(10), 10.0)
        self.assertEqual(f("7.5"), 7.5)
        self.assertEqual(f(" 9 "), 9.0)

    def test_vacias_son_sin_calificacion(self):
        for v in (None, "", "   "):
            self.assertIsNone(self.m._calificacion(v))

    def test_invalidas_se_rechazan(self):
        invalidas = [float("nan"), float("inf"), float("-inf"), "nan", "inf", "-inf", "1e999", "abc", "8,5",
                     -0.1, 10.1, 11, 1000, "11", True, False, [], {}, [8], 10 ** 400]
        for v in invalidas:
            with self.subTest(v=repr(v)[:30]):
                with self.assertRaises(self.m.ErrorAPI) as cm:
                    self.m._calificacion(v)
                self.assertEqual(cm.exception.estado, 400)


class DatosStudyHub(BaseApp):
    def test_estructura_valida(self):
        d = self.m.limpiar_datos({"m": [{"n": "Cálculo", "p": "Pérez", "s": "A1", "c": 8.5}],
                                  "t": [{"t": "Tarea 1", "m": "Cálculo", "f": "2026-11-20", "d": False}],
                                  "e": [{"t": "Parcial", "m": "Cálculo", "f": "2026-12-01", "g": "Límites"}],
                                  "s": 3, "car": 2, "campo_raro": "se descarta"})
        self.assertEqual(d["m"][0]["c"], 8.5)
        self.assertEqual(d["s"], 3)
        self.assertEqual(d["car"], 2)
        self.assertNotIn("campo_raro", d)

    def test_campos_ausentes_son_listas_vacias(self):
        self.assertEqual(self.m.limpiar_datos({}), {"m": [], "t": [], "e": [], "s": 0})

    def test_materia_sin_calificacion(self):
        d = self.m.limpiar_datos({"m": [{"n": "Química", "c": None}]})
        self.assertIsNone(d["m"][0]["c"])

    def test_tipos_incorrectos(self):
        malos = [[], "texto", 5, None,
                 {"m": "abc"}, {"m": 5}, {"m": {"a": 1}}, {"t": "x"}, {"e": 7},
                 {"m": ["x"]}, {"m": [None]}, {"m": [[1]]},
                 {"m": [{"n": {"a": 1}}]}, {"m": [{"n": ["x"]}]}, {"m": [{"n": True}]},
                 {"t": [{"t": "x", "d": "si"}]}, {"t": [{"t": "x", "d": 5}]},
                 {"s": "abc"}, {"s": -1}, {"s": 1.5}, {"s": True}, {"s": 10 ** 7},
                 {"car": 99}, {"car": "x"},
                 {"m": [{"n": "x", "c": 11}]}, {"m": [{"n": "x", "c": float("nan")}]}]
        for d in malos:
            with self.subTest(d=repr(d)[:50]):
                with self.assertRaises(self.m.ErrorAPI) as cm:
                    self.m.limpiar_datos(d)
                self.assertEqual(cm.exception.estado, 400)

    def test_fechas(self):
        ok = self.m.limpiar_datos({"t": [{"t": "x", "f": "2026-02-28"}, {"t": "y", "f": ""}, {"t": "z"}]})
        self.assertEqual([t["f"] for t in ok["t"]], ["2026-02-28", "", ""])
        for f in ("2026-02-30", "28/02/2026", "mañana", "2026-2-3", "20261120"):
            with self.subTest(f=f):
                with self.assertRaises(self.m.ErrorAPI):
                    self.m.limpiar_datos({"e": [{"t": "x", "f": f}]})

    def test_limite_de_registros(self):
        n = self.m.MAX_REGISTROS
        self.m.limpiar_datos({"t": [{"t": "x"}] * n})                      # justo en el límite: pasa
        with self.assertRaises(self.m.ErrorAPI):
            self.m.limpiar_datos({"t": [{"t": "x"}] * (n + 1)})

    def test_textos_largos_se_recortan(self):
        d = self.m.limpiar_datos({"m": [{"n": "x" * 500}]})
        self.assertEqual(len(d["m"][0]["n"]), 80)

    def test_datos_antiguos_siguen_funcionando(self):
        """Formato anterior: sin 'car', 'd' como 0/1, 's' ausente."""
        d = self.m.limpiar_datos({"m": [{"n": "Física", "p": "", "s": "", "c": 7}],
                                  "t": [{"t": "Lab", "m": "Física", "f": "2026-10-01", "d": 1}], "e": []})
        self.assertIs(d["t"][0]["d"], True)
        self.assertNotIn("car", d)


class RutaDatos(BaseApp):
    def test_nan_en_json_crudo_se_rechaza(self):
        """json.loads de Python acepta NaN/Infinity: la validación debe frenarlos."""
        self.registrar()
        for literal in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(literal=literal):
                r = self.c.put("/api/datos", headers=H, content_type="application/json",
                               data='{"datos":{"m":[{"n":"Mate","c":%s}]}}' % literal)
                self.assertEqual(r.status_code, 400)
                self.assertIn("error", r.get_json())

    def test_rechazo_no_borra_datos_guardados(self):
        self.registrar()
        self.assertEqual(self.guardar({"m": [{"n": "Mate", "c": 9}]}).status_code, 200)
        self.assertEqual(self.guardar({"m": [{"n": "Mate", "c": 99}]}).status_code, 400)
        datos = self.c.get("/api/yo", headers=H).get_json()["datos"]
        self.assertEqual(datos["m"][0]["c"], 9.0)

    def test_ida_y_vuelta(self):
        self.registrar()
        d = {"m": [{"n": "Mate", "p": "Luis", "s": "B2", "c": 8.0}],
             "t": [{"t": "Ej", "m": "Mate", "f": "2026-11-21", "d": True}],
             "e": [{"t": "P1", "m": "Mate", "f": "2026-12-02", "g": "Derivadas"}], "s": 4, "car": 1}
        self.assertEqual(self.guardar(d).status_code, 200)
        self.assertEqual(self.c.get("/api/yo", headers=H).get_json()["datos"], d)


class HistorialChat(BaseApp):
    def test_formato_gemini(self):
        h = self.m._clean_history([{"role": "user", "text": " hola "}, {"role": "model", "text": "¡Huélum!"},
                                   {"role": "user", "text": "¿qué es un límite?"}])
        self.assertEqual([x["role"] for x in h], ["user", "model", "user"])
        self.assertEqual(h[0]["parts"], [{"text": "hola"}])

    def test_ignora_elementos_mal_formados(self):
        h = self.m._clean_history([None, 5, "texto", [], {"role": "admin", "text": "x"}, {"role": "user"},
                                   {"role": "user", "text": 123}, {"role": "user", "text": "   "},
                                   {"role": "model", "text": "suelto"}, {"role": "user", "text": "válido"}])
        self.assertEqual(h, [{"role": "user", "parts": [{"text": "válido"}]}])

    def test_limites(self):
        largo = [{"role": "user" if i % 2 == 0 else "model", "text": "x" * 5000} for i in range(60)]
        h = self.m._clean_history(largo)
        self.assertLessEqual(len(h), self.m.MAX_TURNS)
        self.assertTrue(all(len(x["parts"][0]["text"]) <= self.m.MAX_CHARS for x in h))

    def test_empieza_con_usuario_y_une_turnos_repetidos(self):
        h = self.m._clean_history([{"role": "model", "text": "a"}, {"role": "user", "text": "b"},
                                   {"role": "user", "text": "c"}])
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]["parts"][0]["text"], "b\nc")

    def test_no_lista_se_rechaza(self):
        for raw in ("hola", 5, {"role": "user"}):
            with self.assertRaises(self.m.ErrorAPI):
                self.m._clean_history(raw)
        self.assertEqual(self.m._clean_history(None), [])


class Fechas(BaseApp):
    def test_hoy_mx_formato_y_zona(self):
        from datetime import datetime, timezone
        h = self.m.hoy_mx()
        self.assertRegex(h, r"^\d{4}-\d{2}-\d{2}$")
        # a las 02:00 UTC todavía es "ayer" en México (UTC-6)
        falso = datetime(2026, 11, 21, 2, 0, tzinfo=timezone.utc).astimezone(self.m.TZ_MX)
        self.assertEqual(falso.strftime("%Y-%m-%d"), "2026-11-20")

    def test_ahora_iso_es_utc_y_compatible(self):
        s = self.m.ahora_iso()
        self.assertRegex(s, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00$")


if __name__ == "__main__":
    unittest.main()
