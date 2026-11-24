import unittest
from collections import Counter

import mongomock

from catalog import benchmark, seed
from catalog.schema import ESQUEMA_CONTENTS
from catalog.tests.evaluador_esquema import es_valido
from catalog.validation import validar_contenido


class SemillaTest(unittest.TestCase):
    def setUp(self):
        self.col = mongomock.MongoClient().db.contents

    def test_demo_con_ids_fijos_y_compatibles_con_visualizacion(self):
        seed.cargar_demo(self.col)
        self.assertEqual(sorted(d["_id"] for d in self.col.find()), seed.IDS_DEMO)
        # Lo que usan las pruebas de Samuel (scripts/prueba_*.py y semilla_mongo.py).
        peli = self.col.find_one({"_id": "c1000000-0000-0000-0000-000000000001"})
        self.assertEqual((peli["type"], peli["status"], peli["ageRating"]), ("MOVIE", "PUBLISHED", 7))
        self.assertEqual(self.col.find_one({"_id": seed._id(2)})["ageRating"], 18)
        self.assertEqual(self.col.find_one({"_id": seed._id(4)})["status"], "RETIRED")
        serie = self.col.find_one({"_id": seed._id(3)})
        self.assertEqual(serie["seasons"][0]["episodes"][0]["episodeId"], "e1000000-0000-0000-0000-000000000001")
        self.assertEqual(len(serie["seasons"]), 2)

    def test_demo_cumple_esquema_y_validacion(self):
        for content_id, estado, datos in seed.DEMO:
            doc = seed.documento_demo(content_id, estado, datos)
            self.assertTrue(es_valido(doc, ESQUEMA_CONTENTS), content_id)

    def test_volumen_valido_variado_y_determinista(self):
        docs = list(seed.generar_volumen(300, semilla=7))
        for d in docs:
            self.assertEqual(validar_contenido(d, seed.ANIO_REFERENCIA), [])
            self.assertTrue(es_valido(d, ESQUEMA_CONTENTS))
        tipos = Counter(d["type"] for d in docs)
        self.assertEqual(set(tipos), {"MOVIE", "SERIES", "DOCUMENTARY"})
        self.assertTrue(any(len(d.get("seasons", [])) > 1 for d in docs))
        self.assertEqual({d["status"] for d in docs}, {"PUBLISHED", "DRAFT", "RETIRED"})
        self.assertEqual([d["_id"] for d in docs[:5]], [d["_id"] for d in seed.generar_volumen(5, semilla=7)])

    def test_cargar_total_y_repetir_sin_duplicar(self):
        r = seed.cargar(self.col, total=40)
        self.assertEqual((r["demo"], r["insertados"], self.col.count_documents({})), (6, 34, 40))
        r = seed.cargar(self.col, total=40)
        self.assertEqual((r["insertados"], r["existentes"], self.col.count_documents({})), (0, 34, 40))


class BenchmarkTest(unittest.TestCase):
    EXPLAIN = {
        "queryPlanner": {"winningPlan": {"queryPlan": {
            "stage": "LIMIT", "inputStage": {"stage": "FETCH", "inputStage": {
                "stage": "IXSCAN", "indexName": "ix_contents_busqueda"}}}}},
        "executionStats": {"nReturned": 20, "totalKeysExamined": 25, "totalDocsExamined": 20,
                           "executionTimeMillis": 1},
    }

    def test_resumir_plan(self):
        r = benchmark.resumir_plan(self.EXPLAIN)
        self.assertEqual(r["plan"], "LIMIT → FETCH → IXSCAN(ix_contents_busqueda)")
        self.assertEqual((r["totalKeysExamined"], r["totalDocsExamined"]), (25, 20))

    def test_mediana(self):
        self.assertEqual(benchmark.mediana([5, 1, 3]), 3)
        self.assertEqual(benchmark.mediana([]), 0.0)

    def test_reporte_en_dos_columnas_con_conteo(self):
        base = {"consulta": "Prefijo", "filtro": {"status": "PUBLISHED"}, "params": {"page": 1, "page_size": 20},
                "totalItems": 100, "nReturned": 20, "totalKeysExamined": 0, "totalDocsExamined": 50000,
                "executionTimeMillis": 40}
        mediciones = [base | {"fase": "antes", "plan": "SORT → COLLSCAN", "mediana_ms": 80.0},
                      base | {"fase": "después", "plan": "LIMIT → IXSCAN", "mediana_ms": 3.0}]
        info = {"fecha": "2026-11-24", "documentos": 50000, "publicados": 42500, "repeticiones": 15,
                "version": "8.0"}
        texto = benchmark.generar_reporte(mediciones, info)
        self.assertIn("| Consulta utilizada | Resultado obtenido |", texto)
        self.assertIn("**50000**", texto)
        self.assertIn("cumple el límite de 500 ms", texto)
        self.assertEqual(texto.count("\n| **Prefijo**"), 2)


if __name__ == "__main__":
    unittest.main()
