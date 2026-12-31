# Migraciones y recuperación

## Ubuntu con Docker Compose v2

Desde la raíz, con acceso al daemon y el puerto 8000 libre, usa este proyecto de demostración independiente. El bloque crea credenciales locales solo si falta .env. Si ya existe, completa las dos contraseñas según .env.example antes de ejecutar. Conserva los valores al reutilizar el volumen. El script de roles solo corre al inicializar un volumen vacío.

```bash
docker info >/dev/null
if [ ! -e .env ]; then
  (umask 077
   printf 'POSTGRES_PASSWORD=%s\nOPTICSFLOW_PG_PASSWORD=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > .env)
fi
dc() { docker compose -p opticsflow-pg-demo -f compose.yaml -f compose.postgres.yaml --profile api "$@"; }
dc config --quiet
dc up -d --wait postgres
dc exec -T postgres pg_isready -U optics_admin -d opticsflow
dc build api
dc run --rm --no-deps api alembic upgrade head
dc run --rm --no-deps api alembic current
dc run --rm --no-deps api alembic history
dc run --rm --no-deps api alembic check
dc up -d --wait --no-deps api
dc ps
curl -fsS http://127.0.0.1:8000/health/ready
```

El servicio usa pg_catalog_data en red interna sin publicar 5432. El rol optics_app posee el esquema catalog. optics_admin inicializa la base. Evita compartir .env o la configuración expandida. Para uso sin Compose, exporta OPTICSFLOW_DB_BACKEND=postgresql y OPTICSFLOW_DATABASE_URL con formato postgresql+psycopg://usuario:clave@host/base desde un gestor privado. Alembic utiliza esa URL independientemente del backend REST.

## Ciclo de esquema

Con entorno virtual activo y URL apuntando exclusivamente a una base vacía desechable, verifica el ciclo completo. El downgrade de 0003 descarta las compras y se bloquea si existen entradas PURCHASE. El downgrade de 0002 elimina el kardex y el de 0001 elimina productos. Nunca lo uses para recuperar datos.

```bash
alembic upgrade head
alembic current
alembic history
alembic downgrade base
alembic upgrade head
alembic check
```

Para futuros cambios genera una revisión con alembic revision --autogenerate -m descripcion y revisa a mano las restricciones, columnas calculadas y ambos sentidos antes del ensayo.

## Transferencia sintética

Usa una copia SQLite consistente creada con la API de backup, nunca una copia parcial con WAL activo. El lector abre en modo de solo lectura, reconoce versiones 0 a 2 y considera activos los registros sin estado. Con OPTICSFLOW_DATABASE_URL apuntando a PostgreSQL de ensayo ya migrado, ejecuta

```bash
python -m src.opticsflow.tools.migrate_catalog --source /tmp/sintetica.sqlite --dry-run
python -m src.opticsflow.tools.migrate_catalog --source /tmp/sintetica.sqlite --apply
python -m src.opticsflow.tools.migrate_catalog --source /tmp/sintetica.sqlite --dry-run
```

Sin opciones se simula. Sin destino configurado solo se valida origen. Exige destination_checked verdadero y cero conflictos antes de aplicar. La herramienta compara códigos, campos, precios y estados, conserva coincidencias idénticas y revierte el lote si hay discrepancias. La repetición debe dejar cero pendientes. Códigos de salida 0 correcto, 1 datos incompatibles, 2 error operativo. Antes de un futuro corte autorizado, pausa escritores, respalda, concilia y habilita un solo motor. Volver a SQLite después de nuevas escrituras exige conciliarlas primero.

## Respaldo y ensayo de recuperación

En la misma sesión Bash del ejemplo Compose, con rol propietario existente, crea un directorio privado y restaura en una base nueva. El encadenamiento impide escribir sobre una base previa si falla createdb.

```bash
backup_dir=$(mktemp -d "$HOME/opticsflow-backup.XXXXXXXX") &&
dc exec -T postgres pg_dump -U optics_admin -Fc opticsflow > "$backup_dir/catalog.dump" &&
dc exec -T postgres createdb -U optics_admin restore_demo &&
dc exec -T postgres pg_restore -U optics_admin --exit-on-error --single-transaction -d restore_demo < "$backup_dir/catalog.dump" &&
dc exec -T postgres psql -U optics_admin -d restore_demo -c 'SELECT version_num FROM catalog.alembic_version' -c 'SELECT active,count(*) FROM catalog.productos GROUP BY active'
```

Compara revisión y conteos con el origen en pausa. Conserva una copia cifrada fuera del equipo y recrea los roles y search_path en un servidor nuevo antes de abrirlo a la aplicación. El ensayo de recuperación con Docker sigue pendiente.
