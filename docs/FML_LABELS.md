# FML Original Monturas v2

## Identidad

OpticsFlow es el nombre técnico. La interfaz React usa FML Ópticas, La Molina y la paleta extraída del PNG original. Los valores del perfil están en `frontend/src/brand.ts`. El diseño de impresión v2 tiene su propia leyenda fija para impedir que una preferencia de pantalla modifique el texto físico. La sede visible no cambia registros ni filtra datos.

En `frontend/` ejecuta `npm run dev` para el perfil comercial o `npm run dev -- --mode demo` para OpticsFlow con la plantilla anterior. Para compilar la demostración usa `npm run build -- --mode demo`. Los perfiles usan la misma API configurada. Para una demostración utiliza una base independiente con datos sintéticos.

Solo los recursos de `frontend/src/assets/` están destinados al frontend distribuible. El logo es una copia sin alterar del original. Las fotos JPEG de `frontend/Logo/etiquetas/` permanecen locales y excluidas de Git, Vite y ambos contextos Docker. No copies fotos al directorio público.

## Geometría y compatibilidad

La etiqueta completa mide 63,4 × 15,5 mm. La cuadrícula heredada de la SEWOO LK-B24 usa 507 × 124 puntos a 8 puntos/mm, redondeando el ancho al entero más cercano. Se reutiliza Code 128 C con cuatro pares de dígitos, control módulo 103 y barras de dos puntos por módulo. El código se trata como texto de ocho caracteres.

Las fotos muestran el puente a la derecha del código y a la izquierda del producto. La propuesta plana deja una zona central libre. La categoría va en negrita, el precio junto a la marca y el modelo debajo. El título y los números se centran respecto al símbolo. Las posiciones, fuentes y reserva central son aproximaciones visuales. Las fotos carecen de escala para determinar la geometría del troquel, el sentido de alimentación y los márgenes efectivos. ZPL utiliza fuentes residentes y su apariencia depende del equipo.

Los clientes anteriores conservan v1 sin parámetros. Los POST de `/api/v1/labels/preview`, `/pdf` y `/zpl` aceptan los parámetros de consulta `template=v1|fml-v2`, `x_mm` e `y_mm`. La vista previa acepta `face=full|product|barcode`. La vista parcial recorta la visualización. Las descargas del panel y la prueba usan siempre la etiqueta completa. La validación genérica de catálogo sigue correspondiendo a v1. Verifica la vista previa de la plantilla elegida antes de imprimir un lote.

## Prueba física pendiente

1. Selecciona una variante sintética y revisa ambas caras. Empieza en cero. Si una línea no cabe, revisa el contenido o usa el respaldo. El sistema no recorta texto para hacerlo caber.
2. Configura el soporte real en el controlador. Imprime una sola copia al 100 %, sin encabezados, pies ni márgenes. Como referencia usa el PDF de prueba sin ajuste de página.
3. Mide el papel, el puente y la posición de ambos bloques. Dobla la etiqueta y comprueba la orientación. X positiva mueve a la derecha e Y positiva hacia abajo. Cada paso equivale a 0,125 mm. Los cambios se redondean a puntos enteros y duran mientras se mantiene abierta la vista.
4. Comprueba que la zona blanca del código permanezca libre. Escanea y compara los ocho caracteres, incluidos ceros iniciales. Repite con el precio más largo habitual. Verifica la emulación ZPL y las fuentes antes de usar ese formato.
5. Si una cara queda bien y la otra no, registra las distancias reales para ajustar la plantilla. Un desplazamiento global no modifica la separación entre caras.

No se ha probado la impresora ni el lector físico. Las pruebas automáticas comprueban geometría digital, contenido, barras y apertura simulada del diálogo de impresión.
