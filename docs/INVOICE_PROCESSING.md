# Lectura de comprobantes

Se recomienda XML cuando hay varias representaciones del mismo comprobante. La API admite un archivo por vista previa. Esta función interpreta campos para conciliación interna y carece de validación fiscal ante SUNAT.

| Origen | Estrategia | Revisión |
|---|---|---|
| XML UBL Invoice | defusedxml con DTD y entidades prohibidas. Namespaces Invoice, CBC y CAC. | Emisor, cliente, condiciones, unidad, descuentos, valor neto, precio alternativo tipo 01, impuestos y total pagadero. |
| PDF con texto | Poppler pdfinfo y pdftotext con layout. | Perfil de referencia más descripción o perfil óptico con marca, modelo, color y calibre. |
| PDF escaneado | Rasterización por página con pdftoppm si hay poco texto o faltan patrones monetarios. | Igual que en fotografía. Una página con texto parcial puede requerir intervención. |
| JPG, JPEG, PNG, WEBP | Pillow orienta según EXIF, convierte a grises, filtra ruido y ajusta contraste. Tesseract usa spa y salida TSV. | La confianza media por página resume palabras reconocidas. No mide certeza contable ni comprueba que la tabla esté completa. |

El límite es 10 MB por archivo, 15 páginas por PDF, 5 páginas que requieran OCR, 16 megapíxeles por imagen y 300 líneas. Los comandos tienen tiempo máximo. Las carpetas temporales privadas contienen el archivo durante la lectura. El servicio no envía documentos fuera del equipo y no guarda el archivo binario. La interfaz remite como evidencia la extracción, incluidas páginas de texto truncadas a 20 000 caracteres. Trata la base, sus copias y la vista previa como material privado. La evidencia se recibe del navegador y no equivale a una firma del archivo.

## Configuración

Instala las dependencias Python dentro de .venv con requirements-dev.txt. El Dockerfile de API incluye poppler-utils, tesseract-ocr y tesseract-ocr-spa. Comprueba disponibilidad con estos comandos en el entorno que ejecuta FastAPI

```bash
pdfinfo -v
pdftotext -v
pdftoppm -v
tesseract --list-langs
```

Debe aparecer spa para OCR. Sin Tesseract funcionan el registro manual, XML y los PDF digitales con texto suficiente. Para ejecutar OCR sin instalar herramientas globales usa el contenedor o configura PATH, LD_LIBRARY_PATH y TESSDATA_PREFIX hacia una distribución local de confianza. Los tests de OCR usan además DejaVu Sans.

## Extensión y límites

Implementa parse(raw) y registra el adaptador en STRATEGIES. Si cambia la tabla, añade un perfil en infrastructure/invoices/text.py y su detección de encabezado. El lector reconoce formatos comunes de cantidad, unidad y decimales y conserva descripciones incompletas para revisión. La lectura de descuentos múltiples, cargos, pagos adelantados, impuestos múltiples, texto inclinado y columnas movidas requiere revisión manual. El campo basis es una propuesta del perfil. Verifica si corresponde al costo neto o con impuestos.

Las pruebas usan únicamente ejemplos sintéticos. Cubren un PDF de diez líneas y doce unidades en dos páginas, una disposición óptica de 28 unidades, XML con namespaces e imágenes generadas en memoria. Sigue pendiente medir precisión con documentos originales autorizados.
