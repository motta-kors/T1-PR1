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
 await page.getByRole('link',{name:'Productos',exact:true}).first().click();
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