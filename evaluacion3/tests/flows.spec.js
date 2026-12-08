const {test,expect}=require('@playwright/test');
const {randomUUID}=require('node:crypto');
const api='http://localhost:8000/api/v1';
async function login(request,email,password){
 const res=await request.post(api+'/auth/login',{data:{email,password}});
 expect(res.status()).toBe(200);return (await res.json()).access_token;
}
const headers=t=>({Authorization:'Bearer '+t});
async function client(page){
 const email=randomUUID()+'@example.test',password='Ficticia-Prueba-2026!';
 await page.locator('#registro [name=name]').fill('Cliente ficticio');
 await page.locator('#registro [name=email]').fill(email);
 await page.locator('#registro [name=password]').fill(password);
 await page.locator('#registro button').click();
 await expect(page.locator('#estado')).toContainText('Cuenta creada');
 await page.locator('#login [name=email]').fill(email);
 await page.locator('#login [name=password]').fill(password);
 await page.locator('#login button').click();
 await expect(page.locator('#perfil')).toContainText('Cliente ficticio');
 return {email,password};
}
async function seed(request){
 const token=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);
 const name='Gelato '+randomUUID();
 const res=await request.post(api+'/products',{headers:headers(token),data:{name,price:2500,stock:3,active:true}});
 expect(res.status()).toBe(201);return res.json();
}
test('P01 catálogo real',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/index.php');
 await page.goto('/productos.php');
 await page.getByRole('link',{name:'Ver catálogo y pedidos en línea'}).click();
 const card=page.locator('#catalogo .card').filter({hasText:item.name});
 await expect(card).toContainText('Stock: 3');
 await page.screenshot({path:info.outputPath('E01.png')});
});
test('P02 pedido persistente y pago idempotente',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/tienda-segura.php');
 const account=await client(page);
 const card=page.locator('#catalogo .card').filter({hasText:item.name});
 await card.locator('input').fill('2');
 await card.getByRole('button',{name:'Pedir helados'}).click();
 await expect(page.locator('#estado')).toContainText('Pago pending');
 const token=await login(request,account.email,account.password);
 const orders=await (await request.get(api+'/orders',{headers:headers(token)})).json();
 const order=orders.find(o=>o.product_id===item.id);
 expect(order.total).toBe(5000);
 const product=await (await request.get(api+'/products/'+item.id)).json();
 expect(product.stock).toBe(1);
 const p1=await (await request.post(api+'/payments/'+order.id,{headers:headers(token),data:{}})).json();
 const p2=await (await request.post(api+'/payments/'+order.id,{headers:headers(token),data:{}})).json();
 expect(p1.id).toBeTruthy();expect(p1.id).toBe(p2.id);
 expect((await request.post(api+'/orders',{headers:headers(token),data:{product_id:item.id,quantity:2}})).status()).toBe(409);
 await page.reload();
 await page.locator('#login [name=email]').fill(account.email);
 await page.locator('#login [name=password]').fill(account.password);
 await page.locator('#login button').click();
 await expect(page.locator('#pedidos')).toContainText(item.name);
 await page.screenshot({path:info.outputPath('E02.png')});
 await info.attach('persistencia',{body:JSON.stringify({order,product,paymentId:p1.id}),contentType:'application/json'});
});
test('P03 acceso protegido y perfil',async({page,request},info)=>{
 await page.goto('/tienda-segura.php');
 const account=await client(page);
 const token=await login(request,account.email,account.password);
 expect((await request.post(api+'/products',{headers:headers(token),data:{name:'Prohibido',price:1,stock:1}})).status()).toBe(403);
 await page.locator('#salir').click();
 await expect(page.locator('#pedidos')).toContainText('Inicia sesión');
 expect((await request.get(api+'/orders')).status()).toBe(401);
 await page.screenshot({path:info.outputPath('E03.png')});
});
test('P04 administración y rechazo',async({page,request},info)=>{
 const item=await seed(request);
 const admin=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);
 const updated=await request.put(api+'/products/'+item.id,{headers:headers(admin),data:{name:item.name+' editado',price:3000,stock:4,active:true}});
 expect(updated.status()).toBe(200);
 await page.goto('/tienda-segura.php');
 await expect(page.locator('#catalogo')).toContainText(item.name+' editado');
 const account=await client(page);
 const user=await login(request,account.email,account.password);
 expect((await request.delete(api+'/products/'+item.id,{headers:headers(user)})).status()).toBe(403);
 expect((await request.delete(api+'/products/'+item.id,{headers:headers(admin)})).status()).toBe(200);
 await page.reload();
 await expect(page.locator('#catalogo')).not.toContainText(item.name+' editado');
 await info.attach('operacion',{body:JSON.stringify({productId:item.id,updated:200,denied:403,deleted:200}),contentType:'application/json'});
 await page.screenshot({path:info.outputPath('E04.png')});
});
test('P05 pago confirmado y recurso ajeno',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/tienda-segura.php');
 const a=await client(page);
 const ta=await login(request,a.email,a.password);
 const card=page.locator('#catalogo .card').filter({hasText:item.name});
 await card.getByRole('button',{name:'Pedir helados'}).click();
 await expect(page.locator('#estado')).toContainText('Pago pending');
 const orders=await (await request.get(api+'/orders',{headers:headers(ta)})).json();
 const order=orders.find(o=>o.product_id===item.id);
 expect(order).toBeTruthy();
 await page.locator('#salir').click();
 const b=await client(page);
 const tb=await login(request,b.email,b.password);
 expect((await request.get(api+'/orders/'+order.id,{headers:headers(tb)})).status()).toBe(403);
 await expect(page.locator('#pedidos')).not.toContainText(order.id);
 expect((await request.post(api+'/sandbox/confirm/'+order.id,{headers:headers(ta),data:{}})).status()).toBe(403);
 const admin=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);
 const p1=await request.post(api+'/sandbox/confirm/'+order.id,{headers:headers(admin),data:{}});
 const p2=await request.post(api+'/sandbox/confirm/'+order.id,{headers:headers(admin),data:{}});
 expect(p1.status()).toBe(200);expect(p2.status()).toBe(200);
 expect((await p2.json()).idempotent).toBe(true);
 const final=await (await request.get(api+'/orders/'+order.id,{headers:headers(ta)})).json();
 expect(final.status).toBe('paid');
 await page.locator('#salir').click();
 await page.locator('#login [name=email]').fill(a.email);
 await page.locator('#login [name=password]').fill(a.password);
 await page.locator('#login button').click();
 await expect(page.locator('#pedidos li').filter({hasText:order.id})).toContainText('paid');
 await info.attach('pago',{body:JSON.stringify({orderId:order.id,status:final.status,duplicateIdempotent:true,foreignAccess:403}),contentType:'application/json'});
 await page.screenshot({path:info.outputPath('E05.png')});
});
test('P06 límites GraphQL y recuperación',async({page,request},info)=>{
 await page.goto('/tienda-segura.php');
 const a=await client(page);
 const token=await login(request,a.email,a.password);
 const rejected=await request.post(api+'/graphql',{headers:headers(token),data:{query:'{ '+('myOrders { id } '.repeat(45))+'}'}});
 expect(rejected.status()).toBe(400);
 const good=await request.post(api+'/graphql',{headers:headers(token),data:{query:'{ myOrders { id product { name } } }'}});
 expect(good.status()).toBe(200);expect((await good.json()).errors).toBeUndefined();
 await page.locator('#recargar').click();
 await expect(page.locator('#pedidos')).toContainText('Sin pedidos.');
 await info.attach('graphql',{body:JSON.stringify({limit:400,valid:200}),contentType:'application/json'});
 await page.screenshot({path:info.outputPath('E06.png')});
});

