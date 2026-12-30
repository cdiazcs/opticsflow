#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_user OPTICSFLOW_PG_USER
\getenv app_password OPTICSFLOW_PG_PASSWORD
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE SCHEMA catalog AUTHORIZATION :"app_user";
ALTER ROLE :"app_user" IN DATABASE opticsflow SET search_path = catalog;
SQL
