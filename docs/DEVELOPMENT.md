# Desarrollo local

Desde la raíz, usa Python 3.12 como en Docker. El rango declarado es 3.10 a 3.14. Las pruebas HTTP necesitan permiso para abrir un puerto efímero en 127.0.0.1.

```bash
python3 -W error::ResourceWarning -m unittest discover -s tests -v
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

Para ensayar una copia sin commits, ejecuta este bloque desde la raíz en Bash. Los objetos e índice se escriben en un directorio temporal nuevo. La copia permanece allí para inspección.

```bash
(
  set -eu
  tmp=$(mktemp -d)
  echo "$tmp"
  mkdir "$tmp/objects" "$tmp/tree"
  export GIT_INDEX_FILE="$tmp/index" GIT_OBJECT_DIRECTORY="$tmp/objects"
  git add -- .
  git checkout-index --all --prefix="$tmp/tree/"
  cd "$tmp/tree"
  python3 -S -m unittest discover -s tests -v
)
```

No ejecutes Compose en el puerto 8766 si está ocupado. Un nombre de proyecto diferente separa volúmenes, pero el puerto publicado sigue siendo el mismo.