test('P07 comprobante y panel protegido',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/tienda-segura.php');
 const a=await client(page);
 await expect(page.locator('#admin-panel')).toBeHidden();
 const card=page.locator('#catalogo .card').filter({hasText:item.name});
 await card.getByRole('button',{name:'Pedir helados'}).click();
 await expect(page.locator('#estado')).toContainText('Pago pending');
 const token=await login(request,a.email,a.password);
 const order=(await (await request.get(api+'/orders',{headers:headers(token)})).json()).find(o=>o.product_id===item.id);
 const admin=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);
 expect((await request.post(api+'/sandbox/confirm/'+order.id,{headers:headers(admin),data:{}})).status()).toBe(200);
 await page.locator('#recargar').click();
 const row=page.locator('#pedidos li').filter({hasText:order.id});
 await expect(row).toContainText('paid');
 await expect(row.getByRole('button',{name:'Descargar comprobante'})).toHaveCount(1);
 const downloaded=page.waitForEvent('download');
 await row.getByRole('button',{name:'Descargar comprobante'}).click();
 expect((await downloaded).suggestedFilename()).toBe('gelato-'+order.id+'.txt');
 await page.screenshot({path:info.outputPath('E07-comprobante.png')});
 await page.locator('#salir').click();
 await page.locator('#login [name=email]').fill(process.env.ADMIN_EMAIL);
 await page.locator('#login [name=password]').fill(process.env.ADMIN_PASSWORD);
 await page.locator('#login button').click();
 await expect(page.locator('#admin-panel')).toBeVisible();
 await expect(page.locator('#ventas')).toContainText('Ventas pagadas:');
 await page.screenshot({path:info.outputPath('E07-admin.png')});
});

