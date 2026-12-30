# Desarrollo local

Desde la raíz, usa Python 3.12 como en Docker. El rango declarado es 3.10 a 3.14. Las pruebas HTTP necesitan permiso para abrir un puerto efímero en 127.0.0.1.

```bash
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
docker compose config --quiet
```

## Bibliotecas y ejecución sin red

| Dependencia | Uso |
|---|---|
| openpyxl 3.1.5 | Lectura XLSX y creación de libros en pruebas |
| et-xmlfile 2.0.0 | Dependencia de escritura XML de openpyxl |
| defusedxml 0.7.1 | Lectura protegida del XML de compras |
| xlrd 2.0.1 | Lectura de XLS antiguos en la web |

La web y las pruebas anteponen `vendor/` a la ruta de importación. La imagen copia esa carpeta. Para comprobar la independencia de paquetes instalados usa `python3 -S -m unittest discover -s tests -v`.

`requirements.txt` incluye las tres dependencias de `requirements-offline.txt` y añade xlrd. Debe coincidir con `pyproject.toml`. Solo las tres primeras tienen paquetes en `wheels/`. Para instalar el conjunto completo hace falta acceso a xlrd desde otra fuente si no está en caché.

En Ubuntu con Python 3.14, venv y pip disponibles, `bash iniciar.sh --demo` prepara el entorno de compras desde los tres paquetes locales y genera un informe junto al Excel. Si se utiliza uv y falta el intérprete, puede requerirse red. Tkinter solo se necesita para la ventana. Para ejecutar la demostración sin instalación en Linux se puede usar `PYTHONPATH=vendor python3 main.py --demo`.

## Antes de compartir

Revisa `git status --short --ignored` y `git ls-files --others --exclude-standard`. Comprueba las excepciones con `git check-ignore -v web/index.html ejemplos/Monturas.xlsx`. El prefijo ! indica una excepción. Revisa también el contenido de los archivos y los metadatos de Office. Git sigue registrando cambios en archivos que ya están en su índice aunque luego se añada una regla de exclusión.

Para ensayar una copia con los cambios locales sin modificar el índice real, ejecuta este bloque desde la raíz en Bash. Los objetos e índice se escriben en un directorio temporal nuevo. La copia permanece allí para inspección.

```bash
(
  set -eu
  tmp=$(mktemp -d)
  echo "$tmp"
  mkdir "$tmp/objects" "$tmp/tree"
  export GIT_INDEX_FILE="$tmp/index" GIT_OBJECT_DIRECTORY="$tmp/objects"
  export GIT_ALTERNATE_OBJECT_DIRECTORIES="$(git rev-parse --absolute-git-dir)/objects"
  git read-tree HEAD
  git add -- .
  git checkout-index --all --prefix="$tmp/tree/"
  cd "$tmp/tree"
  python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
)
```

No ejecutes Compose en el puerto 8766 si está ocupado. Un nombre de proyecto diferente separa volúmenes, pero el puerto publicado sigue siendo el mismo.

## Validación de 0.2.2

La matriz de CI separa Python 3.12 y 3.14. Ejecuta desde la raíz los comandos siguientes con los intérpretes disponibles. La opción -S permite detectar dependencias accidentales del entorno local.

```bash
python3.12 -BS -W error::ResourceWarning -m unittest discover -s tests -v
python3.14 -BS -W error::ResourceWarning -m unittest discover -s tests -v
git diff --check
docker compose config --quiet
bash scripts/check-docker.sh
```

El último comando necesita Bash, curl, Python 3, Docker con acceso al daemon y Compose v2 con soporte de --wait. La primera construcción puede requerir red para obtener python:3.12-slim. El script usa un proyecto único y FML_HOST_PORT=0. Docker asigna el puerto local. El valor predeterminado del servicio de trabajo sigue siendo 8766.

