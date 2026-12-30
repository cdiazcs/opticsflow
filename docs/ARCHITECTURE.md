# Arquitectura de OpticsFlow

Hay dos puntos de entrada independientes. El contenedor ejecuta únicamente la web.

```mermaid
flowchart LR
  UI["web/index.html"] -->|HTTP| API["app.py"]
  API --> CAT["catalogo.py"]
  CAT --> DB[("SQLite")]
  API --> DB
  API --> ET["etiquetas.py"]
  ET --> OUT["SVG, PDF y ZPL"]
  CLI["main.py o Tkinter"] --> CMP["compras.py"]
  CMP --> REPORT["Informe HTML local"]
```

## Catálogo e impresión

El navegador obtiene un token al cargar la página y lo devuelve en X-FML. Es compartido por proceso y no identifica usuarios. La web envía el libro dos veces a /excel para consultar hojas y leer una selección. El operador revisa los datos antes de llamar a /guardar.

El formulario manual usa la misma operación. Cada lote de hasta 5000 filas comienza con BEGIN IMMEDIATE. Se comprueban código y variante. Un registro idéntico salvo copias se omite. Un conflicto revierte el lote. La clave de variante concatena marca, modelo, color y talla con un separador que puede aparecer en el texto.

La vista previa usa /vista. Las descargas /pdf y /zpl consultan los productos guardados. Comparten coordenadas y barras con la vista previa. Algunos textos válidos para el catálogo pueden exceder el espacio de impresión. Las copias no modifican existencias.

## Compras

El comparador busca coincidencias exactas de modelo, marca ambigüedades y permite comparar costos netos. Guarda el informe junto al XLSX. No escribe en el catálogo. La simulación de la ventana usa el lote seleccionado, mientras que el demo de terminal usa ambos documentos sintéticos.
