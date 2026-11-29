# Resultados verificables — Unidad 2, Gelato Artesanal

## RUN-EV2-20261129
- Versión ejecutada: [08a5bb6bd1961801da5222c571bad0b74f591594](https://github.com/motta-kors/T1-PR1/commit/08a5bb6bd1961801da5222c571bad0b74f591594).
- Fecha: 29-11-2026, 18:26–18:27 UTC (15:26–15:27 Chile continental, UTC-3).
- Entorno: GitHub Actions, Ubuntu 24.04, Docker Compose, datos ficticios, pagos simulados.
- [E01 — ejecución original](https://github.com/motta-kors/T1-PR1/actions/runs/46295211409); [E02 — trabajo y logs](https://github.com/motta-kors/T1-PR1/actions/runs/46295211409/job/141447522274); [E03 — artefacto de resultados](https://github.com/motta-kors/T1-PR1/actions/runs/46295211409/artifacts/15323696092).
- Estado: success; arranque, provisión de administrador, pytest, carga, captura de recursos, publicación de artefacto y cierre correctos.
- Pytest: 10 aprobadas de 10, 2,41 s, sin fallos reportados.

| Prueba ejecutada | Resultado |
|---|---|
| test_ajeno_admin_y_stock | PASSED |
| test_sandbox_payment_idempotence | PASSED |
| test_graphql_limits | PASSED |
| test_validation_and_routing | PASSED |
| test_catalogue_remains_public | PASSED |
| test_order_rejects_client_supplied_price | PASSED |
| test_catalogo_anonimo | PASSED |
| test_pedidos_sin_token | PASSED |
| test_gateway_no_expone_rutas_internas | PASSED |
| test_roles_y_graphql | PASSED |

## Rendimiento (GET /api/v1/products)
| Solicitudes | Concurrencia | Duración | Throughput req/s | p50 ms | p95 ms | Errores |
|---:|---:|---:|---:|---:|---:|---:|
| 200 | 10 | 3,20 s | 62,47 | 152,29 | 295,01 | 0 |
| 400 | 20 | 5,62 s | 71,16 | 285,73 | 469,45 | 0 |

El objetivo académico previo (p95 <= 1000 ms, errores <= 1% a concurrencia 10) se cumple en esta muestra. Con 20 concurrentes también se observó p95 inferior a 1000 ms; no es una garantía de capacidad. El throughput creció aproximadamente 13,9% y p95 59,1%. Las 600 solicitudes son lecturas sintéticas, no 600 compradores ni transacciones.

## Recursos: captura posterior a la carga (18:27:04 UTC)
| Contenedor | CPU | RAM MiB |
|---|---:|---:|
| gateway | 0,11% | 54,58 |
| orders | 0,13% | 38,16 |
| payments | 0,11% | 36,91 |
| inventory | 0,12% | 39,45 |
| auth | 0,10% | 84,36 |
| web | 0,00% | 13,71 |
| graphql | 0,12% | 38,75 |
| clients | 0,11% | 33,84 |

Son valores instantáneos posteriores, no máximos bajo carga. El artefacto E03 contiene api.xml, load.txt, resources.jsonl, commit.txt y time.txt según el workflow; consultar la serie original para analizar recursos durante carga. No se han inspeccionado individualmente sus archivos en esta revisión. El límite mostrado por contenedor fue 15,61 GiB (no sumar límites como RAM instalada).

## Alcance y limitaciones
Los resultados acreditan las aserciones de las pruebas API ejecutadas; no sustituyen una demostración completa desde el navegador en esta rama. La ejecución de Unidad 3 corresponde a otro commit y no se contabiliza aquí. No hay prueba de recuperación ante caída de dependencias, expiración temporal de token, integración bancaria real, ni prueba de carga de escrituras. La identidad interna usa una clave compartida, no privilegios por servicio. Confirmar número del caso y requisitos oficiales. La fecha es posterior a la entrega del 9 de noviembre; no atribuir estos resultados a la entrega original. Conservar y descargar el artefacto antes de su vencimiento.

---

## Histórico (versión anterior, no acumulable)
# Evidencia verificable — GitHub Actions

**Origen:** [Ejecución 42548008767](https://github.com/motta-kors/T1-PR1/actions/runs/42548008767)

- Commit: `e4844114fd215f390754d40b9ceff96a44775cc2`
- Fecha del log: 2026-11-09 01:55 UTC (2026-11-08 21:55 Chile)
- Estado del workflow: success
- Build y arranque Docker Compose: success
- Provisión de administrador temporal: success
- Tests funcionales y de seguridad: **8 passed in 3.32s**
- Carga REST: **100 solicitudes**, concurrencia **5**, duración **2.07 s**
- Throughput: **48.31 req/s**
- Latencia p50: **101.42 ms**
- Latencia p95: **132.86 ms**
- Errores: **0 (0.00%)**
- Cierre de contenedores: success

## Pruebas ejecutadas
| Prueba | Resultado |
|---|---|
| test_ajeno_admin_y_stock | PASSED |
| test_sandbox_payment_idempotence | PASSED |
| test_graphql_limits | PASSED |
| test_validation_and_routing | PASSED |
| test_catalogo_anonimo | PASSED |
| test_pedidos_sin_token | PASSED |
| test_gateway_no_expone_rutas_internas | PASSED |
| test_roles_y_graphql | PASSED |

## Interpretación y límites
Estas cifras son **mediciones del runner de GitHub Actions**, no del equipo del alumno ni de un ambiente de producción. No demuestran desempeño general a mayor concurrencia. El benchmark no incluye en su salida CPU y memoria; estas métricas deben capturarse con `docker stats --no-stream` y agregarse al informe.

La ejecución validó el backend y los servicios a ese SHA. Las modificaciones posteriores de archivos web auxiliares no estaban incluidas en ese commit; revisar el workflow más reciente para informar validación de la rama completa.

**No reemplazar estos datos por números inventados.**

