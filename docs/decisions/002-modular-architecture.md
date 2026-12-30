# ADR 002 · Monolito modular con persistencia intercambiable

Decisión aceptada en la fase 1.4. Consulta el [diagrama y flujo HTTP](../ARCHITECTURE.md).

## Contexto

La aplicación web combinaba SQL con HTTP y reglas comerciales. Para probar la selección de etiquetas hacía falta construir una petición o reproducir su lógica. El lector de compras tiene reglas propias para los códigos y la conciliación. Compartir esa validación con el catálogo cambiaría su comportamiento.

## Decisión

Conservar el despliegue único y separar dominio, aplicación, infraestructura y presentación. Las fachadas de raíz mantienen los puntos de entrada. El código nuevo importa módulos internos mediante referencias relativas. El dominio usa la biblioteca estándar. La aplicación conoce el dominio y define ProductRepository como Protocol. La infraestructura convierte filas SQLite a diccionarios, preserva el esquema y mantiene la [identidad versionada](001-variant-identity.md).

La aplicación delimita la operación atómica con repo.transaction(). SQLite toma BEGIN IMMEDIATE antes de consultar duplicados. Si una fila falla, la excepción alcanza el gestor de contexto y revierte el lote antes de llegar a HTTP. Los métodos de inserción nunca confirman por separado.

app.py inyecta las dependencias en el manejador mediante una dataclass inmutable. Los casos de uso reciben argumentos explícitos. El lector Excel y los generadores son funciones intercambiables. La preselección y la preparación del lote funcionan sin conocer archivos ni plantillas físicas.

## SOLID aplicado

- **S**. Cada módulo tiene una razón concreta de cambio. Una nueva consulta SQL pertenece al adaptador.
- **O**. Otro repositorio puede implementar las operaciones que consume la aplicación.
- **L**. Cualquier sustituto debe preservar orden de consulta, detección de coincidencias y rollback. El doble en memoria permite probar esas expectativas funcionales. La concurrencia se comprueba con SQLite real.
- **I**. El protocolo se limita a cinco operaciones del catálogo. Los casos de uso que solo validan filas no reciben un repositorio. Si aparecen consumidores con necesidades distintas, se puede dividir el protocolo.
- **D**. La aplicación define el contrato. El punto de entrada decide qué implementación proporcionar. No hay un registro global de servicios.

## Alternativas

Mantener las fachadas con SQL habría dejado la aplicación acoplada al motor. Una clase abstracta obligaría a heredar para implementar un contrato que Python puede expresar mediante tipado estructural. Separar procesos añadiría coordinación remota a una operación que hoy cabe en una sola transacción.

## Consecuencias

La aplicación se prueba con datos en memoria y sin servidor. Se conservan los contratos HTTP y el diseño físico. El coste es seguir llamadas entre más archivos y mantener temporalmente dos rutas de importación. Los diccionarios preservan el contrato actual, pero su tipo no comprueba individualmente cada campo. El protocolo tampoco garantiza por sí solo la semántica transaccional. Las pruebas de integración siguen siendo necesarias.
