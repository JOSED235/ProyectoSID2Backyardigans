-- CineConecta: volumen de datos para las mediciones de índices (RNF09).
-- Opcional. Ejecutar después de 02_datos.sql:
--   \i sql/postgres/03_volumen.sql
--
-- Genera 20 000 cuentas (volNNNNN@volumen.test, contraseña clave12345), un perfil por cuenta
-- y 6 suscripciones vencidas consecutivas por cuenta en los últimos ~7 meses:
-- 120 000 suscripciones y 120 000 pagos repartidos entre los tres planes.

SET client_min_messages = warning;
SET TIME ZONE 'UTC';

BEGIN;

INSERT INTO accounts (fullName, email, passwordHash, createdAt)
SELECT 'Cuenta Volumen ' || i,
       'vol' || lpad(i::text, 5, '0') || '@volumen.test',
       '$2b$12$dpxczZMLvVioTnJOWo7.x.MHMZfvMRYney1/HKkBXaY9HOmnmVAK.',
       LOCALTIMESTAMP - interval '240 days'
FROM generate_series(1, 20000) AS i;

INSERT INTO profiles (accountId, name, maxAgeRating)
SELECT accountId, 'Principal', (ARRAY[0, 7, 12, 16, 18])[1 + accountId % 5]
FROM accounts
WHERE email LIKE '%@volumen.test';

-- Cada cuenta tiene un desfase propio (0 a 29 días) para repartir las fechas de pago.
-- La suscripción k empieza (k * 30 + desfase) días atrás, así ninguna se superpone ni está vigente.
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT a.accountId,
       (SELECT planId FROM plans ORDER BY planId OFFSET (a.accountId + k) % 3 LIMIT 1),
       LOCALTIMESTAMP - make_interval(days => k * 30 + a.accountId % 30 + 1),
       LOCALTIMESTAMP - make_interval(days => k * 30 + a.accountId % 30 + 1) + interval '30 days'
FROM accounts a
CROSS JOIN generate_series(1, 6) AS k
WHERE a.email LIKE '%@volumen.test';

INSERT INTO payments (subscriptionId, paidAt, amount, reference)
SELECT s.subscriptionId, s.startsAt, p.price, 'SEED-' || s.subscriptionId
FROM subscriptions s
JOIN plans p ON p.planId = s.planId
WHERE NOT EXISTS (SELECT 1 FROM payments x WHERE x.subscriptionId = s.subscriptionId);

COMMIT;

ANALYZE accounts, profiles, plans, subscriptions, payments;

SELECT (SELECT COUNT(*) FROM accounts)      AS cuentas,
       (SELECT COUNT(*) FROM profiles)      AS perfiles,
       (SELECT COUNT(*) FROM subscriptions) AS suscripciones,
       (SELECT COUNT(*) FROM payments)      AS pagos;
