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
