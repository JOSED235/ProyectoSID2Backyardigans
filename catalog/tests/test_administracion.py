"""RF-CAT01..09 sobre mongomock: crear, actualizar, publicar, retirar, atributos e ids."""
import unittest
from datetime import datetime, timedelta, timezone

import mongomock

from catalog.errors import (ConflictoConcurrencia, ErrorValidacion, EstadoInvalido, IdReutilizado,
                            NoEncontrado)
from catalog.services import Catalogo
from catalog.tests.ejemplos import DOCUMENTAL, PELICULA, SERIE, copia

SERVIDOR = ("_id", "status", "createdAt", "titleSearch")


def entrada(doc):
    """Lo que enviaría el administrador: sin campos del servidor ni episodeId."""
    d = {k: v for k, v in copia(doc).items() if k not in SERVIDOR}
    for t in d.get("seasons", []):
        for e in t["episodes"]:
            e.pop("episodeId")
    return d


class Reloj:
    def __init__(self):
        self.t = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        self.t += timedelta(seconds=1)
        return self.t


class AdministracionTest(unittest.TestCase):
    def setUp(self):
        self.col = mongomock.MongoClient().db.contents
        self.cat = Catalogo(self.col, reloj=Reloj())

    def test_crear_queda_en_borrador_con_ids_del_servidor(self):
        doc = self.cat.crear(entrada(SERIE))
        self.assertEqual(doc["status"], "DRAFT")
        self.assertRegex(doc["_id"], r"^[0-9a-f-]{36}$")
        ids = [e["episodeId"] for t in doc["seasons"] for e in t["episodes"]]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(doc["titleSearch"], "la ruta del cafe")
        self.assertIsNotNone(self.col.find_one({"_id": doc["_id"]}))

    def test_crear_normaliza_la_entrada(self):
        datos = entrada(PELICULA) | {"title": "  Otra   película ", "productionCountries": ["co"],
                                     "audioLanguages": ["ES", "es"], "releaseYear": "2024", "type": "movie"}
        doc = self.cat.crear(datos)
        self.assertEqual((doc["title"], doc["productionCountries"], doc["audioLanguages"], doc["releaseYear"]),
                         ("Otra película", ["CO"], ["es"], 2024))

    def test_crear_invalido_no_guarda(self):
        with self.assertRaises(ErrorValidacion):
            self.cat.crear(entrada(PELICULA) | {"ageRating": 15})
        self.assertEqual(self.col.count_documents({}), 0)

    def test_crear_con_temporada_repetida_no_guarda(self):  # RF-CAT05
        datos = entrada(SERIE)
        datos["seasons"][1]["seasonNumber"] = 1
        with self.assertRaises(ErrorValidacion) as ctx:
            self.cat.crear(datos)
        self.assertIn("Temporada 1 repetida", ctx.exception.mensaje)
        self.assertEqual(self.col.count_documents({}), 0)

    def test_el_cliente_no_envia_ids(self):  # RF-CAT09
        with self.assertRaises(ErrorValidacion):
            self.cat.crear(entrada(PELICULA) | {"_id": "11111111-1111-4111-8111-111111111111"})
        with self.assertRaises(ErrorValidacion):
            self.cat.crear(entrada(PELICULA) | {"contentId": "x"})
        with self.assertRaises(ErrorValidacion):
            self.cat.crear(entrada(SERIE) | {"seasons": copia(SERIE)["seasons"]})

    def test_content_id_retirado_no_se_reutiliza(self):  # RF-CAT09
        doc = self.cat.crear(entrada(PELICULA))
        self.cat.retirar(doc["_id"])
        with self.assertRaises(IdReutilizado) as ctx:
            self.cat.crear(entrada(DOCUMENTAL), content_id=doc["_id"])
        self.assertEqual(ctx.exception.status_http, 409)
        self.assertEqual(self.col.find_one({"_id": doc["_id"]})["type"], "MOVIE")

    def test_publicar_y_retirar_sin_borrar(self):  # RF-CAT01
        doc = self.cat.crear(entrada(PELICULA))
        publicado = self.cat.publicar(doc["_id"])
        self.assertEqual(publicado["status"], "PUBLISHED")
        self.assertIn("publishedAt", publicado)
        retirado = self.cat.retirar(doc["_id"])
        self.assertEqual(retirado["status"], "RETIRED")
        self.assertIn("retiredAt", self.col.find_one({"_id": doc["_id"]}))
        self.assertEqual(self.col.count_documents({}), 1)

    def test_transiciones_invalidas(self):
        doc = self.cat.crear(entrada(PELICULA))
        self.cat.publicar(doc["_id"])
        with self.assertRaises(EstadoInvalido):
            self.cat.publicar(doc["_id"])
        self.cat.retirar(doc["_id"])
        for accion in (self.cat.retirar, self.cat.publicar):
            with self.assertRaises(EstadoInvalido):
                accion(doc["_id"])
        with self.assertRaises(EstadoInvalido):
            self.cat.actualizar(doc["_id"], {"synopsis": "x"})

    def test_serie_sin_episodios_no_se_publica(self):
        datos = entrada(SERIE) | {"seasons": [{"seasonNumber": 1, "description": "Vacía", "episodes": []}]}
        doc = self.cat.crear(datos)
        with self.assertRaises(ErrorValidacion):
            self.cat.publicar(doc["_id"])

    def test_no_existe(self):
        for accion in (self.cat.publicar, self.cat.retirar, self.cat.obtener):
            with self.assertRaises(NoEncontrado):
                accion("no-existe")

    def test_actualizar_campos_y_titulo_de_busqueda(self):
        doc = self.cat.crear(entrada(PELICULA))
        nuevo = self.cat.actualizar(doc["_id"], {"title": "Árbol de Navidad", "subtitleLanguages": None})
        self.assertEqual(nuevo["titleSearch"], "arbol de navidad")
        self.assertNotIn("subtitleLanguages", self.col.find_one({"_id": doc["_id"]}))

    def test_actualizar_no_cambia_tipo_ni_quita_obligatorios(self):
        doc = self.cat.crear(entrada(PELICULA))
        with self.assertRaises(ErrorValidacion):
            self.cat.actualizar(doc["_id"], {"type": "SERIES"})
        with self.assertRaises(ErrorValidacion):
            self.cat.actualizar(doc["_id"], {"directors": None})
        with self.assertRaises(ErrorValidacion):
            self.cat.actualizar(doc["_id"], {"status": "PUBLISHED"})

    def test_actualizar_episodios_conserva_y_retira_ids(self):  # RF-CAT09
        doc = self.cat.crear(entrada(SERIE))
        temporadas = copia(doc["seasons"])
        quitado = temporadas[1]["episodes"].pop()["episodeId"]
        temporadas[0]["episodes"].append({"episodeNumber": 3, "title": "Nuevo", "synopsis": "", "durationMinutes": 30})
        nuevo = self.cat.actualizar(doc["_id"], {"seasons": temporadas})
        ids = [e["episodeId"] for t in nuevo["seasons"] for e in t["episodes"]]
        self.assertNotIn(quitado, ids)
        self.assertEqual(nuevo["retiredEpisodeIds"], [quitado])
        # El id quitado no se puede reasignar a otro episodio.
        temporadas = copia(nuevo["seasons"])
        temporadas[1]["episodes"].append({"episodeId": quitado, "episodeNumber": 9, "title": "Otro",
                                          "synopsis": "", "durationMinutes": 20})
        with self.assertRaises(IdReutilizado):
            self.cat.actualizar(doc["_id"], {"seasons": temporadas})

    def test_episode_id_de_otra_serie_se_rechaza(self):  # RF-CAT09
        a = self.cat.crear(entrada(SERIE))
        b = self.cat.crear(entrada(SERIE))
        temporadas = copia(b["seasons"])
        temporadas[0]["episodes"][0]["episodeId"] = a["seasons"][0]["episodes"][0]["episodeId"]
        with self.assertRaises(IdReutilizado):
            self.cat.actualizar(b["_id"], {"seasons": temporadas})

    def test_actualizar_con_episodio_repetido_no_guarda(self):  # RF-CAT05
        doc = self.cat.crear(entrada(SERIE))
        temporadas = copia(doc["seasons"])
        temporadas[0]["episodes"][1]["episodeNumber"] = 1
        with self.assertRaises(ErrorValidacion):
            self.cat.actualizar(doc["_id"], {"seasons": temporadas})
        self.assertEqual(self.col.find_one({"_id": doc["_id"]})["seasons"][0]["episodes"][1]["episodeNumber"], 2)

    def test_atributo_nuevo_sin_migrar_los_demas(self):  # RF-CAT08, RNF11
        a = self.cat.crear(entrada(PELICULA))
        b = self.cat.crear(entrada(DOCUMENTAL))
        antes_b = self.col.find_one({"_id": b["_id"]})
        self.cat.agregar_atributo(a["_id"], "premios", [{"nombre": "India Catalina", "anio": 2025}])
        self.assertEqual(self.col.find_one({"_id": a["_id"]})["premios"][0]["anio"], 2025)
        self.assertEqual(self.col.find_one({"_id": b["_id"]}), antes_b)  # 0 documentos migrados
        self.assertEqual(self.col.count_documents({"premios": {"$exists": True}}), 1)

    def test_atributo_con_nombre_invalido_o_protegido(self):
        a = self.cat.crear(entrada(PELICULA))
        for nombre in ("$set", "a.b", "1abc", "status", "titleSearch"):
            with self.assertRaises(ErrorValidacion):
                self.cat.agregar_atributo(a["_id"], nombre, 1)

    def test_conflicto_de_concurrencia(self):
        doc = self.cat.crear(entrada(PELICULA))
        leido = self.cat.obtener(doc["_id"])
        self.cat.actualizar(doc["_id"], {"synopsis": "Primero"})
        with self.assertRaises(ConflictoConcurrencia):
            self.cat._reemplazar(leido, dict(leido, synopsis="Segundo"))
        self.assertEqual(self.col.find_one({"_id": doc["_id"]})["synopsis"], "Primero")

    def test_documento_sin_updated_at_se_puede_editar(self):
        # Documentos cargados por otros scripts (semilla de visualización) no tienen updatedAt.
        d = copia(PELICULA)
        d["status"] = "PUBLISHED"
        self.col.insert_one(d)
        self.assertEqual(self.cat.actualizar(d["_id"], {"synopsis": "Editada"})["synopsis"], "Editada")


if __name__ == "__main__":
    unittest.main()
