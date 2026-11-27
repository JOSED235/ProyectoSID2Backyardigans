"""RF-BUS01..05 y métodos para visualización, sobre mongomock con los 6 contenidos demo."""
import unittest

import mongomock

from catalog import seed
from catalog.errors import NoEncontrado, ParametroInvalido
from catalog.services import Catalogo


class BusquedaTest(unittest.TestCase):
    def setUp(self):
        self.col = mongomock.MongoClient().db.contents
        seed.cargar_demo(self.col)
        self.cat = Catalogo(self.col)

    def titulos(self, **kw):
        kw.setdefault("max_age_rating", 18)
        return [i["title"] for i in self.cat.buscar(**kw)["items"]]

    def test_prefijo_sin_tildes_ni_mayusculas(self):  # RF-BUS01
        self.assertEqual(self.titulos(q="PARAMO"), ["Páramos que respiran"])
        self.assertEqual(self.titulos(q="el pár"), ["El páramo infinito"])
        self.assertEqual(self.titulos(q="ruta"), [])  # prefijo, no palabra interna

    def test_caracteres_especiales_no_rompen_la_consulta(self):
        self.assertEqual(self.titulos(q=".*"), [])
        self.assertEqual(self.titulos(q="("), [])

    def test_estructura_del_resultado(self):  # RF-BUS01, RF-BUS03
        r = self.cat.buscar(18, q="la ruta")
        self.assertEqual(set(r), {"items", "page", "pageSize", "totalItems", "totalPages"})
        self.assertEqual(r["items"][0], {"contentId": seed._id(3), "title": "La ruta del café", "type": "SERIES",
                                         "releaseYear": 2023,
                                         "coverUrl": "https://via.placeholder.com/300x450?text=Ruta+Cafe",
                                         "ageRating": 12})

    def test_solo_publicados_y_clasificacion_permitida(self):  # RF-BUS04
        todos = self.titulos()
        self.assertNotIn("Voces del Magdalena", todos)  # RETIRED
        self.assertEqual(len(todos), 5)
        self.assertNotIn("Sombras en la noche", self.titulos(max_age_rating=16))
        self.assertEqual(self.titulos(max_age_rating=0), ["Páramos que respiran"])

    def test_clasificacion_del_perfil_invalida(self):
        with self.assertRaises(ParametroInvalido):
            self.cat.buscar(15)

    def test_filtros_combinables(self):  # RF-BUS02
        self.assertEqual(self.titulos(tipo="series"), ["La ruta del café", "Selva adentro"])
        self.assertEqual(self.titulos(genero="Aventura"), ["El páramo infinito", "Selva adentro"])
        self.assertEqual(self.titulos(tipo="SERIES", genero="Aventura"), ["Selva adentro"])
        self.assertEqual(self.titulos(anio=2023), ["La ruta del café", "Sombras en la noche"])
        self.assertEqual(self.titulos(idioma="ES", anio="2025", tipo="DOCUMENTARY"), ["Páramos que respiran"])
        self.assertEqual(self.titulos(idioma="fr"), [])

    def test_opciones_de_los_menus_solo_de_lo_publicado(self):
        o = self.cat.opciones_filtro(18)
        self.assertIn("Aventura", o["generos"])
        self.assertIn("es", o["idiomas"])
        self.assertEqual(o["anios"], sorted(o["anios"], reverse=True))
        cero = self.cat.opciones_filtro(0)  # solo "Páramos que respiran"
        self.assertEqual(cero["anios"], [2025])
        for opcion in cero["generos"]:
            self.assertTrue(self.titulos(max_age_rating=0, genero=opcion))

    def test_filtros_invalidos(self):
        for kw in ({"tipo": "SHORT"}, {"idioma": "esp"}, {"anio": "dos mil"}, {"q": "x" * 101}):
            with self.assertRaises(ParametroInvalido, msg=kw):
                self.cat.buscar(18, **kw)

    def test_paginacion(self):  # RF-BUS03
        p1 = self.cat.buscar(18, page=1, page_size=2)
        p3 = self.cat.buscar(18, page=3, page_size=2)
        self.assertEqual((p1["totalItems"], p1["totalPages"], len(p1["items"])), (5, 3, 2))
        self.assertEqual(len(p3["items"]), 1)
        vistos = [i["contentId"] for p in (1, 2, 3) for i in self.cat.buscar(18, page=p, page_size=2)["items"]]
        self.assertEqual(len(set(vistos)), 5)  # sin repetidos ni faltantes entre páginas
        self.assertEqual(self.cat.buscar(18, page=9)["items"], [])
        self.assertEqual(self.cat.buscar(18)["pageSize"], 20)

    def test_paginacion_fuera_de_rango(self):
        for kw in ({"page": 0}, {"page_size": 51}, {"page_size": 0}, {"page": "uno"}):
            with self.assertRaises(ParametroInvalido, msg=kw):
                self.cat.buscar(18, **kw)

    def test_detalle_de_serie_ordenado(self):  # RF-BUS05
        # Se guardan desordenadas para comprobar que el detalle las ordena.
        doc = self.col.find_one({"_id": seed._id(5)})
        doc["seasons"].reverse()
        doc["seasons"][0]["episodes"].reverse()
        self.col.replace_one({"_id": doc["_id"]}, doc)
        detalle = self.cat.detalle_serie(seed._id(5), 16)
        self.assertEqual([t["seasonNumber"] for t in detalle["seasons"]], [1, 2, 3])
        self.assertEqual([e["episodeNumber"] for e in detalle["seasons"][2]["episodes"]], [1, 2, 3])
        self.assertEqual(set(detalle["seasons"][0]["episodes"][0]),
                         {"episodeId", "episodeNumber", "title", "synopsis", "durationMinutes"})

    def test_detalle_de_serie_404(self):  # RF-BUS05
        casos = ((seed._id(1), 18),   # no es serie
                 (seed._id(5), 12),   # clasificación 16 > 12
                 ("no-existe", 18))
        for content_id, max_age in casos:
            with self.assertRaises(NoEncontrado):
                self.cat.detalle_serie(content_id, max_age)
        self.cat.retirar(seed._id(3))
        with self.assertRaises(NoEncontrado):
            self.cat.detalle_serie(seed._id(3), 18)

    def test_detalle_general(self):
        d = self.cat.detalle(seed._id(6), 0)
        self.assertEqual(d["contentId"], seed._id(6))
        self.assertNotIn("_id", d)
        self.assertNotIn("titleSearch", d)
        self.assertEqual(d["premios"][0]["anio"], 2025)


