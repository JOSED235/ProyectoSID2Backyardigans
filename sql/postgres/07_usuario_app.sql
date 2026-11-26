-- RNF17: usuario de la aplicación con privilegios mínimos.
--
-- La aplicación se conecta con este usuario, no con el dueño de la base. Solo recibe
-- los permisos que usa el código. No puede borrar filas (en el modelo nada se borra:
-- los perfiles se desactivan y el historial se conserva), ni crear, alterar o borrar
-- tablas, ni cambiar los planes.
--
-- La contraseña no está en el repositorio: se pasa como variable de psql desde el .env.
--   psql -U postgres -d cineconecta -v app_user=cineconecta_app -v app_password=XXXX -f 07_usuario_app.sql
-- Se puede ejecutar varias veces.

-- Crea el usuario si no existe y, en todo caso, le pone la contraseña del .env.
SELECT format('CREATE ROLE %I LOGIN', :'app_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user') \gexec
SELECT format('ALTER ROLE %I PASSWORD %L', :'app_user', :'app_password') \gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'app_user') \gexec
GRANT USAGE ON SCHEMA public TO :"app_user";

-- accounts: registro (INSERT), login (SELECT) y bloqueo de la fila con SELECT ... FOR UPDATE
-- al contratar o crear perfiles, que PostgreSQL exige que tenga permiso UPDATE.
GRANT SELECT, INSERT, UPDATE ON accounts TO :"app_user";
-- profiles: crear, editar y desactivar (isActive = '0').
GRANT SELECT, INSERT, UPDATE ON profiles TO :"app_user";
-- subscriptions y payments: la contratación solo inserta; los informes y el historial leen.
GRANT SELECT, INSERT ON subscriptions, payments TO :"app_user";
-- plans: la aplicación solo los lee.
GRANT SELECT ON plans TO :"app_user";
