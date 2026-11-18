-- CineConecta: comparación antes y después de un índice (RNF09, RP19).
-- Ejecutar después de 03_volumen.sql (necesita el volumen de 120 000 pagos):
--   \i sql/postgres/05_indices_antes_despues.sql
--
-- Consulta: informe de ingresos por plan (RF-ADM03) para una semana de pagos,
-- la misma que ejecuta subscriptions/services.py:informe_ingresos.
-- Índice: ix_payments_paidat sobre payments (paidAt).
-- El "antes" borra el índice dentro de una transacción que se revierte: no deja cambios.

SET client_min_messages = warning;
SET TIME ZONE 'UTC';
\timing on

\set consulta 'SELECT pl.planId, pl.name, COALESCE(t.total, 0), COALESCE(t.cantidad, 0) FROM plans pl LEFT JOIN (SELECT s.planId, SUM(pa.amount) AS total, COUNT(*) AS cantidad FROM payments pa JOIN subscriptions s ON s.subscriptionId = pa.subscriptionId WHERE pa.paidAt >= (LOCALTIMESTAMP - interval ''60 days'')::date AND pa.paidAt < (LOCALTIMESTAMP - interval ''53 days'')::date GROUP BY s.planId) t ON t.planId = pl.planId ORDER BY pl.price'

SELECT COUNT(*) AS pagos_totales,
       COUNT(*) FILTER (WHERE paidAt >= (LOCALTIMESTAMP - interval '60 days')::date
                          AND paidAt <  (LOCALTIMESTAMP - interval '53 days')::date) AS pagos_en_la_semana
FROM payments;

\echo '=== ANTES: sin ix_payments_paidat ==='
BEGIN;
DROP INDEX ix_payments_paidat;
EXPLAIN (ANALYZE, BUFFERS) :consulta;
ROLLBACK;

\echo '=== DESPUÉS: con ix_payments_paidat ==='
EXPLAIN (ANALYZE, BUFFERS) :consulta;
