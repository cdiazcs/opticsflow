# ADR 006 · Extracción local y revisión de compras

## Contexto

UBL conserva campos semánticos. Un PDF conserva posiciones y una fotografía conserva píxeles. El costo indicado puede incluir impuestos aunque la base de línea los excluya. Una referencia de proveedor puede abarcar varios colores.

## Decisión

La interfaz InvoiceParser y el registro STRATEGIES seleccionan un lector local. Los perfiles de tabla interpretan encabezados y columnas, sin identificar personas ni fijar resultados por factura. El resultado editable separa datos extraídos, evidencia visual en texto, importes declarados y distribución. Se comparte line_fields con la utilidad anterior.

La confirmación humana reserva el efecto sobre stock. El documento se deduplica desde el primer guardado y su versión evita confirmar una revisión obsoleta. Las entradas se agregan por código. La relación purchase_allocations conserva las líneas que originaron cada movimiento. La anulación compensa unidades y retiene el historial.

## Alternativas y costos

La confirmación directa desde OCR puede introducir existencias incorrectas. Un servicio OCR externo expondría documentos fuera del equipo. Un procesador único por coordenadas fallaría ante cambios de plantilla. El procesamiento local añade Poppler, Pillow, Tesseract y datos de español, consume CPU y requiere revisar formatos nuevos. La instantánea contiene información sensible y requiere la misma protección que el catálogo. La aplicación permanece limitada al entorno local de desarrollo.
