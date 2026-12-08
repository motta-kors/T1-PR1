"use strict";
const BASE = (location.protocol==="https:"?"/api/v1":location.protocol+"//"+location.hostname+":8000/api/v1");
let catalogProducts=[];
let batchBusy=false;
let cartOptions={flavors:[],formats:{}};
let checkoutIdentity=null;
const cartKey="gelato-cart";
function getCart(){try{const v=JSON.parse(sessionStorage.getItem(cartKey)||"[]");return Array.isArray(v)?v:[];}catch{return[];}}
function saveCart(cart){sessionStorage.setItem(cartKey,JSON.stringify(cart));renderCart();$("cart-discount").textContent="";}
function addCart(p,q){const cart=getCart(),existing=cart.find(x=>x.id===p.id),n=q+(existing?Number(existing.quantity):0);if(n>Math.min(50,p.stock)){status("No hay suficiente stock.");return;}if(existing)existing.quantity=n;else cart.push({id:p.id,name:p.name,price:p.price,quantity:n});saveCart(cart);status(p.name+" agregado al carrito.");}
function renderCart(){const cart=getCart(),root=$("cart-items");root.replaceChildren();$("cart-count").textContent=cart.reduce((n,x)=>n+Number(x.quantity||0),0);let total=0;for(const line of cart){const p=catalogProducts.find(x=>x.id===line.id),row=element("div","","cart-row");row.append(element("span",(p?.name||line.name)+" · "+money(p?.price??line.price)));const input=element("input","","form-control");input.type="number";input.min="1";input.max=String(Math.max(1,Math.min(50,p?.stock??50)));input.value=line.quantity;input.setAttribute("aria-label","Cantidad de "+line.name);input.onchange=()=>{if(input.reportValidity()){line.quantity=Number(input.value);saveCart(cart);}};const remove=element("button","Quitar","btn btn-outline-dark btn-sm");remove.onclick=()=>saveCart(getCart().filter(x=>x.id!==line.id));const order=element("button","Confirmar pedido","btn btn-success btn-sm");order.disabled=!p||p.stock<line.quantity;order.onclick=async()=>{if(await pedir(line.id,Number(line.quantity)))saveCart(getCart().filter(x=>x.id!==line.id));};row.append(input,remove,order);const limit=cartOptions.formats[p?.name||line.name]||0;if(limit){const box=element("fieldset","","flavor-options");box.append(element("legend","Elige hasta "+limit+" sabores"));for(const flavor of cartOptions.flavors){const label=element("label","");const check=document.createElement("input");check.type="checkbox";check.checked=(line.flavors||[]).includes(flavor);check.disabled=!check.checked&&(line.flavors||[]).length>=limit;check.onchange=()=>{line.flavors=check.checked?[...(line.flavors||[]),flavor]:(line.flavors||[]).filter(f=>f!==flavor);saveCart(cart);};label.append(check,document.createTextNode(" "+flavor));box.append(label);}row.append(box);}if((line.flavors||[]).length){order.disabled=true;order.title="Usa Confirmar carrito completo para conservar los sabores";}if(batchBusy){input.disabled=true;remove.disabled=true;order.disabled=true;row.querySelectorAll("input").forEach(x=>x.disabled=true);}root.append(row);total+=Number(p?.price??line.price)*Number(line.quantity);}if(!cart.length)root.append(element("p","Tu carrito está vacío."));$("confirm-all").disabled=batchBusy||!cart.length;$("cart-total").textContent="Total estimado: "+money(total);}
function productCategory(name){const n=name.toLowerCase();return /paleta/.test(n)?"paletas":/bomb[oó]n|bombones/.test(n)?"bombones":/brownie|waffle|postre|copa/.test(n)?"postres":/pote|1000|500 ml|familiar/.test(n)?"formatos":"helados";}
function productPhoto(name,fallback,image=null){const n=name.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim();const file=/pistacho/.test(n)&&/frutos del bosque|frutos rojos/.test(n)?"pistacho-frutos":/limon.*menta.*jengibre/.test(n)?"limon-menta-jengibre":/brownie/.test(n)?"brownie":/bomb[oó]n|bombones/.test(n)?"bombones":/pote familiar 1000/.test(n)?"familiar-1000":/pote mediano 500/.test(n)?"mediano-500":/paleta.*coraz[oó]n/.test(n)?"paleta-corazon":/pote individual 250/.test(n)?"individual-250":/paleta.*choco/.test(n)?"paleta":/stracciatella/.test(n)?"stracciatella":/chocolate/.test(n)?"chocolate":/frutos del bosque|frutos rojos/.test(n)&&!n.includes("pistacho")?"frutos":/pistacho/.test(n)&&!n.includes("frutos")?"pistacho":null;if(!file&&!image)return fallback;const wrap=document.createElement("div");wrap.className="product-visual";const img=document.createElement("img");img.className="product-photo";img.alt="Imagen ilustrativa de "+name;img.loading="eager";img.hidden=true;const loaded=()=>{img.hidden=false;fallback.hidden=true;};img.onload=loaded;img.onerror=()=>{img.hidden=true;fallback.hidden=false;};wrap.append(fallback,img);img.src=image||("css/productos/"+file+".webp?v=3");if(img.complete&&img.naturalWidth>0)loaded();return wrap;}
function art(name,image=null){const n=name.toLowerCase(),a=element("div","","gelato-art "+(n.includes("cono")?"cone":n.includes("1000")?"family":"cup")+" "+(n.includes("choco")?"chocolate":/fruto|frambuesa/.test(n)?"berry":/vainilla|stracciatella/.test(n)?"stracciatella":"pistachio"));a.setAttribute("aria-hidden","true");const v=element("span","","vessel");v.append(element("span","Gelato Artesanal"));a.append(element("span","","scoop scoop-one"),element("span","","scoop scoop-two"),v);return productPhoto(name,a,image);}
const sessionKey = 'gelato-session';
let token = null;
function savedSession(){try{return JSON.parse(sessionStorage.getItem(sessionKey)||'null');}catch{return null;}}
function rememberSession(value, userRole){sessionStorage.setItem(sessionKey,JSON.stringify({token:value,role:userRole}));}
function forgetSession(){sessionStorage.removeItem(sessionKey);}
async function restoreSession(){const saved=savedSession();if(!saved?.token){await pedidos();return;}token=saved.token;try{const profile=await api('/me');if(token!==saved.token)return;setRole(saved.role==='admin'?'admin':'client');$('perfil').textContent=profile.name;status('Sesión iniciada.');await Promise.all([pedidos(),cartHistory(),sales(),adminCatalog()]);}catch(e){if(!token)await pedidos();status('No se pudo recuperar la sesión: '+e.message);}}

