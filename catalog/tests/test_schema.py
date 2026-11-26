import json
import unittest

import mongomock

from catalog import setup_db
from catalog.schema import ESQUEMA_CONTENTS, REQUERIDOS_COMUNES, REQUERIDOS_POR_TIPO, TIPOS, validador
from catalog.tests.ejemplos import DOCUMENTAL, PELICULA, SERIE, copia
from catalog.tests.evaluador_esquema import es_valido


def _buscar_clave(obj, clave):
    if isinstance(obj, dict):
        if clave in obj:
            yield obj[clave]
        for v in obj.values():
            yield from _buscar_clave(v, clave)
    elif isinstance(obj, list):
        for v in obj:
            yield from _buscar_clave(v, clave)


class EstructuraEsquemaTest(unittest.TestCase):
    def test_validador_envuelve_json_schema(self):
        self.assertEqual(validador(), {"$jsonSchema": ESQUEMA_CONTENTS})
        json.dumps(validador())  # serializable para createCollection

    def test_one_of_con_una_rama_por_tipo(self):
        ramas = ESQUEMA_CONTENTS["oneOf"]
        self.assertEqual([r["properties"]["type"]["enum"] for r in ramas], [[t] for t in TIPOS])
        for rama, tipo in zip(ramas, TIPOS):
            self.assertEqual(rama["required"], list(REQUERIDOS_POR_TIPO[tipo]))

    def test_campos_comunes_obligatorios(self):
        self.assertEqual(ESQUEMA_CONTENTS["required"], list(REQUERIDOS_COMUNES))

    def test_permite_atributos_adicionales_en_todo_el_esquema(self):
        # RF-CAT08 / RNF11: ningún nivel prohíbe campos nuevos.
        self.assertNotIn(False, list(_buscar_clave(ESQUEMA_CONTENTS, "additionalProperties")))


class EvaluacionEsquemaTest(unittest.TestCase):
    def test_acepta_un_ejemplo_por_tipo(self):
        for doc in (PELICULA, SERIE, DOCUMENTAL):
            self.assertTrue(es_valido(doc, ESQUEMA_CONTENTS), doc["type"])

    def test_acepta_atributo_nuevo(self):
        doc = copia(PELICULA)
        doc["premios"] = [{"nombre": "India Catalina", "anio": 2025}]
        self.assertTrue(es_valido(doc, ESQUEMA_CONTENTS))

    def test_rechaza_campo_comun_faltante(self):
        doc = copia(PELICULA)
        del doc["coverUrl"]
        self.assertFalse(es_valido(doc, ESQUEMA_CONTENTS))

    def test_rechaza_campo_de_tipo_faltante(self):
        for doc, campo in ((PELICULA, "cast"), (SERIE, "seasons"), (DOCUMENTAL, "topics")):
            d = copia(doc)
            del d[campo]
            self.assertFalse(es_valido(d, ESQUEMA_CONTENTS), campo)

    def test_rechaza_clasificacion_tipo_y_estado_fuera_del_enum(self):
        for campo, valor in (("ageRating", 15), ("type", "SHORT"), ("status", "BORRADO")):
            d = copia(PELICULA)
            d[campo] = valor
            self.assertFalse(es_valido(d, ESQUEMA_CONTENTS), campo)

    def test_rechaza_pelicula_con_temporadas(self):
        d = copia(PELICULA)
        d["seasons"] = []
        self.assertFalse(es_valido(d, ESQUEMA_CONTENTS))

    def test_rechaza_formatos(self):
        casos = (("coverUrl", "http://inseguro"), ("productionCountries", ["col"]),
                 ("audioLanguages", ["ES"]), ("genres", []), ("releaseYear", 1500), ("title", ""))
        for campo, valor in casos:
            d = copia(PELICULA)
            d[campo] = valor
            self.assertFalse(es_valido(d, ESQUEMA_CONTENTS), campo)

    def test_rechaza_fuente_de_documental_con_tipo_invalido(self):
        d = copia(DOCUMENTAL)
        d["participatingSources"] = [{"name": "X", "kind": "EMPRESA"}]
        self.assertFalse(es_valido(d, ESQUEMA_CONTENTS))


class SetupDbTest(unittest.TestCase):
    def setUp(self):
        self.db = mongomock.MongoClient().db

    def test_indices_con_nombre_y_unico_parcial_para_episodios(self):
        coleccion = self.db.contents
        setup_db.crear_indices(coleccion)
        info = coleccion.index_information()
        for nombre in setup_db.NOMBRES_INDICES:
            self.assertIn(nombre, info)
        self.assertTrue(info["ux_contents_episode_id"]["unique"])

    def test_borrar_indices_conserva_id(self):
        coleccion = self.db.contents
        coleccion.insert_one({"_id": "x", "title": "X"})
        setup_db.crear_indices(coleccion)
        setup_db.borrar_indices(coleccion)
        self.assertEqual(list(coleccion.index_information()), ["_id_"])

    def test_rellena_title_search_solo_donde_falta(self):
        coleccion = self.db.contents
        coleccion.insert_many([
            {"_id": "a", "title": "Sombras en la Noche"},
            {"_id": "b", "title": "Ya tiene", "titleSearch": "ya tiene"},
        ])
        self.assertEqual(setup_db.rellenar_titulo_busqueda(coleccion), 1)
        self.assertEqual(coleccion.find_one({"_id": "a"})["titleSearch"], "sombras en la noche")
        self.assertEqual(setup_db.rellenar_titulo_busqueda(coleccion), 0)


if __name__ == "__main__":
    unittest.main()
