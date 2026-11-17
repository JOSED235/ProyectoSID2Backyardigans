-- CineConecta: comprobación de que la base rechaza los datos inválidos.
-- Ejecutar después de 02_datos.sql:
--   \i sql/postgres/04_casos_invalidos.sql
--
-- Cada intento debe terminar en ERROR con el nombre de la restricción indicada.
-- Todo corre dentro de una transacción que se revierte al final: no deja cambios.

SET client_min_messages = warning;
SET TIME ZONE 'UTC';
\set ON_ERROR_STOP off

BEGIN;

\echo '1. Correo repetido con otras mayúsculas -> ux_accounts_email_ci'
SAVEPOINT p;
INSERT INTO accounts (fullName, email, passwordHash) VALUES ('Otra Ana', 'ANA@prueba.com', 'x');
ROLLBACK TO p;

\echo '2. Perfil con nombre repetido en la misma cuenta -> ux_profiles_name_ci'
SAVEPOINT p;
INSERT INTO profiles (accountId, name, maxAgeRating)
SELECT accountId, 'ana', 18 FROM accounts WHERE email = 'ana@prueba.com';
ROLLBACK TO p;

\echo '3. Clasificación fuera de la lista -> ck_profiles_maxage'
SAVEPOINT p;
INSERT INTO profiles (accountId, name, maxAgeRating)
SELECT accountId, 'Nuevo', 13 FROM accounts WHERE email = 'carla@prueba.com';
ROLLBACK TO p;

\echo '4. Suscripción superpuesta con la vigente -> ex_subs_no_overlap'
SAVEPOINT p;
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT accountId, 1, LOCALTIMESTAMP, LOCALTIMESTAMP + interval '30 days'
FROM accounts WHERE email = 'ana@prueba.com';
ROLLBACK TO p;

\echo '5. Suscripción con fin antes del inicio -> ck_subs_period'
SAVEPOINT p;
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT accountId, 1, LOCALTIMESTAMP, LOCALTIMESTAMP - interval '1 day'
FROM accounts WHERE email = 'carla@prueba.com';
ROLLBACK TO p;

\echo '6. Segundo pago para la misma suscripción -> uq_payments_subscription'
SAVEPOINT p;
INSERT INTO payments (subscriptionId, paidAt, amount, reference)
SELECT subscriptionId, LOCALTIMESTAMP, 1000, 'OTRA-REF' FROM subscriptions ORDER BY subscriptionId LIMIT 1;
ROLLBACK TO p;

\echo '7. Referencia de pago repetida -> uq_payments_reference'
SAVEPOINT p;
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT accountId, 1, LOCALTIMESTAMP, LOCALTIMESTAMP + interval '30 days'
FROM accounts WHERE email = 'carla@prueba.com';
INSERT INTO payments (subscriptionId, paidAt, amount, reference)
SELECT MAX(subscriptionId), LOCALTIMESTAMP, 16900, (SELECT reference FROM payments LIMIT 1) FROM subscriptions;
ROLLBACK TO p;

\echo '8. Pago con valor cero -> ck_payments_amount'
SAVEPOINT p;
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT accountId, 1, LOCALTIMESTAMP, LOCALTIMESTAMP + interval '30 days'
FROM accounts WHERE email = 'carla@prueba.com';
INSERT INTO payments (subscriptionId, paidAt, amount, reference)
SELECT MAX(subscriptionId), LOCALTIMESTAMP, 0, 'REF-CERO' FROM subscriptions;
ROLLBACK TO p;

\echo '9. Suscripción de una cuenta que no existe -> fk_subs_account'
SAVEPOINT p;
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
VALUES (-1, 1, LOCALTIMESTAMP, LOCALTIMESTAMP + interval '30 days');
ROLLBACK TO p;

\echo '10. Plan con precio negativo -> ck_plans_price'
SAVEPOINT p;
INSERT INTO plans (name, price, maxProfiles) VALUES ('Gratis', -1, 1);
ROLLBACK TO p;

ROLLBACK;
\set ON_ERROR_STOP on
