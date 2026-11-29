# Gelato Artesanal — actualización posterior a la entrega
La fecha original fue 9 de noviembre de 2026. Esta revisión no sustituye retroactivamente la versión entregada. Caso oficial e integrantes pendientes de confirmación.

## Arranque
Desde evaluacion2: crear .internal-key con una clave aleatoria local (Linux: umask 077; openssl rand -hex 32 > .internal-key; Windows PowerShell: [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N') | Set-Content .internal-key). Ejecutar docker compose up --build -d --wait. Proveer administrador ficticio según README. Abrir http://localhost:8081/tienda-segura.php. El archivo secreto no se monta en el servidor PHP.

## Cambios
- Integración de catálogo, cuenta, pedidos, pagos simulados, historial GraphQL y administración desde la versión de Unidad 3.
- Secretos Docker montados en archivos; publicación web mediante lista explícita de archivos públicos. Una clave compartida sigue siendo una limitación de mínimo privilegio; no equivale a Vault ni mTLS.
- UML de servicios con operaciones S01–S16. Las flechas discontinuas representan dependencias de uso, no cardinalidades de negocio.
- CI de la rama evaluacion-2: regresión, carga 200/10 y 400/20, muestras de CPU y memoria, archivos de evidencia por commit.

## ADR y criterios previos de prueba
Carga sintética de catálogo para una heladería pequeña, sin streaming requerido demostrado. Objetivo académico provisional: p95 <= 1000 ms y errores <= 1% con 10 clientes concurrentes; 20 clientes como exploración, no capacidad certificada. Comparar throughput, duración, CPU y memoria de los contenedores. El catálogo no representa escritura concurrente ni pagos. No concluir superioridad de REST frente a gRPC sin comparación. Analítica separada no justificada mientras no exista requisito del caso; confirmar el caso oficial.

## Evidencia
Consultar Actions de esta rama y descargar el artefacto backend asociado al commit. No presentar resultados históricos como nuevos. Validar también recorrido desde navegador; los reportes API no lo sustituyen. Pagos son un adaptador simulado, no integración bancaria. Pendiente evidencia de fallos de dependencias y prueba móvil de esta revisión.
