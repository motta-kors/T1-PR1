# Mejoras Gelato Artesanal — evaluacion-2

Inspiración de prácticas: [Tokyo Noodles](https://github.com/black-flight/Repositorio-Desarrollo-Web-y-M-vil), sin copiar código. Se conservan la arquitectura, los colores de colores.css y las páginas originales.

- GET /api/v1/reports/sales: solo administrador, resumen acumulado de pedidos y ventas pagadas en CLP.
- GET /api/v1/orders/{id}/receipt: propietario o administrador, solo pedido pagado; comprobante comercial no tributario.
- X-Operation-ID generado por gateway y propagado a servicios Python REST; no registra tokens o cuerpos. GraphQL no propaga todavía ese identificador.
- Panel visible según rol de sesión; el servidor mantiene la autorización independiente.
- Montajes web explícitos para evitar publicar secretos o .git.
- Pruebas API y navegador P07; ejecución automatizada en ambas ramas. Consultar Actions por SHA: no afirmar éxito hasta que termine.

Pendientes: carrito multiproducto transaccional, idempotencia de creación de pedidos, correo y despacho si el caso lo requiere, credenciales independientes/Vault, caída y recuperación de dependencias. No se migra SQLite ni se añade mensajería sin requisito justificado.
