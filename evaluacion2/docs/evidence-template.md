# Matriz de trazabilidad y resultados de Unidad 2

Versión: `08a5bb6bd1961801da5222c571bad0b74f591594`. Fecha: 29-11-2026 UTC. Fuente: [RUN-EV2-20261129](https://github.com/motta-kors/T1-PR1/actions/runs/46295211409); [detalle y recursos](ci-results.md). E02 identifica el log del job, E03 el artefacto de pytest y carga. Las filas corresponden a aserciones de las diez pruebas, no a doce pruebas distintas.

| ID | Requisito/pantalla | Servicio | Prueba | Esperado y observado según aserciones aprobadas | Evidencia |
|---|---|---|---|---|---|
| T01 | R01 catálogo | S01 | test_catalogo_anonimo | 200 y lista JSON | E02/E03 |
| T02 | R05 historial sin sesión | S11 | test_pedidos_sin_token | 401 | E02/E03 |
| T03 | Seguridad de rutas | gateway | test_gateway_no_expone_rutas_internas | 404 en ruta no publicada | E02/E03 |
| T04 | R03/R04 cuenta | S06–S09 | test_roles_y_graphql | registro 201, login y perfil 200; logout invalida token | E02/E03 |
| T05 | R02 administración | S03 | test_roles_y_graphql | alta desde cliente 403 | E02/E03 |
| T06 | R05 pedido ajeno | S10/S12/S14 | test_ajeno_admin_y_stock | propietario 200, otro cliente 403; total calculado 5000 | E02/E03 |
| T07 | R05 stock insuficiente | S10 | test_ajeno_admin_y_stock | 409 | E02/E03 |
| T08 | R05 cancelación | S13 | test_ajeno_admin_y_stock | cancelación 200; stock vuelve a 3; repetición 409 | E02/E03 |
| T09 | R06 pagos simulados | S14/S15 | test_sandbox_payment_idempotence | confirmación repetida idempotente; pedido paid | E02/E03 |
| T10 | R07 historial | S16 | test_graphql_limits / test_roles_y_graphql | consulta permitida y rechazo de introspección/exceso de nodos | E02/E03 |
| T11 | R01 carga | S01 | load_test.py | 600 lecturas sin error; p95 295,01 y 469,45 ms | E02/E03 |
| T12 | R05 integridad precio | S10 | test_order_rejects_client_supplied_price | rechazo de precio enviado por cliente | E02/E03 |
| T13 | R01 acceso público | S01 | test_catalogue_remains_public | catálogo accesible | E02/E03 |
| T14 | Validación y rutas | gateway/auth | test_validation_and_routing | ruta inválida rechazada; alta sin sesión 401; registro inválido 422 | E02/E03 |

## Evidencias visuales
Pendientes en la versión de Unidad 2: captura de catálogo y pedido en navegador, consulta GraphQL asociada a un pedido visible y prueba móvil. No se adjuntan imágenes ficticias. Las evidencias de otra rama no certifican esta versión.

## Pendientes
Pruebas controladas de caída/recuperación, acceso directo desde red interna sin credencial, vencimiento de sesión, cobertura integral de contratos y revisión del caso oficial. Los resultados respaldan un prototipo académico, no seguridad de producción.
