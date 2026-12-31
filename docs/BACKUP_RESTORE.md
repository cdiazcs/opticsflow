# Respaldo y restauración PostgreSQL

Desde la raíz utiliza las variables locales del [despliegue](MIGRATIONS.md) y el mismo proyecto de Compose en todos los comandos. Comprueba que la base corresponde al entorno elegido. El usuario de Docker necesita permisos de acceso legítimos. No cambies docker.sock.

```bash
export COMPOSE_PROJECT_NAME=opticsflow-lamolina
dc() { docker compose -f compose.yaml -f compose.postgres.yaml --profile api "$@"; }
dc config --quiet
dc ps
sh docker/backup.sh
```

El script crea un archivo privado en private_samples/backups mediante pg_dump -Fc y comprueba que pg_restore pueda listar su contenido. Un archivo sin sufijo .dump no terminó correctamente. Guarda otra copia cifrada fuera del equipo. La interfaz no afirma que exista respaldo sin un registro verificable.

Ensaya la restauración en una base nueva aislada, nunca encima de la activa. El respaldo lógico requiere recrear roles y permisos en un servidor diferente. Solo restaura archivos propios de confianza.

```bash
set -e
archive=/ruta/al/respaldo.dump
trial="restore_$(date +%s)"
dc exec -T postgres createdb -U optics_admin "$trial"
dc exec -T postgres pg_restore --exit-on-error --single-transaction -U optics_admin -d "$trial" < "$archive"
dc exec -T postgres psql -U optics_admin -d "$trial" -v ON_ERROR_STOP=1 -c 'SET search_path=catalog; SELECT * FROM alembic_version; SELECT count(*) FROM productos; SELECT sum(balance) FROM movimientos WHERE id IN (SELECT max(id) FROM movimientos GROUP BY codigo);'
```

Compara esos resultados, compras, ventas y devoluciones con el registro del momento del respaldo. Verifica acceso del rol de aplicación antes de considerar una recuperación. No uses down -v. El ensayo local de desarrollo empleó PostgreSQL 16 temporal, herramientas 18 y un esquema sintético. Para esa combinación se generó SQL con pg_restore y se omitió únicamente SET transaction_timeout, incompatible con el servidor 16. En Compose se usan cliente y servidor de la misma versión.