La comprobación espera a que el formulario responda, consulta la página desde el host, verifica las bibliotecas y el UID/GID, escribe una base de prueba en el volumen y recrea únicamente el contenedor temporal. Comprueba la lectura de la fila y retira los recursos de ese proyecto al salir. Nunca uses down --volumes sobre el proyecto de trabajo.

Antes de actualizar una base real, detén sus escritores en una ventana de mantenimiento y ensaya la migración en una copia respaldada. Consulta la ADR 001. La prueba de salud HTTP no abre el catálogo.

## API 0.3.0 · Día 2

En Ubuntu con Python 3.12 o 3.14 y venv, desde la raíz del repositorio

```bash
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m uvicorn src.opticsflow.presentation.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

requirements-api.txt incluye las dependencias de ejecución y requirements-dev.txt añade HTTPX y coverage. La entrada histórica sigue usando vendor y el lanzador de compras conserva wheels. La API nueva necesita sus dependencias instaladas. Usa un proceso para la sesión local y desactiva el registro de acceso de Uvicorn para evitar guardar rutas con códigos. El middleware registra una línea JSON con ruta parametrizada, estado, duración e identificador.

La configuración se toma del entorno del proceso. Consulta .env.example. Para una sesión de desarrollo descartable ejecuta `export OPTICSFLOW_DATA="$(mktemp -d)"` antes de arrancar. El valor predeterminado es data/api-dev. No apuntes a documentos o volúmenes comerciales. Para usar un token fijo define OPTICSFLOW_TOKEN antes del arranque y no lo incluyas en Git. Uvicorn no carga .env automáticamente con este comando. El puerto de Compose se cambia con OPTICSFLOW_PORT.

Pruebas desde otra terminal

```bash
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
.venv/bin/python -B -W error::ResourceWarning -m unittest discover -s tests_rest -v
.venv/bin/python -m coverage run --source=src/opticsflow -m unittest discover -s tests -v
.venv/bin/python -m coverage run --append --source=src/opticsflow -m unittest discover -s tests_rest -v
.venv/bin/python -m coverage report
```

La suite REST usa HTTPX con transporte ASGI, ciclo de vida explícito y bases temporales. La prueba de sustitución de dependencias usa dependency_overrides. Para probar una copia limpia, usa la ruta absoluta del intérprete virtual original desde el árbol exportado. El modo -S se reserva para la suite histórica porque impide cargar las dependencias del entorno virtual.

### Docker aislado en Ubuntu

```bash
docker info
docker compose --profile api config --quiet
bash scripts/check-docker.sh
```

El script crea un proyecto desechable con puertos dinámicos, comprueba ambas imágenes, importa un XLSX sintético, solicita PDF y ZPL y recrea los contenedores de prueba para comprobar sus volúmenes. Para mantener levantada solo la API en 8000 con el servidor de trabajo intacto, usa un proyecto nuevo con ese puerto libre.

```bash
docker compose -p opticsflow-api-demo --profile api up --build --wait api
curl -fsS http://127.0.0.1:8000/health/ready
```

Para detener solo ese proyecto de demostración ejecuta `docker compose -p opticsflow-api-demo --profile api down`. El puerto 8766 y el volumen fml del proyecto anterior quedan independientes.

## Día 3 · Pruebas aisladas

Consulta [el procedimiento de PostgreSQL](MIGRATIONS.md). Desde la raíz con el entorno de desarrollo activo, ejecuta las suites por separado. Para la última exporta OPTICSFLOW_TEST_URL con una URL postgresql+psycopg de una base desechable terminada en _test y permisos para crear esquemas. Cada prueba elimina únicamente su esquema temporal.

```sh
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
python -m unittest discover -s tests_persistence -v
python -m unittest discover -s tests_rest -v
python -m unittest discover -s tests_postgres -v
```

La matriz SQLite usa Python 3.12 y 3.14. El trabajo de integración usa Python 3.12 y PostgreSQL 16 en una red efímera. La URL de pruebas debe estar separada del catálogo de uso diario.
