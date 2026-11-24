"""Comparación antes y después de los índices del catálogo (RNF09, RNF10, RP19).

Uso (con el volumen cargado: python -m catalog.seed --total 50000):
    python -m catalog.benchmark --repeticiones 15 --salida docs/resultados_mongodb.md

Para cada consulta:
  1. "antes": quita los índices del catálogo (deja _id_), toma explain("executionStats") y mide
     la mediana de la búsqueda paginada completa (conteo + página) con Catalogo.buscar.
  2. "después": crea los índices de setup_db y repite.
Siempre deja los índices creados al terminar, aunque falle.
"""
import argparse
import statistics
import sys
import time
from datetime import datetime, timezone

from catalog import setup_db
from catalog.services import Catalogo

# (nombre, parámetros de Catalogo.buscar). El perfil de prueba tiene maxAgeRating 16.
CONSULTAS = [
    ("Búsqueda por prefijo de título", {"max_age_rating": 16, "q": "la", "page": 1, "page_size": 20}),
    ("Prefijo + filtros combinados", {"max_age_rating": 16, "q": "el", "tipo": "SERIES", "genero": "Drama",
                                      "idioma": "es", "page": 1, "page_size": 20}),
    ("Navegación por tipo y año, página 3", {"max_age_rating": 18, "tipo": "MOVIE", "anio": 2020,
                                             "page": 3, "page_size": 20}),
]
LIMITE_RNF10_MS = 500


def mediana(valores):
    return statistics.median(valores) if valores else 0.0


def _etapas(plan):
    """Etapas del plan ganador de arriba abajo, con el índice usado: ['LIMIT', 'FETCH', 'IXSCAN(ix_...)']."""
    if plan is None:
        return []
    if "queryPlan" in plan:  # motor SBE (MongoDB 7+)
        plan = plan["queryPlan"]
    nombre = plan.get("stage", "?")
    if plan.get("indexName"):
        nombre += f"({plan['indexName']})"
    hijos = []
    if "inputStage" in plan:
        hijos = [plan["inputStage"]]
    elif "inputStages" in plan:
        hijos = plan["inputStages"]
    resultado = [nombre]
    for h in hijos:
        resultado += _etapas(h)
    return resultado


def resumir_plan(explain):
    stats = explain.get("executionStats", {})
    return {
        "plan": " → ".join(_etapas(explain.get("queryPlanner", {}).get("winningPlan"))),
        "nReturned": stats.get("nReturned"),
        "totalKeysExamined": stats.get("totalKeysExamined"),
        "totalDocsExamined": stats.get("totalDocsExamined"),
        "executionTimeMillis": stats.get("executionTimeMillis"),
    }


def explicar(db, filtro, page, page_size):
    comando = {"find": setup_db.COLECCION, "filter": filtro, "sort": {"titleSearch": 1, "_id": 1},
               "skip": (page - 1) * page_size, "limit": page_size}
    return db.command("explain", comando, verbosity="executionStats")


def medir(catalogo, params, repeticiones):
    tiempos = []
    resultado = None
    catalogo.buscar(**_args_buscar(params))  # calentamiento
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        resultado = catalogo.buscar(**_args_buscar(params))
        tiempos.append((time.perf_counter() - t0) * 1000)
    return mediana(tiempos), resultado


def _args_buscar(params):
    return dict(params)


def ejecutar(db, repeticiones):
    coleccion = db[setup_db.COLECCION]
    catalogo = Catalogo(coleccion)
    mediciones = []
    try:
        for fase, preparar in (("antes", setup_db.borrar_indices), ("después", setup_db.crear_indices)):
            preparar(coleccion)
            for nombre, params in CONSULTAS:
                filtro = Catalogo.filtro_busqueda(params["max_age_rating"], params.get("q"), params.get("tipo"),
                                                  params.get("genero"), params.get("idioma"), params.get("anio"))
                plan = resumir_plan(explicar(db, filtro, params["page"], params["page_size"]))
                ms, resultado = medir(catalogo, params, repeticiones)
                mediciones.append({"consulta": nombre, "fase": fase, "filtro": filtro, "params": params,
                                   "mediana_ms": ms, "totalItems": resultado["totalItems"], **plan})
    finally:
        setup_db.crear_indices(coleccion)
    return mediciones