test('P08 portada responsiva y carrito real',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/index.php');
 await expect(page.getByRole('heading',{name:'El auténtico sabor artesanal en cada cucharada'})).toBeVisible();
 const card=page.locator('#home-products [data-product-id="'+item.id+'"]');
 await expect(card).toContainText('Stock: 3');
 await card.locator('input').fill('2');
 await card.getByRole('button',{name:'Agregar',exact:true}).click();
 await expect(page.locator('#cart-count')).toHaveText('2');
 await page.screenshot({path:info.outputPath('E08-portada.png'),fullPage:true});
 await page.getByRole('link',{name:'Ir a mi carrito'}).click();
 await expect(page.locator('#cart-items')).toContainText(item.name);
 await client(page);
 await page.locator('#cart-items').getByRole('button',{name:'Confirmar pedido'}).click();
 await expect(page.locator('#estado')).toContainText('Pago pending');
 await expect(page.locator('#cart-items')).toContainText('Tu carrito está vacío');
 await expect(page.locator('#pedidos')).toContainText(item.name);
 await page.screenshot({path:info.outputPath('E08-carrito.png')});
});

test('P09 contacto responsivo y persistencia',async({page,request},info)=>{await page.goto('/index.php');await page.getByRole('navigation').getByRole('link',{name:'Contacto'}).click();await expect(page.getByRole('heading',{name:'Conversemos sobre gelato.'})).toBeVisible();await page.locator('#contactName').fill('Cliente ficticio');await page.locator('#contactEmail').fill('demo@example.test');const message='Consulta ficticia '+randomUUID();await page.locator('#comment').fill(message);await page.getByRole('button',{name:'Enviar mensaje'}).click();await expect(page.locator('#contact-status')).toContainText('Mensaje registrado correctamente');expect((await request.get(api+'/admin/contact')).status()).toBe(401);const admin=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);const res=await request.get(api+'/admin/contact',{headers:headers(admin)});expect(res.status()).toBe(200);expect((await res.json()).some(r=>r.message===message)).toBeTruthy();await page.screenshot({path:info.outputPath('E09-contacto.png'),fullPage:true});});

