"""RP10: un caso positivo y uno negativo por regla de validación (RF-CAT02..07)."""
import unittest

from catalog.errors import ErrorValidacion
from catalog.tests.ejemplos import DOCUMENTAL, PELICULA, SERIE, copia
from catalog.validation import errores_para_publicar, exigir_valido, validar_contenido

ANIO = 2026


def campos(doc):
    return [e["field"] for e in validar_contenido(doc, ANIO)]


def con(doc, **cambios):
    d = copia(doc)
    for k, v in cambios.items():
        if v is ...:
            d.pop(k, None)
        else:
            d[k] = v
    return d


class PositivosTest(unittest.TestCase):
    def test_los_tres_tipos_son_validos(self):
        for doc in (PELICULA, SERIE, DOCUMENTAL):
            self.assertEqual(validar_contenido(doc, ANIO), [], doc["type"])

    def test_atributo_nuevo_no_invalida(self):  # RF-CAT08
        self.assertEqual(campos(con(PELICULA, premios=["India Catalina"], restauradaEn4K=True)), [])

    def test_personaje_y_fuentes_opcionales(self):
        self.assertEqual(campos(con(PELICULA, cast=[{"actorName": "Solo actor"}])), [])
        self.assertEqual(campos(con(DOCUMENTAL, participatingSources=..., interviewees=...)), [])


class ReglasComunesTest(unittest.TestCase):
    """Cada caso: (campo, valor válido, valor inválido)."""

    CASOS = [
        ("title", "T" * 200, "T" * 201),
        ("title", "Un título", ""),
        ("synopsis", "S" * 2000, "S" * 2001),
        ("releaseYear", 1888, 1887),
        ("releaseYear", ANIO + 1, ANIO + 2),  # año máximo: el actual + 1
        ("releaseYear", 2020, "2020a"),
        ("genres", ["Drama"], []),
        ("productionCountries", ["CO", "MX"], ["Colombia"]),
        ("audioLanguages", ["es", "en"], ["esp"]),
        ("subtitleLanguages", [], ["EN"]),
        ("ageRating", 18, 15),
        ("ageRating", 0, True),
        ("coverUrl", "https://cdn.example/a.jpg", "http://cdn.example/a.jpg"),
        ("status", "PUBLISHED", "BORRADO"),
    ]

    def test_positivo_y_negativo_por_regla(self):
        for campo, bueno, malo in self.CASOS:
            with self.subTest(campo=campo, malo=malo):
                self.assertEqual(campos(con(PELICULA, **{campo: bueno})), [])
                self.assertTrue(any(f.startswith(campo) for f in campos(con(PELICULA, **{campo: malo}))))

    def test_obligatorios_comunes(self):
        for campo in ("title", "synopsis", "releaseYear", "genres", "productionCountries", "audioLanguages",
                      "ageRating", "coverUrl"):
            with self.subTest(campo=campo):
                self.assertIn(campo, campos(con(PELICULA, **{campo: ...})))

    def test_tipo_invalido(self):
        self.assertIn("type", campos(con(PELICULA, type="SHORT")))

    def test_nombre_de_atributo_no_permitido(self):
        self.assertTrue(campos(con(PELICULA, **{"$set": 1})))
        self.assertTrue(campos(con(PELICULA, **{"a.b": 1})))

    def test_content_id_debe_ser_uuid(self):
        self.assertEqual(campos(con(PELICULA, _id="c1000000-0000-0000-0000-000000000001")), [])
        self.assertIn("contentId", campos(con(PELICULA, _id="mi-pelicula")))