def _codigo(texto):
    return "`" + str(texto).replace("|", "\\|") + "`"


def generar_reporte(mediciones, info):
    """Markdown con dos columnas, «Consulta utilizada» y «Resultado obtenido»."""
    lineas = [
        "# Resultados de MongoDB: índices del catálogo antes y después (RNF09, RNF10)",
        "",
        f"Generado con `python -m catalog.benchmark` el {info['fecha']}.",
        f"Documentos en `contents`: **{info['documentos']}** ({info['publicados']} publicados). "
        f"Repeticiones por medición: {info['repeticiones']} (se informa la mediana, tras una ejecución de calentamiento).",
        f"Servidor: MongoDB {info.get('version', '?')}.",
        "",
        "El tiempo medido es el de `Catalogo.buscar` completo: `count_documents` + página ordenada.",
        "",
        "| Consulta utilizada | Resultado obtenido |",
        "|---|---|",
    ]
    for m in mediciones:
        consulta = (f"**{m['consulta']}** ({m['fase']} de los índices)<br>"
                    f"{_codigo(m['filtro'])}<br>sort {_codigo({'titleSearch': 1, '_id': 1})}, "
                    f"página {m['params']['page']} de {m['params']['page_size']}")
        resultado = (f"Plan: {_codigo(m['plan'])}<br>"
                     f"Claves examinadas: {m['totalKeysExamined']} · documentos examinados: {m['totalDocsExamined']} · "
                     f"devueltos: {m['nReturned']} · executionTimeMillis: {m['executionTimeMillis']}<br>"
                     f"Total de resultados: {m['totalItems']} · **mediana {m['mediana_ms']:.1f} ms**")
        lineas.append(f"| {consulta} | {resultado} |")

    despues = [m for m in mediciones if m["fase"] == "después"]
    peor = max((m["mediana_ms"] for m in despues), default=0)
    cumple = "cumple" if despues and peor < LIMITE_RNF10_MS else "NO cumple"
    lineas += [
        "",
        f"**RNF10:** con índices, la búsqueda paginada más lenta tardó {peor:.1f} ms (mediana): "
        f"{cumple} el límite de {LIMITE_RNF10_MS} ms con {info['documentos']} documentos.",
        "",
        "Índices usados (ver `catalog/setup_db.py` y `docs/modelo_documental.md`):",
        "",
    ]
    lineas += [f"- `{nombre}`: `{dict(claves)}`" for nombre, claves, _ in setup_db.INDICES]
    return "\n".join(lineas) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mide las consultas del catálogo antes y después de los índices.")
    parser.add_argument("--repeticiones", type=int, default=15)
    parser.add_argument("--salida", default="docs/resultados_mongodb.md")
    args = parser.parse_args(argv)

    from catalog.conexion import RAIZ, obtener_db
    db = obtener_db()
    coleccion = db[setup_db.COLECCION]
    info = {
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "documentos": coleccion.count_documents({}),
        "publicados": coleccion.count_documents({"status": "PUBLISHED"}),
        "repeticiones": args.repeticiones,
        "version": db.client.server_info().get("version"),
    }
    if info["documentos"] < 1000:
        print("Aviso: hay menos de 1000 documentos; cargue el volumen con python -m catalog.seed --total 50000.")
    mediciones = ejecutar(db, args.repeticiones)
    salida = RAIZ / args.salida
    salida.write_text(generar_reporte(mediciones, info), encoding="utf-8")
    for m in mediciones:
        print(f"{m['fase']:8} {m['consulta']:40} {m['mediana_ms']:8.1f} ms  {m['plan']}")
    print(f"Reporte: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
