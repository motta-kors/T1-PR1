# Rediseño de la portada y carrito — Unidad 3

Referencia visual entregada por el equipo: fondo crema, verde matcha/pistacho, negro carbón y caramelo; tarjetas de formatos, banner destacado y compra en línea. Se implementan ilustraciones CSS propias (no fotografías), navegación responsiva, catálogo real GET /api/v1/products, cantidades, carrito temporal en sessionStorage y compra desde la tienda. No se reproducen reseñas, estadísticas nutricionales ni certificaciones sin fuente. Los pedidos se confirman por línea; no existe transacción multiproducto atómica. Los precios del carrito son estimativos; el backend calcula el total y reserva stock. No se almacenan tokens en sessionStorage.

Se incorpora un catálogo ficticio inicial solo si la base de datos está vacía en la primera ejecución de esta revisión; no se reemplazan registros existentes. Se corrige el cierre de sesión (referencia a un nodo eliminado y limpieza de rol), y se evita renderizar respuestas de una sesión anterior. P08 prueba portada, catálogo, carrito y compra; las pruebas previas se mantienen. La ejecución debe acreditarse en Actions por commit, no mediante afirmaciones sin logs.

Actualización local: desde la raíz, git pull origin evaluacion-3; desde evaluacion2, docker compose up --build -d --wait; abrir http://localhost:8081/index.php y recargar con Ctrl+F5. No eliminar volúmenes existentes.
