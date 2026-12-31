# ADR 005 · Cliente modular de gestión

## Contexto

FastAPI ya valida productos, importaciones e impresión. El navegador necesita compartir selección entre pantallas y actualizar indicadores tras escrituras. La interfaz histórica debe seguir disponible.

## Decisión

Usar React con TypeScript estricto y Vite en frontend. React Router conserva filtros y página en la URL. TanStack Query gestiona datos remotos y cancelación. React Hook Form y Zod comprueban los campos requeridos, dejando al servidor la identidad, el precio y la impresión. La selección temporal de etiquetas viaja en el estado de navegación. El cliente obtiene X-FML mediante una sesión local en memoria. Vite y Nginx evitan abrir CORS.

## Alternativas y consecuencias

Ampliar el HTML anterior habría acoplado la nueva navegación al servidor histórico. Un almacén global adicional duplicaría la caché remota. El enfoque elegido exige mantener herramientas Node, contratos y pruebas de navegador. La vista de gráficos se carga por separado. La sesión local no aporta identidad individual ni permisos multiusuario. El flujo de trabajo requiere una API local con sesión habilitada.
