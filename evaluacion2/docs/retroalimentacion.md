# Correcciones de retroalimentación — Gelato Artesanal

- Benchmark: matriz CI 5/10/50, JSON separado por ejecución, recursos y versiones archivados. Las cifras históricas no se extrapolan.
- Seguridad: claves distintas por destino y montaje limitado al receptor y a los consumidores declarados. Ejecutar desde la raíz `python evaluacion3/scripts/prepare.py` antes de Docker Compose. No publicar claves. Este diseño no autentica individualmente a cada consumidor de un mismo destino.
- Resiliencia: CI comprueba caída de Inventory (503) y recuperación (200). No implica validación de todas las dependencias o fallos parciales.
- TLS: pendiente de implementación y validación; la red privada no sustituye cifrado.
- Caso de negocio: Gelato Artesanal; verificar coherencia de los PDF originales por separado.
- Evidencia nueva: consultar artefactos del workflow del commit correspondiente; no afirmar resultados antes de su ejecución.
