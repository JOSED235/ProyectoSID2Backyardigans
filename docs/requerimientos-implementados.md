# Requerimientos implementados

Estado de cada requerimiento de `docs/Especificación de requerimientos SID2.docx` (allí están las entradas y salidas con sus tipos), con el lugar del código y la evidencia. Revisado el 2026-11-28 con la base recién cargada (`docker compose down -v` y `up -d --build`): todas las pruebas de `scripts/` y las 91 de `catalog/tests` pasan.

Responsables: JD = Jose David, Ju = Juli, Iv = Ivan, Sa = Samuel.

## Funcionales

| Req. | Estado | Dónde | Evidencia | Resp. |
|---|---|---|---|---|
| RF-CUE01 Registrar cuenta | Cumple | `accounts/views.py` `registro_view` | `prueba_registro.py` | Ju |
| RF-CUE02 Correo repetido | Cumple (409) | `ux_accounts_email_ci` | `prueba_registro.py`, `04_casos_invalidos.sql` | Ju |
| RF-CUE03 Hash bcrypt | Cumple (costo 12) | `registro_view` | `prueba_registro.py` | Ju |
| RF-CUE04 Login y sesión | Cumple (401 genérico) | `login_view`, cookie firmada HttpOnly | README "Probar el login" | Ju |
| RF-CUE05 Historial de suscripciones y pagos | Cumple | `historial_view`, `/cuenta/historial/` | `prueba_historial.py` | Ju |
| RF-CUE06 Sin acceso a otra cuenta | Cumple (404) | `accounts/perfiles.py`, `viewing/services.py` | `prueba_perfiles.py` (8), `prueba_autorizacion.py` | Ju, Sa |
| RF-PER01 Crear perfil | Cumple | `perfiles.crear_perfil` | `prueba_perfiles.py` | Ju |
| RF-PER02 Nombre repetido | Cumple (409) | `ux_profiles_name_ci` | `prueba_perfiles.py` | Ju |
| RF-PER03 Sin suscripción vigente | Cumple (403) | `crear_perfil` | `prueba_perfiles.py` (11) | Ju |
| RF-PER04 Máximo del plan | Cumple (409) | `crear_perfil` con `FOR UPDATE` | `prueba_perfiles.py` (6) | Ju |
| RF-PER05 Desactivar sin borrar | Cumple | `isActive = '0'` | `prueba_perfiles.py` (10) | Ju |
| RF-PER06 Solo perfiles activos | Cumple | `perfiles_activos` | `prueba_perfiles.py` | Ju |
| RF-PER07 Editar perfil | Cumple | `editar_perfil` | `prueba_perfiles.py` (7) | Ju |
| RF-SUS01 Listar planes | Cumple | `subscriptions/views.py` `planes_view` | `prueba_suscripciones.py` | JD |
| RF-SUS02 Solo sin suscripción vigente | Cumple | `services.contratar` | `prueba_suscripciones.py` | JD |
| RF-SUS03 Sobran perfiles, cuántos desactivar | Cumple | `contratar` | `prueba_suscripciones.py` (elena) | JD |
| RF-SUS04 Pago simulado | Cumple | `planes.html` (aprobar o rechazar) | `prueba_suscripciones.py` | JD |
| RF-SUS05 Pago y suscripción en una transacción | Cumple | `contratar` (`transaction.atomic`) | `demo_contratacion fallo` | JD |
| RF-SUS06 30 días | Cumple | `contratar` | `prueba_suscripciones.py` | JD |
| RF-SUS07 Vigencia inicio ≤ ahora < fin | Cumple | `suscripcion_vigente` | `prueba_suscripciones.py` | JD |
| RF-SUS08 Sin superposición, aun concurrente | Cumple | `FOR UPDATE` y `ex_subs_no_overlap` | `demo_contratacion concurrencia`, `04_casos_invalidos.sql` | JD |
| RF-SUS09 Conserva el historial | Cumple | solo `INSERT` | `prueba_historial.py` | JD |
| RF-SUS10 Pago rechazado no registra | Cumple | `contratar` | `prueba_suscripciones.py` | JD |
| RF-CAT01 Registrar, actualizar, publicar, retirar | Cumple | `catalog/services.py`, `/catalogo/admin/` | `test_administracion.py`, `prueba_formulario_catalogo.py` | Iv |
| RF-CAT02 a 04, 06 Campos por tipo | Cumple | `catalog/schema.py` (`oneOf`) | `test_schema.py`, `setup_db --comprobar` | Iv |
| RF-CAT05 Números repetidos | Cumple (400) | `catalog/validation.py` | `test_validation.py` | Iv |
| RF-CAT07 Obligatorios por tipo | Cumple | `$jsonSchema` y validación | `test_schema.py`, `test_validation.py` | Iv |
| RF-CAT08 Atributos nuevos sin migrar | Cumple | `additionalProperties` permitido | `test_atributo_nuevo_sin_migrar_los_demas` | Iv |
| RF-CAT09 Ids no reutilizables | Cumple (409) | `_id`, `retiredEpisodeIds`, `ux_contents_episode_id` | `test_administracion.py` | Iv |
| RF-BUS01 Buscar por título | Cumple, por prefijo del título | `Catalogo.buscar` | `test_busqueda.py` | Iv |
| RF-BUS02 Filtros combinables | Cumple | `buscar` | `test_busqueda.py` | Iv |
| RF-BUS03 Paginación | Cumple | `buscar` | `test_busqueda.py` | Iv |
| RF-BUS04 Publicados y clasificación | Cumple | `maxAgeRating` leído de PostgreSQL | `test_busqueda.py`, `prueba_pantallas.py` | Iv |
| RF-BUS05 Temporadas y episodios | Cumple | `contenido_view`, `serie_view` | `test_busqueda.py` | Iv |
| RF-VIS01 Mi lista sin duplicados | Cumple (409) | `agregar_a_mi_lista`, índice único | `prueba_mi_lista.py` | Sa |
| RF-VIS02 Persistente, distingue retirados | Cumple | `obtener_mi_lista` (`$lookup`) | `prueba_mi_lista.py` | Sa |
| RF-VIS03 Autorización con las dos bases | Cumple (403 con motivo) | `verificar_autorizacion_reproduccion` | `prueba_autorizacion.py` | Sa |
| RF-VIS04 Series por episodio | Cumple (400 sin episodio) | ídem | `prueba_autorizacion.py` | Sa |
| RF-VIS05 Iniciar, pausar, avanzar, finalizar | Cumple (409 transición inválida) | `procesar_control_reproduccion` | `prueba_reproduccion.py` | Sa |
| RF-VIS06 Datos de la sesión | Cumple | `viewing_sessions` | `prueba_reproduccion.py`, `prueba_validadores_mongo.py` | Sa |
| RF-VIS07 Saltos no suman tiempo | Cumple | SEEK solo mueve la posición | `prueba_reproduccion.py` | Sa |
| RF-VIS08 Continuar viendo | Cumple | `obtener_continuar_viendo` | `prueba_continuar_viendo.py` | Sa |
| RF-VIS09 Completado al finalizar o al 90 % | Cumple | `procesar_control_reproduccion` | `prueba_reproduccion.py` | Sa |
| RF-VIS10 Sesiones históricas se conservan | Cumple | sesión nueva por reproducción | `prueba_reproduccion.py` | Sa |
| RF-VIS11 Retirados: sin reproducción ni Continuar viendo | Cumple (409) | `iniciar_sesion_reproduccion` | `prueba_continuar_viendo.py` | Sa |
| RF-ADM01 Login de administradores en MongoDB | Cumple | `admin_login_view`, colección `admins` | README "Probar el login de administradores" | Ju |
| RF-ADM02 Autorización en el servidor | Cumple (403) | `requiere_admin`, informes | `prueba_pantallas.py` | Ju, Iv |
| RF-ADM03 Informe de ingresos | Cumple | `services.informe_ingresos` | `prueba_suscripciones.py` | JD |
| RF-ADM04 Informe de consumo con las dos bases | Cumple | `reports/services.py` | `prueba_reporte_consumo.py` | Sa |
| RF-ADM05 Fechas y CSV en los dos informes | Cumple | `?formato=csv` | `prueba_suscripciones.py`, `prueba_reporte_consumo.py` | JD, Sa |

