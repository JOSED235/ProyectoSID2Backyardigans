"""Prueba de validadores $jsonSchema para las colecciones de visualización.

Verifica para cada colección (my_list, viewing_sessions, viewing_progress):
  1. Que el validador existe efectivamente en MongoDB.
  2. Inserción de documentos válidos.
  3. Rechazo de documentos con campos obligatorios faltantes.
  4. Rechazo de tipos de datos incorrectos.
  5. Rechazo de estados no permitidos (enum).
  6. Rechazo de valores numéricos negativos inválidos.
  7. Rechazo de actualizaciones que incumplan el esquema.

Los rechazos son generados por MongoDB (WriteError con código 121),
no por validaciones de Django.

Las pruebas crean únicamente documentos propios con identificadores únicos
prefijados con 'schema-test-' y los eliminan al finalizar.

Ejecutar dentro de Docker:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_validadores_mongo.py"
"""

import uuid
from datetime import datetime, timezone

import pymongo

from cineconecta.mongo import db

PREFIJO = "schema-test"
UTC = timezone.utc

# IDs de prueba únicos para no colisionar con datos reales ni entre ejecuciones.
# Todos los documentos de prueba usan _id explícito (string) para que la
# limpieza en finally sea determinista aunque la ejecución falle a mitad.
RUN_ID = str(uuid.uuid4())[:8]       # sufijo de esta ejecución (8 chars)

ML_ID = f"{PREFIJO}-ml-{RUN_ID}"
SID = f"{PREFIJO}-vs1-{RUN_ID}"
SID2 = f"{PREFIJO}-vs2-{RUN_ID}"
VP1_ID = f"{PREFIJO}-vp1-{RUN_ID}"
VP2_ID = f"{PREFIJO}-vp2-{RUN_ID}"

CID = f"{PREFIJO}-cid-{RUN_ID}"
CID_VP1 = f"{PREFIJO}-cvp1-{RUN_ID}"
CID_VP2 = f"{PREFIJO}-cvp2-{RUN_ID}"

ahora = datetime.now(UTC)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

errores_globales = []


def ok(msg):
    print(f"  ✔ {msg}")


def fallo_esperado(collection_name, operation, exc):
    """Verifica que el rechazo proviene de MongoDB (código 121 = SchemaViolation)."""
    if not isinstance(exc, pymongo.errors.WriteError):
        errores_globales.append(
            f"{collection_name}/{operation}: excepción inesperada {type(exc).__name__}: {exc}"
        )
        print(f"  ✗ {operation}: error inesperado ({type(exc).__name__}): {exc}")
        return
    code = exc.details.get("code") if exc.details else None
    if code == 121:
        ok(f"{operation}: rechazado por MongoDB (código 121 — Document failed validation).")
    else:
        errores_globales.append(
            f"{collection_name}/{operation}: WriteError pero código {code}, esperado 121"
        )
        print(f"  ✗ {operation}: WriteError con código {code} (esperado 121).")


def insertar_valido(col, doc, label):
    res = col.insert_one(doc)
    ok(f"{label}: documento válido insertado (_id={doc.get('_id', res.inserted_id)}).")
    return doc.get("_id") or res.inserted_id


def debe_rechazar(col, collection_name, operation, doc):
    doc = dict(doc)
    doc["_id"] = f"{PREFIJO}-{RUN_ID}-{uuid.uuid4()}"
    ids_a_limpiar[collection_name].append(doc["_id"])
    try:
        col.insert_one(doc)
        errores_globales.append(f"{collection_name}/{operation}: insertó un documento inválido.")
        print(f"  ✗ {operation}: el documento inválido fue aceptado (debería rechazarse).")
    except pymongo.errors.WriteError as exc:
        fallo_esperado(collection_name, operation, exc)