class MetodosParaVisualizacionTest(unittest.TestCase):
    def setUp(self):
        self.col = mongomock.MongoClient().db.contents
        seed.cargar_demo(self.col)
        self.cat = Catalogo(self.col)

    def test_get_playable_pelicula(self):
        p = self.cat.get_playable(seed._id(1))
        self.assertEqual((p["type"], p["status"], p["durationSeconds"], p["episodeId"]), ("MOVIE", "PUBLISHED", 95 * 60, None))

    def test_get_playable_episodio(self):
        p = self.cat.get_playable(seed._id(3), seed._ep(3))
        self.assertEqual((p["seasonNumber"], p["episodeNumber"], p["episodeTitle"], p["durationSeconds"]),
                         (2, 1, "Puerto", 50 * 60))

    def test_get_playable_casos_sin_resultado(self):
        self.assertIsNone(self.cat.get_playable("no-existe"))
        self.assertIsNone(self.cat.get_playable(seed._id(3)))  # serie sin episodio
        self.assertIsNone(self.cat.get_playable(seed._id(3), seed._ep(99)))

    def test_get_playable_informa_retirados(self):  # quien llama decide (RF-VIS11)
        self.assertEqual(self.cat.get_playable(seed._id(4))["status"], "RETIRED")

    def test_get_summaries(self):
        r = self.cat.get_summaries([seed._id(1), seed._id(4), "no-existe", seed._id(1)])
        self.assertEqual(set(r), {seed._id(1), seed._id(4)})
        self.assertEqual(r[seed._id(4)]["status"], "RETIRED")
        self.assertEqual(self.cat.get_summaries([]), {})


if __name__ == "__main__":
    unittest.main()