## No funcionales

| Req. | Estado | Dónde | Evidencia | Resp. |
|---|---|---|---|---|
| RNF01 Contraseñas con bcrypt | Cumple | registro y `semilla_admin.py`; el validador de `admins` exige formato bcrypt | `prueba_registro.py` | Ju |
| RNF02 Autorización administrativa en el servidor | Cumple | `requiere_admin`, informes | `prueba_pantallas.py` | Ju, Iv |
| RNF03 URL manipulada no da acceso | Cumple | `accountId` siempre de la sesión | `prueba_perfiles.py`, `prueba_historial.py` | Ju, Sa |
| RNF04 Atomicidad pago y suscripción | Cumple | `transaction.atomic` | `demo_contratacion fallo` | JD |
| RNF05 Dos contrataciones simultáneas, una suscripción | Cumple | `FOR UPDATE` y `ex_subs_no_overlap` | `demo_contratacion concurrencia` | JD |
| RNF06 Referencias cruzadas antes de escribir | Cumple (422) | `verificar_perfil`, `verificar_contenido` | `prueba_mi_lista.py`, `prueba_autorizacion.py` | Sa |
| RNF07 Datos duplicados documentados y conciliados | Cumple | `docs/modelo-de-datos.md` §4, `conciliar_progreso_perfil` | `prueba_conciliacion.py` | Sa |
| RNF08 Caída de un motor o interrupción | Cumple (503) | `manejar_fallos_bd`, `cerrar_sesiones_inactivas`, `viewing-cleanup` | `prueba_fallos_bd.py`, `prueba_sesiones_inactivas.py`, `docs/manejo-fallos-rnf08.md` | Sa |
| RNF09 Índices con antes y después | Cumple | `ix_payments_paidat`, `ix_contents_busqueda` | `docs/comparacion-indices-postgres.md`, `docs/resultados_mongodb.md` | JD, Iv |
| RNF10 Búsqueda < 500 ms | Cumple (8,4 ms con 50 000) | `ix_contents_busqueda` | `docs/resultados_mongodb.md` | Iv |
| RNF11 Atributos nuevos sin migración | Cumple | `additionalProperties` | `test_atributo_nuevo_sin_migrar_los_demas` | Iv |
| RNF12 Modelo del anexo intacto | Cumple | `01_esquema.sql` | `docs/catalogo-objetos-relacional.md`, `06_catalogo.sql` | JD |
| RNF13 Objetos agregados justificados | Cumple | `docs/catalogo-objetos-relacional.md` | `04_casos_invalidos.sql` | JD |
| RNF14 Flujo completo desde la interfaz | Cumple | plantillas en `templates/` | `prueba_pantallas.py`, `docs/presentacion/guion-sustentacion.md` | JD, todos |
| RNF15 Perfiles simultáneos sin pasar el máximo | Cumple | `crear_perfil` con `FOR UPDATE` | `prueba_perfiles.py` (5) | Ju |
| RNF16 Credenciales fuera del código | Cumple | `.env` (ignorado), `.env.example` vacío | `.gitignore` | Ju |
| RNF17 Usuarios de privilegios mínimos | Cumple | `07_usuario_app.sql`, `mongo_usuarios.js`; la aplicación usa `cineconecta_app` y solo `semillas` usa `root` | `docs/catalogo-objetos-relacional.md` (usuarios), README "Probar los usuarios de base de datos" | Ju |

## Diferencias con la especificación que conviene saber defender

- **Búsqueda por prefijo del título completo.** "café" no encuentra "La ruta del café"; "la ruta" sí. La entrega previa la describe como "prefijo de palabra". Se eligió así porque la expresión anclada `^prefijo` usa `ix_contents_busqueda` (de `COLLSCAN` a `IXSCAN`, de 66 a 4,7 ms). Buscar por cualquier palabra exigiría guardar un arreglo de palabras con su propio índice multikey o usar Atlas Search.
- **Códigos HTTP de la contratación.** La pantalla de planes responde con redirección y mensaje en lugar de 409 o 402; las reglas se cumplen igual y se prueban.
- **Informes sin sesión.** Responden 403, no 401 (la especificación pide 401 sin sesión y 403 sin rol). La administración del catálogo sí distingue 401 y 403.
- **Fallo en la demostración.** `demo_contratacion fallo` falla después de los dos `INSERT` y antes del `COMMIT`. Un fallo entre los dos `INSERT` termina igual, porque están en la misma transacción.
- **Identificadores consumidos.** Tras el fallo simulado la suscripción revertida deja un hueco en la secuencia (por ejemplo, la 11): las secuencias de PostgreSQL no son transaccionales. No es un registro parcial.
