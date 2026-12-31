# Plan de versiones

Cada entrega debe incluir una prueba repetible, instrucciones y las limitaciones que siguen abiertas.

| Entrega | Problema | Criterio para cerrar |
|---|---|---|
| 0.2.1 | Reproducibilidad | Clonar en una carpeta limpia, ejecutar pruebas y obtener tres páginas con las dos variantes ficticias. Verificar el trabajo de GitHub Actions al subir. |
| 0.2.2 | Arquitectura modular y entrega | Validar la suite en Python 3.12 y 3.14 y comprobar la persistencia en un contenedor aislado. |
| 0.3.0 | API REST | Validar catálogo, bajas, importación y etiquetas con una base de desarrollo aislada. |
| 0.3.x | Fidelidad de impresión | Calibrar con etiqueta de referencia. Probar tres variantes, un modelo largo y dos copias iguales. Registrar medida, avance, lectura exacta y coincidencia en caja. No cerrar si hay recortes. |
| 0.4.0 | PostgreSQL opcional | Validar Compose y CI antes de publicar. |
| 0.4.x | Importación y catálogo | Informar número de fila original, motivo y sugerencia para cada conflicto. Editar precio con historial y repetir el lote sin duplicarlo. Confirmar el sistema responsable de asignar códigos. |
| 0.5.0 | Panel e inventario | Integrar React con el catálogo, las etiquetas y el kardex local. |
| 0.6.0 | Compras | Integrar el comparador XML con confirmación de variantes. No registrar dos veces una misma línea de factura. |
| Futura | Ventas y reposición | Conciliar unidades y ventas netas por fecha, sede y variante, incluyendo devoluciones. Mostrar cobertura de datos y omitir recomendaciones si no alcanza. |
| 1.0 | Entrega | Restaurar copia en un entorno vacío, publicar demo con datos sintéticos, documentar arquitectura y medir tiempos y errores antes y después. |

## Primera tarea de ingeniería

Implementar un diagnóstico por fila para XLS y XLSX. Conservar número de hoja y fila antes de filtrar vacíos. Clasificar cada fila como nueva, ya registrada, incompleta o conflictiva. No modificar el catálogo durante el análisis. Añadir un Excel de prueba con las cuatro situaciones y verificar que las cantidades sumen el total leído.

## Registro de la prueba física

| Fecha | Perfil y controlador | Medida real | Código ficticio esperado | Leído | Avance | Recortes | Resultado |
|---|---|---|---|---|---|---|---|
| Pendiente | LK-B24 | | 00009001 | | | | |

Medir el mismo lote en el flujo anterior y el nuevo. Repetir tres veces, guardar la mediana de minutos por lote, las correcciones manuales y las reimpresiones necesarias. No publicar datos de clientes, costos ni resultados supuestos.