class ReglasPorTipoTest(unittest.TestCase):  # RF-CAT03, RF-CAT04, RF-CAT06, RF-CAT07
    def test_obligatorios_de_pelicula(self):
        for campo in ("durationMinutes", "directors", "cast"):
            self.assertIn(campo, campos(con(PELICULA, **{campo: ...})))

    def test_obligatorios_de_documental(self):
        for campo in ("durationMinutes", "directors", "topics"):
            self.assertIn(campo, campos(con(DOCUMENTAL, **{campo: ...})))

    def test_obligatorios_de_serie(self):
        self.assertIn("seasons", campos(con(SERIE, seasons=...)))

    def test_duracion_mayor_que_cero(self):
        self.assertEqual(campos(con(PELICULA, durationMinutes=1)), [])
        self.assertIn("durationMinutes", campos(con(PELICULA, durationMinutes=0)))

    def test_actor_obligatorio_en_reparto(self):
        self.assertIn("cast[0].actorName", campos(con(PELICULA, cast=[{"characterName": "Sin actor"}])))

    def test_tipo_de_fuente(self):
        self.assertEqual(campos(con(DOCUMENTAL, participatingSources=[{"name": "X", "kind": "FUENTE"}])), [])
        self.assertIn("participatingSources[0].kind",
                      campos(con(DOCUMENTAL, participatingSources=[{"name": "X", "kind": "EMPRESA"}])))

    def test_solo_las_series_tienen_temporadas(self):
        self.assertIn("seasons", campos(con(PELICULA, seasons=SERIE["seasons"])))
        self.assertIn("seasons", campos(con(DOCUMENTAL, seasons=[])))


class TemporadasYEpisodiosTest(unittest.TestCase):  # RF-CAT05, RF-CAT09
    def test_temporada_repetida(self):
        d = copia(SERIE)
        d["seasons"][1]["seasonNumber"] = 1
        errores = validar_contenido(d, ANIO)
        self.assertIn({"field": "seasons[1].seasonNumber", "reason": "Temporada 1 repetida"}, errores)

    def test_episodio_repetido_en_la_temporada(self):
        d = copia(SERIE)
        d["seasons"][0]["episodes"][1]["episodeNumber"] = 1
        errores = validar_contenido(d, ANIO)
        self.assertIn({"field": "seasons[0].episodes[1].episodeNumber",
                       "reason": "Episodio 1 repetido en la temporada 1"}, errores)

    def test_mismo_numero_de_episodio_en_otra_temporada_es_valido(self):
        # S1E1 y S2E1 conviven (SERIE ya los tiene).
        self.assertEqual(validar_contenido(SERIE, ANIO), [])

    def test_episode_id_repetido_en_la_serie(self):
        d = copia(SERIE)
        d["seasons"][1]["episodes"][0]["episodeId"] = d["seasons"][0]["episodes"][0]["episodeId"]
        self.assertIn("seasons[1].episodes[0].episodeId", campos(d))

    def test_numeros_desde_uno(self):
        d = copia(SERIE)
        d["seasons"][0]["seasonNumber"] = 0
        d["seasons"][1]["episodes"][0]["episodeNumber"] = 0
        f = campos(d)
        self.assertIn("seasons[0].seasonNumber", f)
        self.assertIn("seasons[1].episodes[0].episodeNumber", f)

    def test_campos_de_episodio(self):
        d = copia(SERIE)
        del d["seasons"][0]["episodes"][0]["title"]
        d["seasons"][0]["episodes"][1]["durationMinutes"] = -5
        f = campos(d)
        self.assertIn("seasons[0].episodes[0].title", f)
        self.assertIn("seasons[0].episodes[1].durationMinutes", f)


class ExigirYPublicarTest(unittest.TestCase):
    def test_exigir_valido_lanza_lista_de_errores(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            exigir_valido(con(PELICULA, ageRating=15, genres=[]), ANIO)
        self.assertEqual({e["field"] for e in ctx.exception.errores}, {"ageRating", "genres"})
        self.assertEqual(ctx.exception.status_http, 400)

    def test_serie_sin_episodios_no_se_publica(self):
        self.assertEqual(errores_para_publicar(SERIE), [])
        vacia = con(SERIE, seasons=[{"seasonNumber": 1, "description": "", "episodes": []}])
        self.assertEqual(validar_contenido(vacia, ANIO), [])  # se puede guardar como borrador
        self.assertTrue(errores_para_publicar(vacia))


if __name__ == "__main__":
    unittest.main()
