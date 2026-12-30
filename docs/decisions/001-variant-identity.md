# ADR 001 · Identidad de variante

Estado aceptado en la fase 1.3. Afecta al catálogo SQLite de etiquetas.

## Contexto y problema

Un código comercial identifica una ficha. Dos códigos tampoco pueden representar la misma combinación de marca, modelo, color y talla. La clave anterior unía los campos con una barra vertical. Las parejas («A|B», «C») y («A», «B|C») se convertían en A|B|C. Separar esa clave no recupera los límites originales.

## Alternativas

- Prohibir el separador invalidaría fichas legítimas. Escaparlo obligaría a mantener un protocolo propio.
- Un índice UNIQUE compuesto sobre cuatro columnas normalizadas ofrece búsquedas por prefijos. Requiere mantener esas columnas y retirar la restricción única antigua para evitar sus colisiones. Un índice de expresiones también exige reproducir la normalización Unicode de Python en SQLite.
- Una tupla en Python y un arreglo JSON en la columna ya indexada conservan el esquema y soportan comillas, separadores y campos vacíos.

## Decisión

Usar la tercera alternativa. Aplicar clean y quitar los espacios en cada componente de la tupla, siempre en el orden marca, modelo, color, talla. Serializar con json.dumps, separadores compactos y el escape ASCII predeterminado. El código de ocho dígitos conserva su clave primaria de texto. La categoría y el precio participan en la comparación de una ficha repetida. Las copias no modifican esa identidad.

## Migración del esquema anterior

Antes de desplegar, detener los escritores antiguos, respaldar la base y ensayar sobre una copia. La primera apertura con user_version 0 toma BEGIN IMMEDIATE y vuelve a comprobar la versión bajo el bloqueo. Crea la tabla si falta. Sustituye las claves por identificadores rowid temporales de tipo BLOB, distintos de las claves TEXT, para evitar conflictos transitorios entre formatos. Reconstruye las claves desde las cuatro columnas originales y actualiza solo variante. El índice UNIQUE sigue activo. Se graba user_version 1 en la misma transacción.

Un conflicto o error revierte todas las claves y la versión. Examinar las fichas en una copia antes de reintentar. No se fusionan ni eliminan registros. La versión 1 evita repetir el trabajo y cualquier otra versión desconocida se rechaza. Para volver al programa anterior se requiere restaurar el respaldo previo y conciliar cualquier escritura posterior. No mezclar escritores de ambas versiones.

## Consecuencias y coste

El valor interno variante de /listar cambia de formato. Los clientes deben usar los campos originales. Los nuevos escritores deben compartir la serialización, pues UNIQUE compara el texto almacenado. La normalización conserva la equivalencia entre referencias que solo difieren en espacios.

Para N productos y longitud máxima L por identidad, generar la clave requiere O(L) tiempo y espacio. El índice requiere O(log N) comparaciones, cada una de hasta O(L). Con longitudes acotadas la migración realiza O(N log N) trabajo y mantiene O(N) filas en memoria por fetchall, además del diario transaccional de SQLite. La preselección de B filas requiere O(B) tiempo esperado y espacio con esas mismas cotas. La apertura posterior solo consulta la versión.
