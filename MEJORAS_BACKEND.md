# Registro de mejoras del backend — Frío Natural

Rama de trabajo: `mejoras-backend`, creada desde `evaluacion-3`. Las ramas originales no se modifican.

## 2026-12-07 — Corrección del API Gateway

Archivo: `evaluacion2/gateway/main.py`.

Commit: [88d3802](https://github.com/motta-kors/T1-PR1/commit/88d38020e2e47a7fe124ec8454b04f5df27c7bb7).

| Antes | Cambio realizado | Beneficio esperado |
| --- | --- | --- |
| Dos mecanismos de trazabilidad y dos variables de contexto | Se conserva `install_trace` y el `operation_id` compartido de `evaluacion2/tracing.py` | Correlación de solicitudes entre servicios |
| Middleware de trazabilidad registrado antes del limitador | Se registra después del limitador para envolver también sus respuestas | Identificación de respuestas 429 |
| Comprobación duplicada de errores 5xx en autenticación | Se elimina la condición repetida | Código más mantenible |
| Importaciones innecesarias | Se eliminan | Menor redundancia |

Se conservan las rutas, políticas de acceso, tecnologías y contratos existentes. No se modificó el frontend.

### Validación pendiente

No se ejecutaron Docker ni las pruebas automatizadas. Verificar que el encabezado `X-Operation-ID` coincida con los registros de los servicios, incluyendo respuestas 429, y que las pruebas de autenticación e integración sigan funcionando.

Desde `evaluacion2`, con la configuración y credenciales de prueba preparadas según la documentación existente:

```bash
docker compose up --build -d --wait
python -m pip install -r tests/requirements.txt
python -m pytest tests -v
```

## 2026-12-07 — Manejo de errores del API Gateway

Archivo: `evaluacion2/gateway/main.py`.

Commit: [2fba7ca](https://github.com/motta-kors/T1-PR1/commit/2fba7ca68470ae4e22d95d1d883fd0c5c615a475).

- Distingue tiempos de espera (504) de errores de conexión (503).
- Oculta cuerpos de errores 5xx de servicios internos; conserva 503/504 y convierte los demás a 502.
- Valida el estado HTTP, estructura JSON, indicador booleano `active`, identificador de usuario y rol de las respuestas de autenticación.
- Registra advertencias con identificador de operación y servicio, sin incluir tokens ni cuerpos de solicitudes.
- Conserva el formato `detail` de errores HTTP. No modifica rutas ni frontend.

Validación pendiente: ejecutar pruebas de integración y simular timeout, conexión fallida, respuesta 5xx y respuestas de autenticación malformadas. Verificar compatibilidad con el frontend y los nuevos códigos HTTP. No se ejecutaron pruebas ni Docker. El manejo de excepciones dentro de cada microservicio sigue pendiente.

## 2026-12-07 — Modularización de los microservicios

Se extraen las rutas de `evaluacion2/services/main.py` a cinco módulos con `APIRouter`: `auth_routes.py`, `clients_routes.py`, `inventory_routes.py`, `orders_routes.py` y `payments_routes.py`. Se crea `common.py` para conservar configuración, aplicación, inicialización SQLite, modelos y funciones compartidas. `main.py` selecciona el router según `SERVICE` y conserva las exportaciones `conn` y `hash_password` para `provision_admin.py`.

Commit de integración: [c570508](https://github.com/motta-kors/T1-PR1/commit/c57050828fe4bae22cdd247a1cda5dc7cb105048).

Revisión posterior: se restauran las importaciones de `app` y `log` en `orders_routes.py` para mantener la tarea de reconciliación y sus registros ([d826d07](https://github.com/motta-kors/T1-PR1/commit/d826d0765085c72cee70d3157da6a39cd40ffe24)). Revisión estática de decoradores: auth 4, clients 4, inventory 17, orders 15, payments 7.

Objetivo: separar responsabilidades sin cambiar rutas, lógica de negocio, esquemas SQLite, Docker Compose ni frontend. La separación de modelos y persistencia por dominio queda pendiente; `common.py` sigue concentrando utilidades. No se ejecutaron Docker ni pruebas; verificar arranque de los cinco servicios, rutas, provisión de administrador y flujos completos de compra.

## 2026-12-07 — Refuerzo de seguridad y sesiones

- `evaluacion2/services/auth_routes.py`: cálculo scrypt también para correos inexistentes mediante hash y salt ficticios, para reducir diferencias temporales (no garantiza tiempo constante de toda la solicitud); validación Pydantic de tokens de 1 a 128 caracteres; eliminación de sesiones expiradas tras autenticación correcta. [Commit 1cd56ba](https://github.com/motta-kors/T1-PR1/commit/1cd56ba72c58266e05526423fceabab014ccf620).
- `evaluacion2/services/provision_admin.py`: revocación de tokens existentes en la misma transacción al actualizar credenciales o rol de administrador. [Commit f4fbc6d](https://github.com/motta-kors/T1-PR1/commit/f4fbc6dccf26edba8297bfcb5cc3dfce289f6e1b).
- `evaluacion2/services/common.py`: correo de login limitado a 1–150 caracteres y comparación de claves internas como bytes UTF-8 mediante compare_digest. [Commit 8dfda6a](https://github.com/motta-kors/T1-PR1/commit/8dfda6ae4ebef6f8a9e9d6c77759206be56d89c9).

Se conserva scrypt, expiración de 30 minutos, Docker y frontend. No se ejecutaron pruebas. Validar login válido/inválido, tokens malformados (422), expiración, revocación tras reprovisión y claves incorrectas. La clave compartida, rotación automatizada y TLS siguen pendientes. La eliminación de tokens vencidos se realiza al iniciar sesión correctamente, no mediante tarea periódica.

## 2026-12-07 — Optimización inicial de SQLite

Archivo: `evaluacion2/services/common.py`. [Commit 80d74e3](https://github.com/motta-kors/T1-PR1/commit/80d74e3ea7fc4d8b184b3f462595dfbd7401f073).

Se añaden nueve índices no únicos mediante `CREATE INDEX IF NOT EXISTS` después de crear las tablas correspondientes: auth (`tokens.expires`, `tokens.user_id`); inventory (`products(active,name)`, `products(active,stock,name)`, `cart_purchases(status,created_at)`); orders (`orders.user_id`, `orders.status`, `cart_purchases(status,created_at)`); payments (`payments.status`). Clients conserva sus índices existentes. Se seleccionaron según consultas reales de los módulos de rutas y revocación de sesiones. No se añaden índices redundantes sobre claves primarias o restricciones únicas existentes.

No se eliminan datos, tablas ni volúmenes; se mantiene SQLite y el esquema de columnas. Los índices se aplican al arrancar los servicios. Pueden aumentar el espacio y coste de escritura; no se ha medido la mejora. No se ejecutaron Docker ni pruebas. Validar sobre copia de bases existentes, comparar conteos y `PRAGMA integrity_check`, comprobar `EXPLAIN QUERY PLAN` y medir tiempos antes/después. Revisar concurrencia, transacciones y recuperación en una etapa posterior.

## 2026-12-07 — Consistencia y recuperación de pedidos

Archivo: `evaluacion2/services/orders_routes.py`. [Commit 8897bb2](https://github.com/motta-kors/T1-PR1/commit/8897bb21fa7abd32e747817d01914e1b3ef58c2f).

- La reconciliación existente (intervalo de 10 segundos) también reintenta cancelaciones de pedidos individuales en estado `cancelling`, utilizando la liberación idempotente de inventario existente.
- Una cancelación ya completada devuelve `cancelled` sin repetir la liberación, después de comprobar la autorización.
- Un error HTTP al consultar reservas de recuperación no impide intentar las transiciones locales pendientes de carritos y pedidos.

Se mantienen rutas, esquemas, pagos sandbox y mecanismos de idempotencia existentes. No se ejecutaron Docker ni pruebas. Validar interrupción de inventario durante cancelación, recuperación tras reinicio, repetición de cancelación, stock restaurado una sola vez y permisos. Sigue pendiente resolver reservas individuales huérfanas durante creación y reconciliar pagos individuales interrumpidos o pendientes tras cancelación; no se garantiza atomicidad distribuida.

## 2026-12-07 — Monitoreo y observabilidad

- `evaluacion2/tracing.py`: medición de duración de solicitudes con `perf_counter`, campo `duration_ms` y niveles INFO (resto), WARNING (429), ERROR (5xx o excepción). [Commit a93c2f9](https://github.com/motta-kors/T1-PR1/commit/a93c2f9ad53158540b9e84f4ca82a893c18b1294).
- `evaluacion2/services/common.py`: eliminación del middleware y ContextVar duplicados; se conserva el contexto compartido de `tracing.py` para propagar identificadores validados en llamadas internas. [Commit 9d82116](https://github.com/motta-kors/T1-PR1/commit/9d821167bbe73dd8893487db926a1ddb52aaaabf).

No se agregan dependencias ni endpoints públicos. Los registros del trazador no incluyen cuerpos, tokens, claves ni rutas. La duración mide hasta obtener la respuesta del middleware, no la transmisión completa. No se ejecutaron Docker ni pruebas. Validar correlación entre gateway y servicios, duración y niveles mediante `docker compose logs --tail=100 gateway auth inventory orders payments clients`. Quedan pendientes métricas agregadas, alertas, trazabilidad de tareas de fondo y monitoreo centralizado.

## 2026-12-07 — Pruebas de regresión e integración continua

- `evaluacion2/tests/test_backend_regression.py`: cuatro pruebas HTTP para identificador generado por gateway, trazabilidad de 401, respuesta uniforme de credenciales inválidas y revocación por logout, y longitud del correo. [Commit 84b3551](https://github.com/motta-kors/T1-PR1/commit/84b355139f9f16ec0e58091a533d862c5c6c6700).
- `.github/workflows/evaluacion3.yml`: añade `mejoras-backend` al disparador push del flujo existente, que prepara el secreto local, inicia Docker, ejecuta Pytest y Playwright y guarda evidencias. [Commit aed0d3e](https://github.com/motta-kors/T1-PR1/commit/aed0d3e4356fd3a1b529b0ac141b73baa871e2c8).

Pruebas añadidas, no certificadas como aprobadas. Ejecutar únicamente contra un entorno aislado de pruebas (se crean usuarios ficticios). Pendiente comprobar resultados de Actions, pruebas específicas de fallos de dependencias, índices, recuperación de cancelaciones, revocación administrativa y duración de logs. No se modificaron datos reales ni frontend.

## 2026-12-07 — Documentación técnica y revisión de CI

Se crea [DOCUMENTACION_BACKEND.md](DOCUMENTACION_BACKEND.md) con arquitectura Mermaid, tecnologías, comparación, instalación, pruebas y limitaciones. [Commit 2dce493](https://github.com/motta-kors/T1-PR1/commit/2dce493e4325e6ea3c6b3897c903717098944da3).

La [ejecución 40](https://github.com/motta-kors/T1-PR1/actions/runs/47899871690) del commit 6c8a1ec finalizó con `startup_failure`; la consulta de jobs devolvió una lista vacía. Causa exacta no confirmada. No hay resultados de Pytest ni Playwright de esa ejecución. Se cierra la etapa documental, no la aceptación funcional.

## 2026-12-07 — Diagnóstico adicional de GitHub Actions

Las ejecuciones 47899871690, 47901038061 y [47901040337](https://github.com/motta-kors/T1-PR1/actions/runs/47901040337) finalizaron con startup_failure; la última no tiene jobs. El workflow está activo y su contenido coincide exactamente con evaluacion-3 salvo la inclusión de mejoras-backend en el filtro de ramas. La [ejecución anterior de evaluacion-3](https://github.com/motta-kors/T1-PR1/actions/runs/46697151218) fue exitosa, pero no valida esta rama. El intento de reejecutar jobs fallidos devolvió HTTP 403: This workflow run cannot be retried. No se confirma causa exacta. El entorno de revisión no dispone de Docker y el clon por Git falló por resolución DNS. No se cambió el workflow sin evidencia de defecto. Revisar anotación de inicio en la interfaz Actions, permisos/políticas y disponibilidad de runners; ejecutar validación local aislada según DOCUMENTACION_BACKEND.md. Estado: bloqueado, sin resultados funcionales de la rama.

## Próximas mejoras propuestas (no implementadas)

- [x] Manejo inicial de errores y excepciones en el Gateway (validación pendiente).
- [ ] Manejo de errores dentro de los microservicios.
- [x] Modularización inicial de rutas (validación pendiente).
- [ ] Separación adicional de modelos y persistencia.
- [x] Refuerzo inicial de autenticación y sesiones (validación pendiente).
- [ ] Claves independientes, rotación de credenciales y TLS.
- [x] Optimización inicial de SQLite mediante índices (validación pendiente).
- [x] Recuperación inicial de cancelaciones y aislamiento de fallos (validación pendiente).
- [ ] Reconciliación de pagos individuales, reservas huérfanas y concurrencia.
- [x] Monitoreo inicial mediante logs y duración (validación pendiente).
- [x] Pruebas iniciales de regresión y configuración CI (ejecución pendiente de confirmar).
- [ ] Métricas agregadas, alertas y cobertura adicional de pruebas.
- [x] Actualización de documentación técnica.
- [ ] Diagnosticar fallo de inicio de CI y ejecutar validación completa.

Cada nueva mejora deberá registrar fecha, archivos, commit, motivo y estado de validación.