let role = null;
function setRole(value){role=value; $("admin-panel").hidden=role!=="admin";if(role!=="admin"){$("mensajes-contacto").replaceChildren();for(const id of ["analytics-kpis","analytics-top","analytics-low"])$(id).replaceChildren();$("analytics-status").textContent="Sin consultar."; }}
const money=n=>Number(n).toLocaleString("es-CL",{style:"currency",currency:"CLP"});
async function sales(){if(role!=="admin")return;await analyticsDashboard();try{const r=await api("/reports/sales");$("ventas").textContent=`Ventas pagadas: ${money(r.sales_clp)} · Pagados: ${r.paid} · Pendientes: ${r.pending} · Anulados: ${r.cancelled}`;}catch(e){status(e.message);}}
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
  if(response.status===401 && token){forgetSession();token=null; setRole(null); $("perfil").textContent=""; $("pedidos").replaceChildren();}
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
      body.append(art(product.name,product.image),element("h3",product.name,"h5"),element("p","$"+product.price.toLocaleString("es-CL")+" · Stock: "+product.stock));
      const quantity=element("input","","form-control mb-2");
      quantity.type="number"; quantity.min="1"; quantity.max=String(Math.max(1,Math.min(50,product.stock))); quantity.value="1"; quantity.setAttribute("aria-label","Cantidad de helados");
      const button=element("button","Pedir helados","btn btn-success");
      button.disabled=product.stock<1;
      button.addEventListener("click",()=>{if(quantity.reportValidity()) pedir(product.id,Number(quantity.value));});
      const add=element("button","Agregar al carrito","btn btn-outline-dark ms-2");add.disabled=product.stock<1;add.onclick=()=>{if(quantity.reportValidity())addCart(product,Number(quantity.value));};
      body.append(quantity,button,add);card.append(body);col.append(card);$("catalogo").append(col);

    }
    if(!products.length)$("catalogo").append(element("p","Aún no hay productos. Un administrador debe agregarlos."));
    renderCart();
    if(role==="admin")await adminCatalog();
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
        li.append(cancel);const pay=element("button","Reintentar pago","btn btn-sm btn-outline-primary");pay.onclick=async()=>{try{const p=await api("/payments/"+o.id,"POST",{});status("Pago "+p.id+" · "+p.status);}catch(e){status(e.message);}};const confirmPay=element("button","Confirmar pago de prueba (admin)","btn btn-sm btn-outline-dark");confirmPay.onclick=async()=>{try{await api("/sandbox/confirm/"+o.id,"POST",{});await pedidos();await sales();await cartHistory();}catch(e){status(e.message);}};li.append(pay);if(role==="admin")li.append(confirmPay);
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
  try{const result=await api("/auth/login","POST",formData(event.target));token=result.access_token;rememberSession(token,result.role);checkoutIdentity=null;setRole(result.role);event.target.reset();const profile=await api("/me");$("perfil").textContent=profile.name;status("Sesión iniciada.");await pedidos();await cartHistory();await sales();await adminCatalog();}
  catch(err){status("Acceso: "+err.message);}
});
$("salir").addEventListener("click",async()=>{try{if(token)await api("/auth/logout","POST",{});}catch(err){}finally{forgetSession();token=null;checkoutIdentity=null;setRole(null);purchaseKeys.clear();$("ventas").textContent="Sin consultar.";$("perfil").textContent="";status("Sesión cerrada.");$("cart-history").replaceChildren();await pedidos();}});
let editingProduct=null;
function resetProductForm(){editingProduct=null;$("producto").reset();$("product-submit").textContent="Agregar producto";$("product-cancel").hidden=true;$("product-preview").hidden=true;$("product-preview").removeAttribute("src");}
async function readProductImage(file){if(!file)return null;if(!["image/png","image/jpeg","image/webp"].includes(file.type)||file.size>512000)throw Error("Selecciona PNG, JPEG o WebP de hasta 500 KB.");return await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(Error("No se pudo leer la imagen"));reader.readAsDataURL(file);});}
async function adminCatalog(){if(role!=="admin"||!token)return;const session=token;const products=await api("/admin/products");if(session!==token||role!=="admin")return;const root=$("admin-productos");root.replaceChildren();for(const p of products){const row=element("div","","border rounded p-2 my-2");row.append(element("strong",p.name),element("p",(p.active?"Activo":"Inactivo")+" · "+money(p.price)+" · Stock: "+p.stock,"small mb-2"));const edit=element("button","Editar "+p.name,"btn btn-outline-dark btn-sm me-2");edit.type="button";edit.onclick=()=>{editingProduct=p;const form=$("producto");for(const k of ["name","price","stock"])form.elements[k].value=p[k];form.elements.category.value=p.category||productCategory(p.name);form.elements.image.value="";$("product-submit").textContent="Guardar cambios";$("product-cancel").hidden=false;$("product-preview").hidden=!p.image;if(p.image)$("product-preview").src=p.image;form.scrollIntoView({behavior:"smooth",block:"center"});};const toggle=element("button",(p.active?"Desactivar ":"Activar ")+p.name,p.active?"btn btn-outline-danger btn-sm":"btn btn-outline-success btn-sm");toggle.type="button";toggle.onclick=async()=>{if(!confirm((p.active?"Desactivar ":"Activar ")+p.name+"?"))return;try{if(p.active)await api("/products/"+p.id,"DELETE");else await api("/admin/products/"+p.id+"/activate","POST",{});await catalogo();}catch(e){status(e.message);}};row.append(edit,toggle);root.append(row);}}
$("product-cancel").onclick=resetProductForm;
$("producto").elements.image.addEventListener("change",async e=>{try{const image=await readProductImage(e.target.files[0]);$("product-preview").hidden=!image;if(image)$("product-preview").src=image;}catch(err){e.target.value="";$("product-preview").hidden=true;status(err.message);}});
$("producto").addEventListener("submit",async event=>{
  event.preventDefault();
  const data=formData(event.target);
  try{
    const image=await readProductImage(event.target.elements.image.files[0]);
    const payload={name:data.name,price:Number(data.price),stock:Number(data.stock),category:data.category,active:editingProduct?Boolean(editingProduct.active):true};if(image)payload.image=image;
    await api(editingProduct?"/products/"+editingProduct.id:"/products",editingProduct?"PUT":"POST",payload);
    resetProductForm();await catalogo();
  }catch(err){status("Administración: "+err.message);}
});
$("recargar").addEventListener("click",pedidos);
$("actualizar-ventas").addEventListener("click",sales);
renderCart();catalogo();restoreSession();

