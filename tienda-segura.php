<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tienda segura | Gelato Artesanal</title><link rel="icon" type="image/webp" href="css/gelato-logo.webp">
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet">

<link rel="stylesheet" href="colores.css"><link rel="stylesheet" href="css/gelato.css?v=9">
</head>
<body class="gelato-site"><div class="site-shell">
<header class="gelato-nav"><a class="wordmark brand-logo" href="index.php"><img src="css/gelato-logo.webp" width="96" height="96" alt="Gelato Artesanal"></a><nav aria-label="Navegación principal"><a href="index.php">Inicio</a><a href="productos.php">Productos</a><a href="empresa.php">Empresa</a><a href="servicios.php">Servicios</a><a href="index.php#faq">Preguntas frecuentes</a><a href="contactos.php">Contacto</a></nav><div class="nav-actions"><a href="tienda-segura.php#login">Mi cuenta</a><a href="tienda-segura.php#carrito" class="cart-link" aria-label="Ver carrito">Carrito <span id="cart-count">0</span></a><a class="pill dark" href="tienda-segura.php">Pedir online</a></div></header>
<main class="shop-shell my-4">
<div class="shop-title"><p class="eyebrow">TU TIENDA EN LÍNEA</p><h1>Helados artesanales y pedidos</h1><p>Elige tus sabores favoritos. Pagos simulados, sin cobros reales.</p></div>
<div id="estado" class="alert alert-secondary" role="status">Consultando catálogo...</div>
<p id="operation" class="small text-muted" aria-live="polite"></p>
<div class="row g-4">
<section class="col-lg-7"><section id="carrito" class="cart-panel"><h2 class="h4">Mi carrito</h2><p class="small">Personaliza tus formatos y confirma todos los productos en una única compra.</p><div id="cart-items"></div><p id="cart-total"></p><label for="cart-coupon">Cupón promocional</label><div class="d-flex gap-2 my-2"><input id="cart-coupon" class="form-control" placeholder="GELATO10" maxlength="30"><button id="quote-cart" class="pill outline" type="button">Calcular descuento</button></div><p id="cart-discount" role="status"></p><p class="small" id="promo-list"></p><button id="confirm-all" class="pill dark" type="button">Confirmar carrito completo</button><p class="small">El servidor confirma todas las líneas juntas o rechaza la compra completa. Pago simulado único.</p><a href="#login" class="pill outline">Iniciar sesión</a></section><h2 class="h4">Catálogo</h2><div id="catalogo" class="row g-3"></div></section>
<section class="col-lg-5">
<div class="card text-dark mb-3"><div class="card-body">
<h2 class="h5">Crear cuenta</h2>
<form id="registro" class="vstack gap-2"><input class="form-control" name="name" required placeholder="Nombre">
<input class="form-control" name="email" type="email" required placeholder="Correo">
<input class="form-control" name="password" type="password" minlength="10" required placeholder="Contraseña (10+ caracteres)">
<button class="btn btn-success">Registrarse</button></form>
</div></div>
<div class="card text-dark mb-3"><div class="card-body">
<h2 class="h5">Iniciar sesión</h2>
<form id="login" class="vstack gap-2"><input class="form-control" name="email" type="email" required placeholder="Correo">
<input class="form-control" name="password" type="password" required placeholder="Contraseña">
<button class="btn btn-primary">Acceder</button></form>
<button id="salir" class="btn btn-link" type="button">Cerrar sesión</button>
</div></div>
<div class="card text-dark mb-3"><div class="card-body">
<h2 class="h5">Mi cuenta y pedidos</h2><p id="perfil"></p><button id="recargar" class="btn btn-outline-dark mb-2">Actualizar pedidos</button>
<ul id="pedidos" class="list-group"></ul><h2 class="h5 mt-3">Compras multiproducto</h2><ul id="cart-history" class="list-group"></ul></div></div>
<div class="card text-dark" id="admin-panel" hidden><div class="card-body">
<section id="analytics-dashboard" class="analytics-dashboard" aria-labelledby="analytics-title"><h2 id="analytics-title" class="h5">Panel de gestión comercial</h2><p class="small">Histórico completo · Pagos simulados · Stock bajo: 5 unidades o menos.</p><p id="analytics-status" role="status">Sin consultar.</p><div id="analytics-kpis" class="analytics-kpis"></div><h3 class="h6 mt-3">Productos más vendidos</h3><div id="analytics-top"></div><h3 class="h6 mt-3">Alertas de stock bajo</h3><ul id="analytics-low" class="list-group mb-3"></ul></section><h2 class="h5">Resumen de ventas</h2><p id="ventas">Sin consultar.</p><button id="actualizar-ventas" class="btn btn-outline-dark mb-3" type="button">Actualizar ventas</button>
<h2 class="h5">Mensajes de contacto</h2><button id="actualizar-contactos" type="button" class="btn btn-outline-dark mb-2">Consultar mensajes</button><ul id="mensajes-contacto" class="list-group mb-3"></ul><h2 class="h5">Administrar promociones</h2><form id="promotion-form" class="vstack gap-2 mb-3"><input name="code" required maxlength="30" placeholder="Código" class="form-control"><input name="percent" required type="number" min="1" max="50" placeholder="Descuento %" class="form-control"><input name="min_total" required type="number" min="0" max="10000000" placeholder="Compra mínima CLP" class="form-control"><label><input name="active" type="checkbox" checked> Activa</label><button class="pill dark" type="submit">Guardar promoción</button></form><h2 class="h5">Administrar catálogo</h2>

<p class="small">Solo funciona con una cuenta de administrador creada desde el servidor.</p>
<form id="producto" class="vstack gap-2"><input class="form-control" name="name" required placeholder="Sabor o presentación de helado">
<input class="form-control" name="price" type="number" min="0" required placeholder="Precio en CLP">
<input class="form-control" name="stock" type="number" min="0" required placeholder="Stock">
<label for="product-category-admin">Categoría del producto</label><select id="product-category-admin" name="category" class="form-control" required><option value="helados">Helados</option><option value="paletas">Paletas</option><option value="bombones">Bombones</option><option value="postres">Postres</option><option value="formatos">Formatos / potes</option></select><label for="product-image">Imagen del producto (PNG, JPG o WebP, máximo 500 KB)</label><input id="product-image" name="image" type="file" accept="image/png,image/jpeg,image/webp" class="form-control"><img id="product-preview" alt="Vista previa de producto" style="max-width:160px;max-height:160px;object-fit:contain" hidden><button id="product-submit" class="btn btn-dark">Agregar producto</button><button id="product-cancel" type="button" class="btn btn-outline-dark" hidden>Cancelar edición</button></form><div id="admin-productos"></div>
</div></div>
</section></div>
</main>
<footer class="gelato-footer"><a class="wordmark brand-logo footer-logo" href="index.php"><img src="css/gelato-logo.webp" width="64" height="64" alt="Gelato Artesanal"></a><span>Gelato Artesanal · 2026 · Demostración académica</span><div><a href="empresa.php#trabaja-con-nosotros">Trabaja con nosotros</a></div></footer></div>
<style>main{overflow-wrap:anywhere}</style><script src="tienda-segura.js?v=11"></script>
</body></html>