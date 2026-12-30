# Bitácora de aprendizaje

## Fase 1.1 · Reproducibilidad

- **Índice de Git.** El índice es la lista preparada para el próximo commit. Una prueba podía pasar gracias a un Excel presente en el disco pero ausente de esa lista. Exportar un índice temporal permite detectar esa diferencia sin cambiar el staging real.
- **Contexto Docker.** Git decide qué archivos puede recibir un colaborador. Docker decide qué archivos recibe el constructor. Por eso la imagen necesita su propia lista de entradas y conserva vendor, aunque prescinda de ejemplos y facturas.
- **Dependencias.** Una carpeta importable y un paquete instalable son recursos distintos. La copia local de xlrd permite leer XLS, pero pip necesita una distribución para instalarlo. El lanzador de compras solo solicita las tres disponibles en wheels.
- **Recursos HTTP.** Una respuesta 403 también puede mantener abierto un flujo. El bloque with garantiza su cierre aunque falle la aserción sobre el estado.
- **Alcance de las pruebas.** Recibir HTML confirma que el servidor entrega la página. Ejecutar JavaScript, escanear una etiqueta y verificar la impresión física son comprobaciones independientes.