$("actualizar-contactos").addEventListener("click",async()=>{const session=token;if(role!=="admin")return;try{const rows=await api("/admin/contact");if(session!==token||role!=="admin")return;const root=$("mensajes-contacto");root.replaceChildren();for(const r of rows)root.append(element("li",r.name+" · "+r.email+" · "+r.message,"list-group-item"));if(!rows.length)root.append(element("li","Sin mensajes.","list-group-item"));}catch(e){status(e.message);}});


function cartPayload(){return {items:getCart().map(l=>({product_id:l.id,quantity:Number(l.quantity),flavors:l.flavors||[]})),coupon:$("cart-coupon").value.trim().toUpperCase()};}
async function loadCartOptions(){try{cartOptions=await api("/cart/options");renderCart();const promos=await api("/promotions");$("promo-list").textContent=promos.map(p=>p.code+": "+p.percent+"% desde "+money(p.min_total)).join(" · ");}catch(e){status(e.message);}}
async function cartHistory(){if(!token)return;const session=token;try{const result=await api("/graphql","POST",{query:"query { myPurchases { id subtotal discount total status payment_id items { product_id name quantity flavors unit_price total product { id name stock } } payment { id amount status mode } } }"});if(result.errors?.length||!result.data?.myPurchases)throw new Error("No se pudo consultar el historial GraphQL. Reintenta.");const purchases=result.data.myPurchases;if(session!==token)return;const root=$("cart-history");root.replaceChildren();for(const purchase of purchases){const item=element("li",purchase.items.map(l=>l.name+" × "+l.quantity+(l.flavors.length?" ("+l.flavors.join(", ")+")":"")).join(" · ")+" | "+money(purchase.total)+" | "+purchase.status+" | Pago: "+(purchase.payment?.status||"no disponible")+" | Compra "+purchase.id,"list-group-item");if(["pending","confirming","cancelling"].includes(purchase.status)){for(const action of (purchase.status==="cancelling"?["cancel"]:purchase.status==="confirming"?(role==="admin"?["confirm"]:[]):(role==="admin"?["cancel","confirm"]:["cancel"]))){const b=element("button",action==="confirm"?"Confirmar pago de compra (admin)":"Anular compra","btn btn-outline-dark btn-sm");b.onclick=async()=>{try{await api("/cart/purchases/"+purchase.id+"/"+action,"POST",{});await cartHistory();await catalogo();await sales();}catch(e){status(e.message);await cartHistory();}};item.append(b);}}if(purchase.status==="paid"){const b=element("button","Comprobante de compra","btn btn-outline-dark btn-sm");b.onclick=()=>{const url=URL.createObjectURL(new Blob(["Gelato Artesanal · Comprobante simulado no tributario\n"+purchase.id+"\n"+purchase.items.map(l=>l.name+" x "+l.quantity+" "+l.flavors.join(", ")).join("\n")+"\nSubtotal: "+money(purchase.subtotal)+"\nDescuento: "+money(purchase.discount)+"\nTotal: "+money(purchase.total)],{type:"text/plain;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="gelato-compra-"+purchase.id+".txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};item.append(b);}root.append(item);}if(!purchases.length)root.append(element("li","Sin compras multiproducto.","list-group-item"));}catch(e){if(session===token)status(e.message);}}
$("quote-cart").addEventListener("click",async()=>{try{const q=await api("/cart/quote","POST",cartPayload());$("cart-discount").textContent="Subtotal "+money(q.subtotal)+" · Descuento "+money(q.discount)+" · Total "+money(q.total);}catch(e){$("cart-discount").textContent=e.message;}});
$("cart-coupon").addEventListener("input",()=>$("cart-discount").textContent="");
$("confirm-all").addEventListener("click",async()=>{if(batchBusy||buying)return;if(!token){status("Primero inicia sesión.");return;}const payload=cartPayload(),signature=JSON.stringify(payload);if(!checkoutIdentity||checkoutIdentity.signature!==signature)checkoutIdentity={signature,key:crypto.randomUUID()};batchBusy=true;renderCart();try{const purchase=await api("/cart/purchases","POST",{...payload,purchase_key:checkoutIdentity.key});saveCart([]);checkoutIdentity=null;await Promise.all([catalogo(),cartHistory()]);status("Compra registrada: "+purchase.id+" · Total "+money(purchase.total)+" · Pago "+purchase.status+" (simulado)");}catch(e){status("Compra no completada: "+e.message+". Puedes reintentar la misma compra.");}finally{batchBusy=false;renderCart();}});
$("promotion-form").addEventListener("submit",async e=>{e.preventDefault();const f=formData(e.target);try{await api("/admin/promotions","POST",{code:f.code,percent:Number(f.percent),min_total:Number(f.min_total),active:e.target.elements.active.checked});await loadCartOptions();status("Promoción guardada.");}catch(err){status(err.message);}});
$("recargar").addEventListener("click",cartHistory);
loadCartOptions();

async function analyticsDashboard(){
 if(role!=="admin"||!token)return;
 const session=token;
 const statusBox=$("analytics-status");
 statusBox.textContent="Consultando indicadores...";
 try{
  const r=await api("/admin/analytics");
  if(session!==token||role!=="admin")return;
  const kpis=$("analytics-kpis");kpis.replaceChildren();
  for(const [label,value] of [["Ventas pagadas",money(r.sales_clp)],["Pedidos totales",r.orders],["Ticket promedio",money(r.average_ticket_clp)],["Stock bajo",r.inventory.low_count],["Compras pagadas",r.paid],["Pendientes",r.pending],["Descuentos",money(r.discount_clp)],["Unidades vendidas",r.units_sold]]){
   const tile=element("div","","analytics-kpi");tile.append(element("span",label),element("strong",String(value)));kpis.append(tile);
  }
  const top=$("analytics-top");top.replaceChildren();
  const max=Math.max(1,...r.top_products.map(p=>p.units));
  for(const p of r.top_products){const row=element("div","","analytics-bar-row");row.append(element("span",p.name+" · "+p.units+" u."));const bar=document.createElement("progress");bar.max=max;bar.value=p.units;bar.setAttribute("aria-label",p.name+" unidades vendidas");row.append(bar);top.append(row);}
  if(!r.top_products.length)top.append(element("p","Sin ventas confirmadas.","small"));
  const low=$("analytics-low");low.replaceChildren();
  for(const p of r.inventory.low_stock)low.append(element("li",p.name+" · "+p.stock+" unidades","list-group-item"));
  if(!r.inventory.low_stock.length)low.append(element("li","Sin alertas de stock.","list-group-item"));
  statusBox.textContent=r.unmatched_paid_orders?"Atención: "+r.unmatched_paid_orders+" pedidos pagados sin coincidencia de pago; excluidos de ingresos.":"Indicadores actualizados · histórico completo.";
 }catch(e){if(session===token&&role==="admin"){for(const id of ["analytics-kpis","analytics-top","analytics-low"])$(id).replaceChildren();statusBox.textContent="No se pudieron consultar los indicadores: "+e.message;}}
}