test('P10 navegación y catálogo de productos',async({page,request},info)=>{
 const item=await seed(request);
 await page.goto('/index.php');
 await page.getByRole('navigation').getByRole('link',{name:'Empresa',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Pasión por el gelato artesanal'})).toBeVisible();
 await page.screenshot({path:info.outputPath('E10-empresa.png'),fullPage:true});
 await page.getByRole('navigation').getByRole('link',{name:'Servicios',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Disfruta Gelato Artesanal a tu manera.'})).toBeVisible();
 await page.screenshot({path:info.outputPath('E10-servicios.png'),fullPage:true});
 await page.getByRole('navigation').getByRole('link',{name:'Productos',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Encuentra tu sabor favorito.'})).toBeVisible();
 const card=page.locator('#home-products [data-product-id="'+item.id+'"]');
 await expect(card).toContainText('Stock: 3');
 await page.locator('#product-search').fill('no-existe-'+randomUUID());
 await expect(card).toBeHidden();
 await expect(page.locator('#search-empty')).toBeVisible();
 await page.locator('#product-search').fill(item.name);
 await expect(card).toBeVisible();
 await card.getByRole('button',{name:'Agregar',exact:true}).click();
 await expect(page.locator('#cart-count')).toHaveText('1');
 await page.screenshot({path:info.outputPath('E10-productos.png'),fullPage:true});
 await page.getByRole('navigation').getByRole('link',{name:'Empresa',exact:true}).click();
 await expect(page.locator('#cart-count')).toHaveText('1');
 await page.getByRole('link',{name:'Ver carrito'}).click();
 await expect(page.locator('#cart-items')).toContainText(item.name);
});

test('P11 identidad visual y logo local',async({page},info)=>{for(const path of ['/index.php','/empresa.php','/servicios.php','/productos.php','/contactos.php','/tienda-segura.php']){await page.goto(path);const logo=page.locator('.gelato-nav .brand-logo img');await expect(logo).toBeVisible();await expect.poll(()=>logo.evaluate(img=>img.complete&&img.naturalWidth>0)).toBe(true);await expect(logo).toHaveAttribute('alt','Gelato Artesanal');}await page.goto('/index.php');const label=page.locator('.gelato-art .vessel span').first();await expect(label).toHaveCSS('background-image',/gelato-logo\.webp/);await page.screenshot({path:info.outputPath('E11-logo.png'),fullPage:true});});

test('P12 filtro de categorías y carta',async({page},info)=>{await page.goto('/productos.php');await expect(page.locator('#home-status')).toContainText('Catálogo actualizado');await page.locator('#product-category').selectOption('paletas');const card=page.locator('#home-products [data-category=paletas]').first();await expect(card).toBeVisible();await expect(page.locator('#home-products [data-category=helados]').first()).toBeHidden();await page.screenshot({path:info.outputPath('E12-categorias.png')});});

test('P13 compra conjunta con cupón real',async({page,request},info)=>{
 const a=await seed(request),b=await seed(request);
 const admin=await login(request,process.env.ADMIN_EMAIL,process.env.ADMIN_PASSWORD);
 const code='TEST'+randomUUID().replaceAll('-','').slice(0,12);
 expect((await request.post(api+'/admin/promotions',{headers:headers(admin),data:{code,percent:10,min_total:0,active:true}})).status()).toBe(200);
 await page.goto('/index.php');
 for(const p of [a,b]) await page.locator('#home-products [data-product-id="'+p.id+'"]').getByRole('button',{name:'Agregar',exact:true}).click();
 await page.getByRole('link',{name:'Ir a mi carrito'}).click();
 await client(page);
 await page.locator('#cart-coupon').fill(code);
 await page.locator('#quote-cart').click();
 await expect(page.locator('#cart-discount')).toContainText('Descuento');
 await page.locator('#confirm-all').click();
 await expect(page.locator('#estado')).toContainText('Compra registrada');
 await expect(page.locator('#cart-history')).toContainText(a.name);
 await expect(page.locator('#cart-history')).toContainText(b.name);
 await expect(page.locator('#cart-items')).toContainText('Tu carrito está vacío');
 await page.screenshot({path:info.outputPath('E13-compra-conjunta.png'),fullPage:true});
});

test('P14 catálogo individual y paleta corazón',async({page,request})=>{const res=await request.get(api+'/products');expect(res.status()).toBe(200);const rows=await res.json();expect(rows.some(p=>p.name==='Chocolate artesanal 1000 ml')).toBe(false);expect(rows.some(p=>p.name==='Pote individual 250 ml')).toBe(true);expect(rows.some(p=>p.name==='Paleta de corazón')).toBe(true);await page.goto('/productos.php?categoria=paletas');await expect(page.locator('#home-products article').filter({has:page.getByRole('heading',{name:'Paleta de corazón',exact:true})})).toBeVisible();});

test('P15 fotografías correctas de paletas',async({page})=>{for(const path of ['/productos.php?categoria=paletas','/tienda-segura.php']){await page.goto(path);for(const [name,file] of [['Paleta de chocolate','paleta'],['Paleta de corazón','paleta-corazon']]){const image=page.getByRole('img',{name:'Imagen ilustrativa de '+name,exact:true});await expect(image).toBeVisible();await expect(image).toHaveAttribute('src','css/productos/'+file+'.webp?v=3');await expect.poll(()=>image.evaluate(i=>i.complete&&i.naturalWidth>0)).toBe(true);}}});

test('P16 nuevo sabor limón menta jengibre',async({request,page})=>{const res=await request.get(api+'/products');expect(res.status()).toBe(200);const rows=await res.json();expect(rows.some(p=>p.name==='Cono doble barquillo')).toBe(false);expect(rows.some(p=>p.name==='Limón Menta Jengibre')).toBe(true);await page.goto('/productos.php?categoria=helados');await expect(page.getByRole('heading',{name:'Limón Menta Jengibre',exact:true})).toBeVisible();});

test('P17 fotografías de portada',async({page},info)=>{await page.goto('/index.php');for(const name of ['Helado de pistacho artesanal','Helado de stracciatella artesanal']){const img=page.getByRole('img',{name,exact:true});await expect(img).toBeVisible();await expect.poll(()=>img.evaluate(i=>i.complete&&i.naturalWidth>0)).toBe(true);}await page.screenshot({path:info.outputPath('E17-portada-fotos.png'),fullPage:true});});

test('P18 fotografías en banners de productos',async({page},info)=>{await page.goto('/productos.php');const imgs=page.locator('.hero-photo-pair img, .photo-final img');await expect(imgs).toHaveCount(4);for(const img of await imgs.all()){await img.scrollIntoViewIfNeeded();await expect(img).toBeVisible();await expect.poll(()=>img.evaluate(i=>i.complete&&i.naturalWidth>0)).toBe(true);}await page.screenshot({path:info.outputPath('E18-productos-fotos.png'),fullPage:true});});

test('P19 fotografías en empresa',async({page},info)=>{await page.goto('/empresa.php');const imgs=page.locator('.hero-photo-pair img, .photo-feature img');await expect(imgs).toHaveCount(3);for(const img of await imgs.all()){await img.scrollIntoViewIfNeeded();await expect(img).toBeVisible();await expect.poll(()=>img.evaluate(i=>i.complete&&i.naturalWidth>0)).toBe(true);}await page.screenshot({path:info.outputPath('E19-empresa-fotos.png'),fullPage:true});});

test('P20 enlace de consulta laboral',async({page})=>{await page.goto('/index.php');await page.locator('footer').getByRole('link',{name:'Trabaja con nosotros'}).click();await expect(page.getByRole('heading',{name:'Trabaja con nosotros'})).toBeVisible();await page.getByRole('link',{name:'Enviar una consulta laboral'}).click();await expect(page.locator('#comment')).toHaveValue('Consulta laboral: ');});

test('P21 preguntas frecuentes en español',async({page})=>{await page.goto('/productos.php');await page.getByRole('navigation').getByRole('link',{name:'Preguntas frecuentes',exact:true}).click();await expect(page.getByRole('heading',{name:'Preguntas frecuentes',exact:true})).toBeVisible();await page.getByText('¿Cuántos sabores puedo elegir por pote?',{exact:true}).click();await expect(page.getByText('Hasta dos sabores en los potes de 250 y 500 ml',{exact:false})).toBeVisible();});

test('P22 sesión permanece al navegar y se elimina al salir',async({page})=>{
 await page.goto('/tienda-segura.php');
 await client(page);
 await page.goto('/productos.php');
 await page.goto('/tienda-segura.php');
 await expect(page.locator('#perfil')).toContainText('Cliente ficticio');
 await page.reload();
 await expect(page.locator('#perfil')).toContainText('Cliente ficticio');
 await page.locator('#salir').click();
 await expect(page.locator('#pedidos')).toContainText('Inicia sesión');
 await page.reload();
 await expect(page.locator('#perfil')).toBeEmpty();
});
