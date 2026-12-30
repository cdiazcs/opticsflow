# Arquitectura de OpticsFlow

## De los módulos originales al monolito modular

Antes de la fase 1.4, app.py mezclaba HTTP y SQL. catalogo.py agrupaba Excel, validación, identidad, transacciones y migraciones. etiquetas.py importaba el catálogo completo para comprobar ocho dígitos. Una dependencia inversa desde catálogo hacia los avisos de impresión podía cerrar un ciclo.

La aplicación web sigue ejecutándose en un proceso. app.py conecta las dependencias y conserva el punto de entrada. catalogo.py y etiquetas.py adaptan las importaciones históricas. Los módulos internos nunca importan estas fachadas. Python resuelve src.opticsflow desde la raíz del proyecto mediante paquetes de espacio de nombres.

```mermaid
flowchart TD
  Boot["app.py · composición"] --> HTTP["presentation/http/handlers.py"]
  Boot --> DB["infrastructure/database"]
  Boot --> Excel["infrastructure/excel"]
  Boot --> Print["infrastructure/printing"]
  HTTP --> Cases["application · registro, consulta, preselección y lotes"]
  Cases --> Port["application/ports.py · ProductRepository"]
  Cases --> Domain["domain · producto, identidad y errores"]
  DB -. implementa .-> Port
  DB --> Domain
  DB --> SQLite[("SQLite")]
  Excel --> Domain
  Print --> Domain
  CLI["main.py · CLI o Tkinter"] --> Compras["src/fml_optics/compras.py"]
  Compras --> Report["Informe HTML local"]
```

Las flechas muestran dependencias de código y composición. Durante una petición, el caso de uso recibe un repositorio concreto. El protocolo solo describe las operaciones requeridas. La implementación SQLite y el doble en memoria se pueden sustituir sin cambiar el registro.

## Recorrido de una petición

1. El manejador HTTP comprueba Host, token y JSON. Las dependencias inyectadas incluyen una fábrica de repositorios, el lector y las funciones de impresión.
2. Para guardar, la fábrica abre una conexión por petición y comprueba la migración. registrar entra en una sola transacción por lote. El repositorio ejecuta SQL y devuelve diccionarios. La aplicación decide si insertar, omitir o informar de conflicto.
3. SQLite confirma al salir correctamente y revierte ante excepciones. La fábrica cierra la conexión y traduce errores SQLite a RepositoryError conservando su causa. HTTP mantiene 400 para entradas y conflictos, y 503 para persistencia.
4. Para exportar, preparar recupera la selección y comprueba cantidades. El generador recibe filas y copias sin necesitar una conexión abierta.

El dominio valida precios con Decimal y conserva el formato de dos decimales del contrato. Se mantienen juntas en products.py la normalización y validación de la ficha. La [ADR 002](decisions/002-modular-architecture.md) documenta las alternativas y los costes.

## Catálogo e impresión

El navegador obtiene un token al cargar la página y lo devuelve en X-FML. Es compartido por proceso y no identifica usuarios. La web envía el libro dos veces a /excel para consultar hojas y leer una selección. El operador revisa los datos antes de llamar a /guardar.

El formulario manual usa la misma operación. Cada lote de hasta 5000 filas comienza con BEGIN IMMEDIATE. Se comprueban código y variante. Un registro idéntico salvo copias se omite. Un conflicto revierte el lote. La clave representa una tupla normalizada de marca, modelo, color y talla mediante un arreglo JSON con índice único. Consulta la [decisión de identidad](decisions/001-variant-identity.md). La preselección en /validar aplica las mismas reglas de producto sin escribir en SQLite.

La vista previa usa /vista. Las descargas /pdf y /zpl consultan los productos guardados. Comparten coordenadas y barras con la vista previa. Algunos textos válidos para el catálogo pueden exceder el espacio de impresión. Las copias no modifican existencias.

## Compras

El comparador busca coincidencias exactas de modelo, marca ambigüedades y permite comparar costos netos. Guarda el informe junto al XLSX. No escribe en el catálogo. La simulación de la ventana usa el lote seleccionado, mientras que el demo de terminal usa ambos documentos sintéticos.
