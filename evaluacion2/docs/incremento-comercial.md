# Incremento de seguridad y reglas comerciales — Gelato Artesanal

Referencia de diseño: se revisó la arquitectura de Tokyo Noodles para identificar prácticas de trazabilidad, reintentos y comprobantes; la implementación es propia y mantiene FastAPI, SQLite y GraphQL.

| Requisito propuesto | Contrato | Regla | Prueba |
|---|---|---|---|
| R08 compra sin duplicar | POST /api/v1/orders con purchase_key UUID opcional | UUID determinista por usuario y clave; misma solicitud devuelve mismo pedido, datos distintos 409; reserva fija precio del servidor | test_purchase_retry_receipt_and_sales |
| R09 comprobante comercial | GET /api/v1/orders/{id}/receipt | propietario/admin, pedido pagado, JSON descargable no tributario | test_purchase_retry_receipt_and_sales |
| R10 resumen ventas | GET /api/v1/admin/sales | admin, suma de pedidos pagados y conteo pendientes | test_purchase_retry_receipt_and_sales |
| R11 trazabilidad | X-Operation-ID | UUID nuevo en gateway, propagado a subsistemas, logs sin cuerpos ni credenciales | test_operation_id_generated_by_gateway |

Cancelación: pending -> cancelling -> cancelled. Si inventory no responde, queda cancelling; reintentar libera stock de forma idempotente. No confirmar pago en estado intermedio. La reserva persiste su precio y usa transacción SQLite de escritura. Se conserva la compatibilidad con pedidos anteriores sin purchase_key. Si el proceso cae entre reserva y creación, el cliente puede reintentar con la misma clave; no existe reconciliación automática de reservas huérfanas ni garantía distribuida de exactamente una vez. Las claves de la interfaz se conservan en memoria mientras se reintenta; una recarga no garantiza recuperar una clave previa.

La red privada y Docker Secrets se mantienen; PHP monta archivos públicos explícitos. La clave interna sigue siendo compartida, no sustituye Vault con privilegios mínimos. El comprobante es JSON comercial, no tributario; el resumen se limita a pagos ficticios. Carrito multitem, despacho, correo y mensajería quedan pendientes de requisitos oficiales. No se afirma ejecución nueva hasta revisar Actions. Las mejoras posteriores al plazo no cambian retroactivamente la entrega original.

Fuentes de ejecución: GitHub Actions de cada rama, con commit identificable. No mezclar versiones.

## Compra multiproducto distribuida
Orders orquesta y persiste el estado de la compra; Inventory mantiene la reserva atómica y su diario histórico con cantidades y cotización; Payments persiste un pago sandbox único por compra. Las rutas públicas se mantienen, y GET /api/v1/cart/purchases/{id}/payment devuelve el pago al propietario o administrador. La creación y las transiciones son reintentables: clave por usuario, reserva idempotente y pago único; estados creating, confirming y cancelling permiten continuar tras fallos. Las reservas históricas se materializan al consultar el historial o reintentar. No es una transacción ACID entre bases ni existe un reconciliador automático; se requiere reintentar tras un fallo. El diario histórico de Inventory conserva una copia de la cotización y estado de reserva. GraphQL aún no incluye compras multiproducto. Los pagos son simulados.

## GraphQL multiproducto
`myPurchases` agrega Orders (historial autorizado), Inventory (catálogo actual) y Payments (lote privado de hasta 50 IDs autorizados por Orders). Los importes históricos y sabores se conservan aunque cambie o se desactive el producto; `product` puede ser nulo. No hay consulta por ID arbitrario ni acceso público al lote. Se conservan los límites de profundidad, longitud, complejidad y una operación; se rechazan raíces repetidas. Mi cuenta usa esta consulta para mostrar el estado del pedido y del pago. Las mutaciones siguen siendo REST. Si falla un subsistema GraphQL devuelve error; la consulta no garantiza una instantánea ACID entre servicios.

## Analytics privado
Contenedor noveno, red private, sin ports, healthcheck y secreto Docker. GET /api/v1/admin/analytics requiere admin en Gateway y Analytics; las rutas de origen no están publicadas. Agrega historial completo de Orders y pagos confirmados con importe coincidente de Payments; Inventory aporta stock actual. No cuenta pendientes como ingresos; ticket promedio entero CLP, descuentos de compras pagadas, top 5 por unidades y stock bajo <=5 (lista hasta 20). No se envían datos personales al panel. Consultas en vivo, no instantánea distribuida; discrepancias se excluyen y se muestran. Para escala académica, las extracciones de histórico no están paginadas; para producción se recomienda agregación incremental. No se ha medido la carga del dashboard todavía. Prueba API test_analytics.py.

## Recuperación y rate limiting
Orders ejecuta reconciliación cada 10 segundos: recupera reservas pendientes de Inventory sin pedido materializado y reintenta transiciones confirming/cancelling. Operaciones idempotentes; no elimina compras ni libera reservas por tiempo. La ruta de recuperación es privada y requiere identidad system. No hay garantía de recuperación frente a pérdida de bases ni estados históricos contradictorios. Gateway limita solicitudes por IP en ventana de 60 segundos (1200 generales, 120 login/registro, configurables); almacenamiento en memoria, no distribuido, se reinicia con el proceso; detrás del proxy PHP las IP pueden compartirse. Se añade prueba de competencia por una unidad y cancelación repetida. Falta prueba automatizada de caída real de contenedor y medición específica del limitador.
