# Protocolo v1 — previo a ejecución
Base semana-14; versión evaluada: git rev-parse HEAD. Requisitos R01–R07 inferidos de Unidad 2, pendientes de confirmar con caso oficial. Entorno Docker local, Chromium, 1280x800 y 390x844 emulado; datos ficticios y cuentas visitante/cliente/admin. Registrar versiones efectivas y ejecutor en cada RUN. Riesgo alto: pérdida de stock, cobros duplicados, fuga de datos; medio: catálogo inaccesible.
| Requisito | Flujo / pantalla | Rol | Servicios | CA observable | Prueba |
|---|---|---|---|---|---|
| R01 | F01 catálogo | visitante | inventory | CA01 listado coincide con GET y muestra stock | P01 |
| R02 | F04 administración | admin/cliente | inventory/auth | CA02 alta/edición/baja autorizada; cliente recibe 403 | P04 |
| R03 | F03 cuenta | cliente | auth | CA03 registro/login/logout; token inválido rechazado | P03 |
| R04 | F03 perfil | cliente | clients | CA04 nombre propio coincide con GET me | P03 |
| R05 | F02 pedido | cliente | orders/inventory | CA05 pedido persistido y stock decrementado; insuficiente 409 | P02 |
| R06 | F02 pago | cliente/admin | payments/orders | CA06 pago simulado único y confirmación autorizada | P02/P05 |
| R07 | F03 historial | cliente | graphql/orders/inventory | CA07 muestra solo pedidos propios y producto; error no se oculta | P03/P06 |
## Protocolos
P01: crear producto ficticio con admin, abrir inicio sin sesión, cotejar nombre/stock con respuesta GET; detener inventory, recargar, exigir error comprensible, reiniciar y comprobar recuperación. P02: stock 3 precio 2500, cliente pide 2, verificar pedido 5000 y stock 1 por API; intentar 2 adicionales, exigir 409 sin cambio; repetir pago del mismo ID y comparar identificador; recargar e iniciar sesión, verificar historial. P03: dos cuentas nuevas, pedido de A, B consulta historial y no lo ve, GET directo ajeno 403; cerrar sesión y comprobar 401, comprobar perfil propio. Expirar token en entorno aislado mediante actualización de expires en auth.db y verificar aviso de sesión. P04: admin crea/edita/desactiva, cliente intenta alta y recibe 403. P05: administrador confirma pago simulado dos veces, estado paid y misma operación; cliente no puede confirmar. P06: consulta GraphQL de más de 40 nodos rechazada; detener inventory y comprobar error en historial, restaurar.
Ejecutar P01–P03 dos veces independientes por viewport con datos nuevos; conservar todos los resultados. P04–P06 también obligatorios. Las pruebas automatizadas cubren un subconjunto; ejecutar manualmente los controles restantes. Antes de cada prueba registrar datos, rol y versión; al terminar restaurar entorno ficticio. No se evalúa rendimiento en este protocolo.
Evidencia: capturas sin credenciales, respuesta depurada (sin tokens/cookies/contraseñas), ID pedido/producto y logs asociados, consulta posterior independiente. No adjuntar HAR ni trazas crudas. Resultado esperado no equivale a observado.
