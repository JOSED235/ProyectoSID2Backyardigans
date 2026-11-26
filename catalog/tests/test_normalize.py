import re
import unittest

from catalog.normalize import (codigo_idioma, codigo_pais, entero, escapar_prefijo, limpiar_cadena,
                               limpiar_lista, normalizar_texto)


class NormalizarTextoTest(unittest.TestCase):
    def test_quita_tildes_mayusculas_y_espacios(self):
        self.assertEqual(normalizar_texto("  El  Páramo   Infinito "), "el paramo infinito")

    def test_quita_dieresis_y_enie_queda_como_n(self):
        self.assertEqual(normalizar_texto("Pingüino Niño"), "pinguino nino")

    def test_none_es_cadena_vacia(self):
        self.assertEqual(normalizar_texto(None), "")


class LimpiezaTest(unittest.TestCase):
    def test_limpiar_cadena_solo_afecta_texto(self):
        self.assertEqual(limpiar_cadena("  a   b "), "a b")
        self.assertEqual(limpiar_cadena(5), 5)

    def test_limpiar_lista_quita_vacios_y_repetidos(self):
        self.assertEqual(limpiar_lista([" Drama", "Drama ", "", "Comedia"]), ["Drama", "Comedia"])

    def test_limpiar_lista_deja_igual_lo_que_no_es_lista(self):
        self.assertEqual(limpiar_lista("Drama"), "Drama")

    def test_codigos_iso(self):
        self.assertEqual(codigo_pais(" co"), "CO")
        self.assertEqual(codigo_idioma("ES "), "es")

    def test_entero(self):
        self.assertEqual(entero("2024"), 2024)
        self.assertEqual(entero(48.0), 48)
        self.assertEqual(entero("dos mil"), "dos mil")
        self.assertIs(entero(True), True)


class PrefijoTest(unittest.TestCase):
    def test_prefijo_anclado_y_escapado(self):
        patron = escapar_prefijo("Él (1")
        self.assertEqual(patron, "^el\\ \\(1")
        self.assertTrue(re.match(patron, "el (1980)"))
        self.assertFalse(re.match(patron, "del (1980)"))


if __name__ == "__main__":
    unittest.main()
