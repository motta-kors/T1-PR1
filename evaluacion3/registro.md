# Registro de ejecución (sin resultados todavía)
| RUN | P | Commit | Fecha/hora zona | Ejecutor | Navegador/viewport | Datos y rol | Esperado | Observado | Estado | Evidencia / operación |
|---|---|---|---|---|---|---|---|---|---|---|
| Pendiente | P01–P06 | pendiente | pendiente | pendiente | pendiente | ver plan | ver CA | no observado | no ejecutada | ninguna |
## Bitácora
| Incremento | Cambio | Prueba | Estado |
|---|---|---|---|
| I01 | Protocolo Unidad 3 y frontend integrado | P01–P06 | pendiente de ejecución |
## Incidencias
Registrar ID, RUN/E origen, síntoma, riesgo, reproducción, hipótesis/causa confirmada, commit, nueva ejecución, regresión y estado. No se inventan fallos ni correcciones verificadas.
## Indicadores
Cobertura diseño = requisitos con CA y prueba / requisitos en alcance; ejecución = pruebas distintas aprobadas o fallidas / planificadas; aprobación = aprobadas / ejecutadas; logro = requisitos completamente demostrados / alcance. Multiplicar por 100. Consolidar repeticiones: cualquier fallo impide aprobación; bloqueadas/no ejecutadas por separado. Actualmente resultados no calculables de aprobación; ejecución 0/6, logro 0/7 en este expediente. Alcance provisional.
## Conclusiones
R01–R07: no demostrados para versión final hasta ejecutar y vincular evidencias. Límites: SQLite local, pago simulado, móvil emulado, caso oficial pendiente, sin prueba de carga. Completar por requisito con CA, RUN, E, conclusión, límite y siguiente acción. Contribuciones: cada integrante debe registrar sus commits y ejecuciones reales.

## INC01 — bloqueo de instalación del navegador
- RUN original: https://github.com/motta-kors/T1-PR1/actions/runs/46272366868 ; commit 10a9b6eacd057809cd47599729699c4dc2d8f7f9.
- Observado: Docker, provisión y regresión API exitosos; instalación de Chromium fallida; pruebas de navegador no ejecutadas.
- Causa confirmada en logs: ubuntu-latest resolvió Ubuntu 26.04, no compatible con Playwright 1.56.1.
- Corrección: d483d4082bce719885d71654673bd12a40a3719c fija Ubuntu 24.04.
- Incremento I02: b59adad7a4b40b1a64bfe39005ddadf22f06efb3 amplía P04–P06 y corrige navegación P01. Validación pendiente de nueva ejecución; no declarar incidencia cerrada hasta verificar.
- Riesgo: no hay evidencia de interfaz de la ejecución original; conservar el fallo y comparar con la nueva ejecución.
- Los escenarios de dependencia caída y expiración requieren validación adicional. Las pruebas directas de API no sustituyen los recorridos de interfaz.
