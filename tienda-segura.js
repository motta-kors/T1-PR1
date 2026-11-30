"use strict";
const BASE = location.protocol+"//"+location.hostname+":8000/api/v1";
let catalogProducts=[];
let batchBusy=false;
const cartKey="gelato-cart";
function getCart(){try{const v=JSON.parse(sessionStorage.getItem(cartKey)||"[]");return Array.isArray(v)?v:[];}catch{return[];}}
function saveCart(cart){sessionStorage.setItem(cartKey,JSON.stringify(cart));renderCart();}
function addCart(p,q){const cart=getCart(),existing=cart.find(x=>x.id===p.id),n=q+(existing?Number(existing.quantity):0);if(n>Math.min(50,p.stock)){status("No hay suficiente stock.");return;}if(existing)existing.quantity=n;else cart.push({id:p.id,name:p.name,price:p.price,quantity:n});saveCart(cart);status(p.name+" agregado al carrito.");}
function renderCart(){const cart=getCart(),root=$("cart-items");root.replaceChildren();$("cart-count").textContent=cart.reduce((n,x)=>n+Number(x.quantity||0),0);let total=0;for(const line of cart){const p=catalogProducts.find(x=>x.id===line.id),row=element("div","","cart-row");row.append(element("span",(p?.name||line.name)+" · "+money(p?.price??line.price)));const input=element("input","","form-control");input.type="number";input.min="1";input.max=String(Math.max(1,Math.min(50,p?.stock??50)));input.value=line.quantity;input.setAttribute("aria-label","Cantidad de "+line.name);input.onchange=()=>{if(input.reportValidity()){line.quantity=Number(input.value);saveCart(cart);}};const remove=element("button","Quitar","btn btn-outline-dark btn-sm");remove.onclick=()=>saveCart(getCart().filter(x=>x.id!==line.id));const order=element("button","Confirmar pedido","btn btn-success btn-sm");order.disabled=!p||p.stock<line.quantity;order.onclick=async()=>{if(await pedir(line.id,Number(line.quantity)))saveCart(getCart().filter(x=>x.id!==line.id));};row.append(input,remove,order);root.append(row);total+=Number(p?.price??line.price)*Number(line.quantity);}if(!cart.length)root.append(element("p","Tu carrito está vacío."));$("confirm-all").disabled=batchBusy||!cart.length;$("cart-total").textContent="Total estimado: "+money(total);}
function productCategory(name){const n=name.toLowerCase();return /paleta/.test(n)?"paletas":/bomb[oó]n|bombones/.test(n)?"bombones":/brownie|waffle|postre|copa/.test(n)?"postres":/pote|1000|500 ml|familiar/.test(n)?"formatos":"helados";}
function productPhoto(name,fallback){const n=name.toLowerCase();const file=/paleta.*choco/.test(n)?"paleta":/stracciatella/.test(n)?"stracciatella":/choco.*1000|1000.*choco/.test(n)?"chocolate":/frutos del bosque|frutos rojos/.test(n)&&!n.includes("pistacho")?"frutos":/pistacho/.test(n)&&!n.includes("frutos")?"pistacho":null;if(!file)return fallback;const wrap=document.createElement("div");wrap.className="product-visual";const img=document.createElement("img");img.className="product-photo";img.alt="Imagen ilustrativa de "+name;img.loading="lazy";img.src="css/productos/"+file+".webp";img.hidden=true;img.onload=()=>{img.hidden=false;fallback.hidden=true;};img.onerror=()=>{img.hidden=true;fallback.hidden=false;};wrap.append(fallback,img);return wrap;}
function art(name){const n=name.toLowerCase(),a=element("div","","gelato-art "+(n.includes("cono")?"cone":n.includes("1000")?"family":"cup")+" "+(n.includes("choco")?"chocolate":/fruto|frambuesa/.test(n)?"berry":/vainilla|stracciatella/.test(n)?"stracciatella":"pistachio"));a.setAttribute("aria-hidden","true");const v=element("span","","vessel");v.append(element("span","Gelato Artesanal"));a.append(element("span","","scoop scoop-one"),element("span","","scoop scoop-two"),v);return productPhoto(name,a);}
let token = null;
let role = null;
function setRole(value){role=value; $("admin-panel").hidden=role!=="admin";if(role!=="admin")$("mensajes-contacto").replaceChildren();}
const money=n=>Number(n).toLocaleString("es-CL",{style:"currency",currency:"CLP"});
async function sales(){if(role!=="admin")return;try{const r=await api("/reports/sales");$("ventas").textContent=`Ventas pagadas: ${money(r.sales_clp)} · Pagados: ${r.paid} · Pendientes: ${r.pending} · Anulados: ${r.cancelled}`;}catch(e){status(e.message);}}
async function receipt(id){try{const r=await api("/orders/"+id+"/receipt");const blob=new Blob([`${r.merchant}\n${r.notice}\nPedido: ${r.order_id}\nCantidad: ${r.quantity}\nTotal: ${money(r.total_clp)}\nEstado: pagado\n`],{type:"text/plain;charset=utf-8"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="gelato-"+id+".txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){status(e.message);}}
const $ = id => document.getElementById(id);
const status = message => { $("estado").textContent = message; };
async function api(path, method="GET", body=null) {
  const headers = {};
  if (body !== null) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = "Bearer " + token;
  const response = await fetch(BASE + path, {method, headers, body: body === null ? undefined : JSON.stringify(body)});
  const data = await response.json();
  const operation=response.headers.get("X-Operation-ID"); if(operation) $("operation").textContent="Operación: "+operation;
  if(response.status===401 && token){token=null; setRole(null); $("perfil").textContent=""; $("pedidos").replaceChildren();}
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Error HTTP " + response.status);
  return data;
}
function formData(form) {return Object.fromEntries(new FormData(form).entries());}
function element(tag,text,className="") {
  const el=document.createElement(tag);
  el.textContent=text;
  if (className) el.className=className;
  return el;
}
let buying=false;
const purchaseKeys=new Map();
function purchaseKey(id,quantity){const key=id+":"+quantity;if(!purchaseKeys.has(key))purchaseKeys.set(key,crypto.randomUUID());return purchaseKeys.get(key);}

async function catalogo() {
  status("Consultando catálogo...");
  try {
    const products=await api("/products");
    catalogProducts=products;
    $("catalogo").replaceChildren();
    $("admin-productos").replaceChildren();
    for (const product of products) {
      const col=element("div","","col-md-6");
      const card=element("div","","card h-100 text-dark");
      const body=element("div","","card-body");
      body.append(art(product.name),element("h3",product.name,"h5"),element("p","$"+product.price.toLocaleString("es-CL")+" · Stock: "+product.stock));
      const quantity=element("input","","form-control mb-2");
      quantity.type="number"; quantity.min="1"; quantity.max=String(Math.max(1,Math.min(50,product.stock))); quantity.value="1"; quantity.setAttribute("aria-label","Cantidad de helados");
      const button=element("button","Pedir helados","btn btn-success");
      button.disabled=product.stock<1;
      button.addEventListener("click",()=>{if(quantity.reportValidity()) pedir(product.id,Number(quantity.value));});
      const add=element("button","Agregar al carrito","btn btn-outline-dark ms-2");add.disabled=product.stock<1;add.onclick=()=>{if(quantity.reportValidity())addCart(product,Number(quantity.value));};
      body.append(quantity,button,add);card.append(body);col.append(card);$("catalogo").append(col);
      const edit=element("button","Editar "+product.name,"btn btn-outline-dark btn-sm");edit.onclick=async()=>{const name=prompt("Nombre",product.name);if(name===null)return;const price=prompt("Precio",product.price);if(price===null)return;const stock=prompt("Stock",product.stock);if(stock===null)return;try{await api("/products/"+product.id,"PUT",{name,price:Number(price),stock:Number(stock),active:true});await catalogo();}catch(e){status(e.message);}};
      const remove=element("button","Desactivar "+product.name,"btn btn-outline-danger btn-sm");remove.onclick=async()=>{if(!confirm("Desactivar producto?"))return;try{await api("/products/"+product.id,"DELETE");await catalogo();}catch(e){status(e.message);}};$("admin-productos").append(edit,remove);
    }
    if(!products.length)$("catalogo").append(element("p","Aún no hay productos. Un administrador debe agregarlos."));
    renderCart();
    status("Catálogo cargado.");
  } catch (err) { status("No se pudo obtener el catálogo: "+err.message); }
}
async function pedir(id,quantity) {
  if (!token) {status("Primero inicia sesión.");return;}
  if(buying)return; buying=true;
  try {
    const order=await api("/orders","POST",{product_id:id,quantity,purchase_key:purchaseKey(id,quantity)});
    if(order.status!=="pending"){purchaseKeys.delete(id+":"+quantity);await pedidos();status("El pedido ya existe: "+order.id);return true;}
    const payment=await api("/payments/"+order.id,"POST",{});
    status("Pedido creado por $"+order.total.toLocaleString("es-CL")+". Pago "+payment.status+" (sandbox, sin cobro real).");
    await Promise.all([catalogo(),pedidos()]);
    purchaseKeys.delete(id+":"+quantity);
    status("Pedido "+order.id+" · Pago "+payment.status+" (simulado)");
    return true;
  } catch(err){status("Operación no completada: "+err.message+". Revisa tus pedidos antes de reintentar.");} finally {buying=false;}
}
async function pedidos() {
  $("pedidos").replaceChildren();
  const session=token;
  if(!token){$("pedidos").append(element("li","Inicia sesión para ver tus pedidos.","list-group-item"));return;}
  try{
    const result=await api("/graphql","POST",{query:"query { myOrders { id quantity total status product { name } } }"});
    if(session!==token)return;
    $("pedidos").replaceChildren();
    if(result.errors)throw new Error(result.errors[0].message);
    for(const o of result.data.myOrders){
      const li=element("li",(o.product?.name || "Producto no disponible")+" · "+o.quantity+" u. · $"+o.total+" · "+o.status+" · "+o.id,"list-group-item");
      if(o.status==="pending"){
        const cancel=element("button","Anular","btn btn-sm btn-outline-danger ms-2");
        cancel.addEventListener("click",async()=>{try{await api("/orders/"+o.id+"/cancel","POST",{});await Promise.all([pedidos(),catalogo()]);}catch(err){status(err.message);}});
        li.append(cancel);const pay=element("button","Reintentar pago","btn btn-sm btn-outline-primary");pay.onclick=async()=>{try{const p=await api("/payments/"+o.id,"POST",{});status("Pago "+p.id+" · "+p.status);}catch(e){status(e.message);}};const confirmPay=element("button","Confirmar pago de prueba (admin)","btn btn-sm btn-outline-dark");confirmPay.onclick=async()=>{try{await api("/sandbox/confirm/"+o.id,"POST",{});await pedidos();await sales();}catch(e){status(e.message);}};li.append(pay);if(role==="admin")li.append(confirmPay);
      }
      if(o.status==="cancelling"){const resume=element("button","Reintentar anulación","btn btn-sm btn-outline-danger");resume.onclick=async()=>{try{await api("/orders/"+o.id+"/cancel","POST",{});await Promise.all([pedidos(),catalogo()]);}catch(e){status(e.message);}};li.append(resume);}
      if(o.status==="paid"){const b=element("button","Descargar comprobante","btn btn-outline-dark btn-sm ms-2");b.onclick=()=>receipt(o.id);li.append(b);}
      $("pedidos").append(li);
    }
    if(!result.data.myOrders.length)$("pedidos").append(element("li","Sin pedidos.","list-group-item"));
  }catch(err){if(session===token)status("Error consultando pedidos: "+err.message);}
}
$("registro").addEventListener("submit",async event=>{
  event.preventDefault();
  try{await api("/auth/register","POST",formData(event.target));status("Cuenta creada. Ahora inicia sesión.");event.target.reset();}
  catch(err){status("Registro: "+err.message);}
});
$("login").addEventListener("submit",async event=>{
  event.preventDefault();
  try{const result=await api("/auth/login","POST",formData(event.target));token=result.access_token;setRole(result.role);event.target.reset();const profile=await api("/me");$("perfil").textContent=profile.name;status("Sesión iniciada.");await pedidos();await sales();}
  catch(err){status("Acceso: "+err.message);}
});
$("salir").addEventListener("click",async()=>{try{if(token)await api("/auth/logout","POST",{});}catch(err){}finally{token=null;setRole(null);purchaseKeys.clear();$("ventas").textContent="Sin consultar.";$("perfil").textContent="";status("Sesión cerrada.");await pedidos();}});
$("producto").addEventListener("submit",async event=>{
  event.preventDefault();
  const data=formData(event.target);
  try{
    await api("/products","POST",{name:data.name,price:Number(data.price),stock:Number(data.stock),active:true});
    event.target.reset();await catalogo();
  }catch(err){status("Administración: "+err.message);}
});
$("recargar").addEventListener("click",pedidos);
$("actualizar-ventas").addEventListener("click",sales);
renderCart();catalogo();pedidos();

$("actualizar-contactos").addEventListener("click",async()=>{const session=token;if(role!=="admin")return;try{const rows=await api("/admin/contact");if(session!==token||role!=="admin")return;const root=$("mensajes-contacto");root.replaceChildren();for(const r of rows)root.append(element("li",r.name+" · "+r.email+" · "+r.message,"list-group-item"));if(!rows.length)root.append(element("li","Sin mensajes.","list-group-item"));}catch(e){status(e.message);}});

$("confirm-all").addEventListener("click",async()=>{if(batchBusy||buying)return;if(!token){status("Primero inicia sesión.");return;}batchBusy=true;renderCart();let completed=0;try{for(const line of getCart().slice()){const p=catalogProducts.find(x=>x.id===line.id);if(!p||p.stock<line.quantity){status("Stock insuficiente. Pedidos completados: "+completed);return;}if(!await pedir(line.id,Number(line.quantity)))return;saveCart(getCart().filter(x=>x.id!==line.id));completed++;}status("Carrito procesado: "+completed+" pedidos. Pagos simulados pendientes.");}finally{batchBusy=false;renderCart();}});
