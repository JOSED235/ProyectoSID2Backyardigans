-- CineConecta: catálogo de objetos de la base relacional, leído del diccionario de PostgreSQL (RP16).
-- Sirve para comprobar en vivo que la base coincide con docs/catalogo-objetos-relacional.md:
--   \i sql/postgres/06_catalogo.sql

\echo '=== Columnas ==='
SELECT table_name AS tabla, column_name AS columna,
       CASE data_type
         WHEN 'character varying' THEN 'VARCHAR(' || character_maximum_length || ')'
         WHEN 'character' THEN 'CHAR(' || character_maximum_length || ')'
         WHEN 'numeric' THEN 'NUMERIC(' || numeric_precision || ',' || numeric_scale || ')'
         ELSE upper(data_type) END AS tipo,
       is_nullable AS nulo, is_identity AS identidad, column_default AS por_defecto
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY array_position(ARRAY['accounts', 'profiles', 'plans', 'subscriptions', 'payments'], table_name::text),
         ordinal_position;

\echo '=== Restricciones (p: llave primaria, f: foránea, u: única, c: CHECK, x: exclusión) ==='
SELECT conrelid::regclass AS tabla, conname AS restriccion, contype AS tipo, pg_get_constraintdef(oid) AS definicion
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace AND contype <> 'n'
ORDER BY conrelid::regclass::text, contype, conname;

\echo '=== Índices ==='
SELECT tablename AS tabla, indexname AS indice, indexdef AS definicion
FROM pg_indexes WHERE schemaname = 'public'
ORDER BY tablename, indexname;

\echo '=== Extensiones, vistas y rutinas ==='
SELECT extname AS extension, extversion AS version FROM pg_extension ORDER BY extname;
SELECT (SELECT COUNT(*) FROM pg_views WHERE schemaname = 'public') AS vistas,
       (SELECT COUNT(*) FROM pg_proc p
         WHERE p.pronamespace = 'public'::regnamespace
           AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')) AS rutinas_propias;
