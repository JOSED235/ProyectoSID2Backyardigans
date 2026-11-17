-- CineConecta: datos sintéticos para probar la aplicación.
-- Ejecutar después de 01_esquema.sql:
--   \i sql/postgres/02_datos.sql
--
-- Las fechas son relativas al momento de la carga, así una suscripción "vigente"
-- sigue vigente sin importar el día en que se ejecute el script.
-- Todas las cuentas tienen la contraseña clave12345.
--
-- Cuentas y el caso que permiten probar:
--   ana@prueba.com    Vigente (Estándar, 3 perfiles) con historial de dos suscripciones vencidas.
--                     2 perfiles activos y 1 inactivo: puede crear un perfil más.
--   bruno@prueba.com  Solo una suscripción vencida: rechazo de reproducción y de creación de perfiles.
--                     Puede contratar.
--   carla@prueba.com  Sin suscripciones ni perfiles: flujo completo desde cero.
--   diego@prueba.com  Vigente (Premium, 5 perfiles) con 5 perfiles activos: rechazo por límite de perfiles.
--                     Perfiles con todas las clasificaciones (0, 7, 12, 16, 18).
--   elena@prueba.com  Vencida (Premium) con 4 perfiles activos: contratar Básico o Estándar se rechaza
--                     porque sobran perfiles; Premium se acepta.

SET client_min_messages = warning;
SET TIME ZONE 'UTC';  -- LOCALTIMESTAMP queda en UTC

BEGIN;

INSERT INTO plans (name, price, maxProfiles) VALUES
  ('Básico',   16900.00, 1),
  ('Estándar', 26900.00, 3),
  ('Premium',  38900.00, 5);

-- Hash bcrypt de "clave12345".
INSERT INTO accounts (fullName, email, passwordHash, createdAt)
SELECT v.fullName, v.email, '$2b$12$dpxczZMLvVioTnJOWo7.x.MHMZfvMRYney1/HKkBXaY9HOmnmVAK.',
       LOCALTIMESTAMP - v.antiguedad
FROM (VALUES
  ('Ana Prueba',    'ana@prueba.com',   interval '90 days'),
  ('Bruno Vencido', 'bruno@prueba.com', interval '75 days'),
  ('Carla Nueva',   'carla@prueba.com', interval '1 day'),
  ('Diego Lleno',   'diego@prueba.com', interval '60 days'),
  ('Elena Premium', 'elena@prueba.com', interval '120 days')
) AS v(fullName, email, antiguedad);

INSERT INTO profiles (accountId, name, maxAgeRating, isActive)
SELECT a.accountId, v.name, v.maxAgeRating, v.isActive
FROM (VALUES
  ('ana@prueba.com',   'Ana',       18, '1'),
  ('ana@prueba.com',   'Niños',      7, '1'),
  ('ana@prueba.com',   'Tomás',     12, '0'),
  ('bruno@prueba.com', 'Bruno',     16, '1'),
  ('diego@prueba.com', 'Diego',     18, '1'),
  ('diego@prueba.com', 'Sofía',     16, '1'),
  ('diego@prueba.com', 'Mateo',     12, '1'),
  ('diego@prueba.com', 'Lucía',      7, '1'),
  ('diego@prueba.com', 'Bebé',       0, '1'),
  ('elena@prueba.com', 'Elena',     18, '1'),
  ('elena@prueba.com', 'Andrés',    18, '1'),
  ('elena@prueba.com', 'Valentina', 12, '1'),
  ('elena@prueba.com', 'Samuel',     7, '1')
) AS v(email, name, maxAgeRating, isActive)
JOIN accounts a ON a.email = v.email;

-- inicio = desplazamiento respecto a ahora; fin = inicio + 30 días.
INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)
SELECT a.accountId, p.planId, LOCALTIMESTAMP + v.inicio, LOCALTIMESTAMP + v.inicio + interval '30 days'
FROM (VALUES
  ('ana@prueba.com',   'Básico',   interval '-70 days'),  -- vencida
  ('ana@prueba.com',   'Estándar', interval '-40 days'),  -- vencida, termina justo cuando empieza la siguiente
  ('ana@prueba.com',   'Estándar', interval '-10 days'),  -- vigente
  ('bruno@prueba.com', 'Premium',  interval '-60 days'),  -- vencida
  ('diego@prueba.com', 'Básico',   interval '-50 days'),  -- vencida
  ('diego@prueba.com', 'Premium',  interval '-5 days'),   -- vigente
  ('elena@prueba.com', 'Premium',  interval '-100 days'), -- vencida
  ('elena@prueba.com', 'Premium',  interval '-45 days')   -- vencida
) AS v(email, plan, inicio)
JOIN accounts a ON a.email = v.email
JOIN plans p ON p.name = v.plan;

-- Exactamente un pago por suscripción, por el precio del plan, en el instante de inicio.
INSERT INTO payments (subscriptionId, paidAt, amount, reference)
SELECT s.subscriptionId, s.startsAt, p.price, 'SEED-' || s.subscriptionId
FROM subscriptions s
JOIN plans p ON p.planId = s.planId
WHERE NOT EXISTS (SELECT 1 FROM payments x WHERE x.subscriptionId = s.subscriptionId);

COMMIT;

-- Resumen de lo cargado.
SELECT a.email,
       COUNT(DISTINCT s.subscriptionId) AS suscripciones,
       COUNT(DISTINCT s.subscriptionId) FILTER (WHERE s.startsAt <= LOCALTIMESTAMP AND LOCALTIMESTAMP < s.endsAt) AS vigentes,
       COUNT(DISTINCT pr.profileId) FILTER (WHERE pr.isActive = '1') AS perfiles_activos
FROM accounts a
LEFT JOIN subscriptions s ON s.accountId = a.accountId
LEFT JOIN profiles pr ON pr.accountId = a.accountId
GROUP BY a.email
ORDER BY a.email;
