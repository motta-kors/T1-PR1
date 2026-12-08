# Correcciones de retroalimentación — Gelato Artesanal

- Benchmark: matriz CI 5/10/50, JSON separado por ejecución, recursos y versiones archivados. Las cifras históricas no se extrapolan.
- Seguridad: claves distintas por destino y montaje limitado al receptor y a los consumidores declarados. Ejecutar desde la raíz `python evaluacion3/scripts/prepare.py` antes de Docker Compose. No publicar claves. Este diseño no autentica individualmente a cada consumidor de un mismo destino.
- Resiliencia: CI comprueba Inventory (503/200), caída de Payments tras reserva, confirmación interrumpida por Inventory, reconciliación y persistencia al reiniciar Orders. Resultados pendientes de ejecución.
- TLS: proxy Nginx 8443 con certificado local y verificación de confianza explícita en CI. TLS termina en el proxy; los saltos internos HTTP no son mTLS. HTTP local se conserva para regresión. Validación pendiente hasta CI verde.
- Caso de negocio: Gelato Artesanal; verificar coherencia de los PDF originales por separado.
- Evidencia nueva: consultar artefactos del workflow del commit correspondiente; no afirmar resultados antes de su ejecución.