def debe_rechazar_update(col, collection_name, operation, filtro, update):
    try:
        col.update_one(filtro, update)
        errores_globales.append(f"{collection_name}/{operation}: update inválido fue aceptado.")
        print(f"  ✗ {operation}: el update inválido fue aceptado (debería rechazarse).")
    except pymongo.errors.WriteError as exc:
        fallo_esperado(collection_name, operation, exc)


ids_a_limpiar = {
    "my_list": [ML_ID],
    "viewing_sessions": [SID, SID2],
    "viewing_progress": [VP1_ID, VP2_ID],
}

# ---------------------------------------------------------------------------
# Limpieza previa: elimina documentos de este RUN_ID si quedaron de una ejecución
# interrumpida. Protege contra DuplicateKeyError por _id.
# ---------------------------------------------------------------------------
for nombre, lista_ids in ids_a_limpiar.items():
    db[nombre].delete_many({"_id": {"$in": lista_ids}})


# ---------------------------------------------------------------------------
# Cuerpo de la prueba envuelto en try/finally para garantizar limpieza.
# ---------------------------------------------------------------------------

print("=" * 62)
print("Prueba de validadores $jsonSchema — colecciones de visualización")
print("=" * 62)

try:
    # -----------------------------------------------------------------------
    # 0. Verificar existencia de validadores en MongoDB
    # -----------------------------------------------------------------------
    print("\n[0] Verificar existencia de validadores en MongoDB")
    for nombre in ["my_list", "viewing_sessions", "viewing_progress"]:
        info = db.command("listCollections", filter={"name": nombre})["cursor"]["firstBatch"]
        assert info, f"La colección '{nombre}' no existe en MongoDB."
        opts = info[0].get("options", {})
        assert "validator" in opts and "$jsonSchema" in opts["validator"], \
            f"La colección '{nombre}' no tiene validador $jsonSchema."
        assert opts.get("validationLevel") == "strict", \
            f"'{nombre}': validationLevel esperado 'strict', encontrado '{opts.get('validationLevel')}'."
        assert opts.get("validationAction") == "error", \
            f"'{nombre}': validationAction esperado 'error', encontrado '{opts.get('validationAction')}'."
        ok(f"'{nombre}': validador $jsonSchema con strict/error confirmado.")

    # -----------------------------------------------------------------------
    # 1. my_list
    # -----------------------------------------------------------------------
    print("\n[1] my_list")

    doc_valido_ml = {
        "_id": ML_ID,
        "profileId": 99901,
        "contentId": CID,
        "addedAt": ahora,
    }
    insertar_valido(db.my_list, doc_valido_ml, "Inserción válida")

    debe_rechazar(db.my_list, "my_list", "Falta profileId",
                  {"contentId": CID, "addedAt": ahora})

    debe_rechazar(db.my_list, "my_list", "Falta contentId",
                  {"profileId": 99901, "addedAt": ahora})

    debe_rechazar(db.my_list, "my_list", "Falta addedAt",
                  {"profileId": 99901, "contentId": f"{CID}-missing-date"})

    debe_rechazar(db.my_list, "my_list", "profileId como string",
                  {"profileId": "no-es-int", "contentId": CID, "addedAt": ahora})

    debe_rechazar(db.my_list, "my_list", "addedAt como string ISO",
                  {"profileId": 99901, "contentId": f"{CID}-bad-date", "addedAt": "2026-11-25T00:00:00Z"})

    debe_rechazar(db.my_list, "my_list", "contentId como entero",
                  {"profileId": 99901, "contentId": 12345, "addedAt": ahora})

    debe_rechazar(db.my_list, "my_list", "profileId=0",
                  {**doc_valido_ml, "profileId": 0})

    debe_rechazar_update(
        db.my_list, "my_list", "Update: profileId a string",
        {"_id": ML_ID},
        {"$set": {"profileId": "cadena-invalida"}},
    )

    # -----------------------------------------------------------------------
    # 2. viewing_sessions
    # -----------------------------------------------------------------------
    print("\n[2] viewing_sessions")

    doc_valido_vs = {
        "_id": SID,
        "profileId": 99901,
        "accountId": 99801,
        "contentId": CID,
        "episodeId": None,
        "contentType": "MOVIE",
        "subscriptionIdAtStart": 99501,
        "planIdAtStart": 2,
        "startedAt": ahora,
        "endedAt": None,
        "state": "PLAYING",
        "lastEventAt": ahora,
        "watchedSeconds": 0,
        "lastPositionSeconds": 0,
        "durationSeconds": 5700,
        "completed": False,
    }
    insertar_valido(db.viewing_sessions, doc_valido_vs,
                    "Inserción válida (MOVIE, episodeId=null)")

    doc_valido_vs2 = {
        **doc_valido_vs,
        "_id": SID2,
        "episodeId": f"{PREFIJO}-ep-1",
        "contentType": "SERIES",
    }
    insertar_valido(db.viewing_sessions, doc_valido_vs2,
                    "Inserción válida (SERIES, episodeId=string)")

    # 2b. Campos obligatorios faltantes
    for campo in ["profileId", "accountId", "contentId", "contentType",
                  "subscriptionIdAtStart", "planIdAtStart", "startedAt", "state",
                  "lastEventAt", "watchedSeconds", "lastPositionSeconds",
                  "durationSeconds", "completed", "episodeId", "endedAt"]:
        doc_incompleto = {k: v for k, v in doc_valido_vs.items() if k != campo}
        doc_incompleto["_id"] = str(uuid.uuid4())
        debe_rechazar(db.viewing_sessions, "viewing_sessions", f"Falta {campo}", doc_incompleto)

    # 2c. Tipos incorrectos
    debe_rechazar(db.viewing_sessions, "viewing_sessions", "profileId como string",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "profileId": "no-int"})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "watchedSeconds como string",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "watchedSeconds": "cien"})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "completed como string",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "completed": "false"})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "startedAt como string",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "startedAt": "2026-01-01"})

    # 2d. Estados no permitidos
    debe_rechazar(db.viewing_sessions, "viewing_sessions", "state='STOPPED' (inválido)",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "state": "STOPPED"})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "contentType='MUSIC' (inválido)",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "contentType": "MUSIC"})

    # 2e. Valores numéricos negativos
    debe_rechazar(db.viewing_sessions, "viewing_sessions", "watchedSeconds=-1 (negativo)",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "watchedSeconds": -1})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "lastPositionSeconds=-5 (negativo)",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "lastPositionSeconds": -5})

    debe_rechazar(db.viewing_sessions, "viewing_sessions", "durationSeconds=-100 (negativo)",
                  {**doc_valido_vs, "_id": str(uuid.uuid4()), "durationSeconds": -100})

    # 2f. Updates inválidos
    debe_rechazar_update(
        db.viewing_sessions, "viewing_sessions", "Update: state='BUFFERING' (inválido)",
        {"_id": SID},
        {"$set": {"state": "BUFFERING"}},
    )

    debe_rechazar_update(
        db.viewing_sessions, "viewing_sessions", "Update: watchedSeconds=-10 (negativo)",
        {"_id": SID},
        {"$set": {"watchedSeconds": -10}},
    )

    # -----------------------------------------------------------------------
    # 3. viewing_progress
    # -----------------------------------------------------------------------
    print("\n[3] viewing_progress")

    doc_valido_vp = {
        "_id": VP1_ID,
        "profileId": 99901,
        "contentId": CID_VP1,
        "episodeId": None,
        "contentType": "MOVIE",
        "lastPositionSeconds": 0,
        "durationSeconds": 5700,
        "completed": False,
        "completedAt": None,
        "lastActivityAt": ahora,
        "lastSessionId": SID,
    }
    insertar_valido(db.viewing_progress, doc_valido_vp,
                    "Inserción válida (MOVIE, episodeId=null)")

    doc_valido_vp2 = {
        **doc_valido_vp,
        "_id": VP2_ID,
        "contentId": CID_VP2,
        "episodeId": f"{PREFIJO}-ep-1",
        "contentType": "SERIES",
    }
    insertar_valido(db.viewing_progress, doc_valido_vp2,
                    "Inserción válida (SERIES, episodeId=string)")

    # 3b. Campos obligatorios faltantes
    for campo in ["profileId", "contentId", "contentType", "lastPositionSeconds",
                  "durationSeconds", "completed", "lastActivityAt", "lastSessionId", "episodeId", "completedAt"]:
        doc_incompleto = {k: v for k, v in doc_valido_vp.items() if k != campo}
        # Usar contentId único por iteración para no colisionar con el índice único
        # (profileId, contentId, episodeId), ya que el campo que falta puede ser otro.
        doc_incompleto["_id"] = str(uuid.uuid4())
        if campo != "contentId":
            doc_incompleto["contentId"] = f"{CID_VP1}-miss-{campo}"
        debe_rechazar(db.viewing_progress, "viewing_progress", f"Falta {campo}", doc_incompleto)

    # 3c. Tipos incorrectos
    debe_rechazar(db.viewing_progress, "viewing_progress", "profileId como string",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t1", "profileId": "no-int"})

    debe_rechazar(db.viewing_progress, "viewing_progress", "lastPositionSeconds como string",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t2", "lastPositionSeconds": "cero"})

    debe_rechazar(db.viewing_progress, "viewing_progress", "completed como string",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t3", "completed": "false"})

    debe_rechazar(db.viewing_progress, "viewing_progress", "lastActivityAt como string",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t4", "lastActivityAt": "2026-01-01"})

    # 3d. Estados no permitidos
    debe_rechazar(db.viewing_progress, "viewing_progress", "contentType='PODCAST' (inválido)",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t5", "contentType": "PODCAST"})

    # 3e. Valores numéricos negativos
    debe_rechazar(db.viewing_progress, "viewing_progress", "lastPositionSeconds=-1 (negativo)",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t6", "lastPositionSeconds": -1})

    debe_rechazar(db.viewing_progress, "viewing_progress", "durationSeconds=-100 (negativo)",
                  {**doc_valido_vp, "_id": str(uuid.uuid4()),
                   "contentId": f"{CID_VP1}-t7", "durationSeconds": -100})

    # 3f. Updates inválidos
    debe_rechazar_update(
        db.viewing_progress, "viewing_progress", "Update: contentType='ANIME' (inválido)",
        {"_id": VP1_ID},
        {"$set": {"contentType": "ANIME"}},
    )

    debe_rechazar_update(
        db.viewing_progress, "viewing_progress", "Update: completedAt como string ISO",
        {"_id": VP1_ID},
        {"$set": {"completedAt": "2026-11-25T00:00:00Z"}},
    )

finally:
    # Limpieza de los documentos de prueba creados por este script.
    # Se ejecuta siempre, incluso si una prueba falla inesperadamente.
    print("\n[Limpieza]")
    for nombre, lista_ids in ids_a_limpiar.items():
        result = db[nombre].delete_many({"_id": {"$in": lista_ids}})
        ok(f"'{nombre}': {result.deleted_count} documentos de prueba eliminados.")

# ---------------------------------------------------------------------------
# Resultado final
# ---------------------------------------------------------------------------
print("\n" + "=" * 62)
if errores_globales:
    print(f"SE ENCONTRARON {len(errores_globales)} ERROR(ES):")
    for err in errores_globales:
        print(f"  ✗ {err}")
    raise AssertionError("Algunas pruebas de validadores fallaron. Ver detalle arriba.")
else:
    print("TODAS LAS PRUEBAS DE VALIDADORES $jsonSchema PASARON EXITOSAMENTE.")
print("=" * 62)
