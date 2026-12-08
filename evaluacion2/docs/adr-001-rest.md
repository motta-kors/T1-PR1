# ADR-001: REST interno frente a gRPC y analítica separada
Estado: decisión provisional; evidencia histórica disponible para concurrencia 5, pendiente de nueva matriz de carga.

## Contexto
Sistema académico de catálogo, clientes, inventario, pedidos y pago ficticio.
No se han documentado requisitos de streaming, análisis masivo ni concurrencia intensiva.
La documentación del profesor indica que el backend debe representar eventos de la web; la integración visual completa no se exige en esta entrega.

## Opciones evaluadas
1. REST HTTP entre servicios privados con contratos JSON.
2. gRPC tipado para streaming o comunicación de muy alta demanda.
3. Servicio de analítica especializado, alimentado de eventos o réplicas.

## Decisión
REST interno como opción inicial; GraphQL privado agrega orders+inventory.
No se implementa gRPC sin evidencia de necesidad. La rama evaluacion-3 ya incluye un servicio privado de analítica comercial que agrega datos persistentes de pedidos, pagos e inventario.

## Validación necesaria
Ejecutar `python tests/load_test.py --requests 200 --concurrency 10` con el sistema levantado.
Registrar versión del entorno, objetivos p95, throughput, porcentaje de errores, CPU y RAM (`docker stats --no-stream`).
Repetir con distintas concurrencias y pruebas de fallo. No afirmar que REST es superior sin datos medidos.

## Evidencia y criterios
La ejecución histórica documentada en ci-results.md corresponde a 100 solicitudes, concurrencia 5, p95 132,86 ms, 48,31 req/s y cero errores. No es comparable directamente con una ejecución de 50 usuarios ni representa el commit actual. La matriz CI archivará resultados independientes para concurrencias 5, 10 y 50, junto a recursos y SHA. Como objetivo académico provisional se propone cero errores y p95 inferior a 1000 ms; no constituye un SLA ni una medición obtenida.

## Consecuencias
- Menor complejidad operativa.
- El modelo de carga real podría justificar rediseño.
- No evita que se requieran reintentos, idempotencia y seguridad entre servicios.
