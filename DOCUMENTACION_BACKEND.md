# Documentación técnica — Heladería Frío Natural

**Rama:** mejoras-backend (base: evaluacion-3). **Fecha:** 7 de diciembre de 2026.
**Estado:** implementación inicial documentada; validación funcional pendiente.

## Arquitectura

El frontend PHP/JavaScript consume la API REST mediante el gateway FastAPI. Docker Compose define nueve contenedores: web, gateway, auth, clients, inventory, orders, payments, graphql y analytics. Los siete servicios internos se encuentran en una red privada; web y gateway publican puertos únicamente en localhost. Los cinco servicios de negocio tienen volúmenes SQLite independientes.

```mermaid
flowchart TD
  U[Navegador] --> W[Frontend PHP]
  W --> G[API Gateway]
  G --> A[Auth]
  G --> C[Clients]
  G --> I[Inventory]
  G --> O[Orders]
  G --> P[Payments sandbox]
  G --> Q[GraphQL]
  G --> N[Analytics]
  O --> I
  O --> P
  Q --> O
  Q --> I
  Q --> P
  N --> O
  N --> I
  N --> P
  A --> DA[(SQLite auth)]
  C --> DC[(SQLite clients)]
  I --> DI[(SQLite inventory)]
  O --> DO[(SQLite orders)]
  P --> DP[(SQLite payments)]
```

## Tecnologías y estructura

Python, FastAPI, Pydantic, HTTPX, Uvicorn, SQLite, GraphQL, PHP, Docker Compose, Pytest, Playwright y GitHub Actions. En evaluacion2/services, main.py selecciona el router mediante SERVICE; common.py mantiene configuración, modelos y persistencia compartidos; auth_routes.py, clients_routes.py, inventory_routes.py, orders_routes.py y payments_routes.py separan rutas por dominio. tracing.py concentra el contexto y duración de solicitudes.

## Comparación con evaluacion-3

| Área | Mejora implementada |
|---|---|
| Gateway | Trazabilidad unificada, manejo de timeout 504, conexión 503 y respuestas internas 502 |
| Arquitectura | Cinco routers separados y módulo común |
| Seguridad | Hash ficticio para reducir diferencias temporales, validación de tokens y correo, revocación administrativa y limpieza de sesiones |
| SQLite | Nueve índices aditivos sin eliminar registros |
| Consistencia | Reintentos de cancelaciones individuales e aislamiento de fallos de recuperación |
| Observabilidad | Duración en ms y niveles de registro, contexto compartido |
| Pruebas | Cuatro funciones de regresión HTTP y activación CI para la rama |

El detalle de cada cambio y sus commits está en [MEJORAS_BACKEND.md](MEJORAS_BACKEND.md). [Comparación completa](https://github.com/motta-kors/T1-PR1/compare/evaluacion-3...mejoras-backend).

## Ejecución local

Requisitos: Git, Python, Docker con Compose y, para pruebas de navegador, Node.js. Desde un clon del repositorio:

```bash
git fetch origin
git switch mejoras-backend
git pull --ff-only origin mejoras-backend
python evaluacion3/scripts/prepare.py
cd evaluacion2
docker compose up --build -d --wait
docker compose ps
```

Frontend: http://localhost:8081/index.php. Gateway: http://127.0.0.1:8000/health.
Para pruebas, usar un clon/stack aislado con volúmenes de prueba (por ejemplo configurar COMPOSE_PROJECT_NAME antes de arrancar, y evitar conflictos de puertos). Configurar ADMIN_EMAIL y ADMIN_PASSWORD ficticios en el entorno sin publicar sus valores, luego:

```bash
docker compose exec -T -e ADMIN_EMAIL -e ADMIN_PASSWORD auth python -m services.provision_admin
python -m pip install -r tests/requirements.txt
python -m pytest tests -v --junitxml=api-results.xml
docker compose logs --tail=100 gateway auth clients inventory orders payments
```

Desde la raíz, para Playwright: npm --prefix evaluacion3 install; npx --prefix evaluacion3 playwright install chromium; npm --prefix evaluacion3 test. No ejecutar docker compose down -v sobre datos que se quieran conservar. Las pruebas modifican datos ficticios.

## Evidencia y limitaciones

La [ejecución 40](https://github.com/motta-kors/T1-PR1/actions/runs/47899871690), commit 6c8a1ec, terminó con startup_failure y la API devolvió cero jobs. No hay evidencia de ejecución de Pytest o Playwright en ese run; causa exacta no confirmada. No se ejecutó Docker localmente. Revisar el mensaje de inicio en Actions y repetir la validación en un entorno aislado. No declarar pruebas aprobadas ni mejoras de rendimiento medidas.

Pendientes: arranque de los cinco servicios, regresión completa, fallos simulados, integridad e índices SQLite, recuperación de cancelaciones, revocación administrativa y correlación de logs; separación adicional de persistencia, reconciliación de pagos y reservas huérfanas, claves independientes, rotación, TLS, métricas y alertas. Pagos son simulados; no es una plataforma certificada para producción.

## Conclusión

Se documenta una evolución incremental de mantenibilidad, seguridad y observabilidad conservando la arquitectura y datos existentes por diseño. La aceptación final requiere evidencia de pruebas exitosas y resolución de los fallos detectados.
