import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel, Field, ConfigDict
from .common import (app, log, SERVICE, KEY, DB, URL, conn, verify, obj, hash_password, request_internal,
    Contact, Register, Login, Product, Order, Reserve, FLAVORS, CartLine, CartQuote,
    CartPurchase, Promotion, flavor_limit, cart_identity, calculate_cart, cart_view)

router = APIRouter()

def cart_row(oid):
    with conn() as c: return c.execute("SELECT * FROM cart_purchases WHERE id=?",(oid,)).fetchone()

async def materialize_cart(snapshot):
    # Inventory keeps a reservation journal, including historical reservations.
    # Orders is the authoritative purchase state; Payments owns the payment.
    oid=snapshot["id"]
    with conn() as c:
        c.execute("INSERT OR IGNORE INTO cart_purchases VALUES(?,?,?,?,?,?,?,?,?,?,?)",(oid,snapshot["user_id"],snapshot["purchase_key"],snapshot["request_json"],json.dumps(snapshot["items"],ensure_ascii=False),snapshot["subtotal"],snapshot["discount"],snapshot["total"],"creating",snapshot["payment_id"],snapshot["created_at"]))
    row=cart_row(oid)
    if row["status"]=="creating":
        await request_internal("payments","POST","/cart-payment/ensure",{"id":row["payment_id"],"order_id":oid,"amount":row["total"],"status":snapshot["status"]})
        with conn() as c: c.execute("UPDATE cart_purchases SET status=? WHERE id=? AND status='creating'",(snapshot["status"],oid))
    return cart_row(oid)

@router.post("/cart/purchases",status_code=201)
async def create_cart(p:CartPurchase,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    snapshot=await request_internal("inventory","POST","/cart/reservations",p.model_dump(mode="json"),user=x_user_id,role=x_user_role)
    return cart_view(await materialize_cart(snapshot))

@router.get("/cart/purchases")
async def cart_history(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    snapshots=await request_internal("inventory","GET","/cart/reservations",user=x_user_id,role=x_user_role)
    for snapshot in snapshots:
        if not cart_row(snapshot["id"]) or cart_row(snapshot["id"])["status"]=="creating":
            await materialize_cart(snapshot)
    with conn() as c:
        rows=c.execute("SELECT * FROM cart_purchases ORDER BY rowid DESC LIMIT 100") if x_user_role=="admin" else c.execute("SELECT * FROM cart_purchases WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,))
        return [cart_view(r) for r in rows]

@router.post("/cart/purchases/{oid}/{action}")
async def cart_transition(oid:UUID,action:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    if action not in ("confirm","cancel"): raise HTTPException(404,"Acción no válida")
    cart_identity(x_internal_key,x_user_id,x_user_role,action=="confirm")
    oid=str(oid)
    row=cart_row(oid)
    if not row or row["status"]=="creating":
        snapshot=await request_internal("inventory","GET",f"/cart/reservations/{oid}",user=x_user_id,role=x_user_role)
        row=await materialize_cart(snapshot)
    if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
    target,working=("paid","confirming") if action=="confirm" else ("cancelled","cancelling")
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM cart_purchases WHERE id=?",(oid,)).fetchone()
        if row["status"]==target: return cart_view(row)
        if row["status"] not in ("pending",working): raise HTTPException(409,"Estado incompatible")
        c.execute("UPDATE cart_purchases SET status=? WHERE id=?",(working,oid))
    # Persist transition before remote calls. Retries repeat only idempotent operations.
    await request_internal("payments","POST",f"/cart-payment/{oid}/{target}")
    await request_internal("inventory","POST",f"/cart/reservations/{oid}/{action}",user=x_user_id,role=x_user_role)
    with conn() as c: c.execute("UPDATE cart_purchases SET status=? WHERE id=? AND status=?",(target,oid,working))
    return cart_view(cart_row(oid))

async def reconcile_once():
    # Recover reservations committed before Orders could persist them.
    try:
        snapshots=await request_internal("inventory","GET","/recovery/cart-reservations")
    except HTTPException:
        log.warning("recovery inventory unavailable; continuing local transitions")
        snapshots=[]
    for snapshot in snapshots:
        try:
            row=cart_row(snapshot["id"])
            if not row or row["status"]=="creating":
                await materialize_cart(snapshot)
        except Exception:
            log.warning("recovery deferred for cart %s",snapshot["id"])
    with conn() as c:
        rows=c.execute("SELECT id,status FROM cart_purchases WHERE status IN ('confirming','cancelling') ORDER BY created_at").fetchall()
    for row in rows:
        try:
            await cart_transition(UUID(row["id"]),"confirm" if row["status"]=="confirming" else "cancel",KEY,"system","admin")
        except Exception:
            log.warning("recovery transition deferred for cart %s",row["id"])

    # Recover interrupted cancellations of individual orders as well.
    with conn() as c:
        singles=c.execute("SELECT id FROM orders WHERE status='cancelling'").fetchall()
    for row in singles:
        try:
            await cancel(row["id"],KEY,"system","admin")
        except Exception:
            log.warning("recovery cancellation deferred for order %s",row["id"])

async def reconciliation_loop():
    while True:
        await asyncio.sleep(10)
        try: await reconcile_once()
        except Exception: log.warning("recovery dependencies unavailable; will retry")

@router.on_event("startup")
async def start_reconciliation():
    app.state.reconciliation=asyncio.create_task(reconciliation_loop())

@router.on_event("shutdown")
async def stop_reconciliation():
    app.state.reconciliation.cancel()
    try: await app.state.reconciliation
    except asyncio.CancelledError: pass

@router.get("/cart/purchases/{oid}/payment")
async def cart_payment(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    row=cart_row(str(oid))
    if not row: raise HTTPException(404,"Compra no encontrada")
    if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
    return await request_internal("payments","GET",f"/cart-payment/{oid}")

@router.get("/analytics/orders")
def analytics_orders(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        c.execute("BEGIN")
        counts={r["status"]:r["n"] for r in c.execute("SELECT status,COUNT(*) AS n FROM (SELECT status FROM orders UNION ALL SELECT status FROM cart_purchases) GROUP BY status")}
        singles=[obj(r) for r in c.execute("SELECT id,product_id,quantity,total FROM orders WHERE status='paid'")]
        carts=[obj(r) for r in c.execute("SELECT id,items_json,total,discount FROM cart_purchases WHERE status='paid'")]
    return {"counts":counts,"singles":singles,"carts":[{**{k:v for k,v in r.items() if k!="items_json"},"items":json.loads(r["items_json"])} for r in carts]}

@router.get("/admin/sales")
@router.get("/reports/sales")
def sales_report(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        rows=c.execute("SELECT status,COUNT(*) AS count,COALESCE(SUM(total),0) AS total FROM (SELECT status,total FROM orders UNION ALL SELECT status,total FROM cart_purchases) GROUP BY status").fetchall()
    counts={r["status"]:r["count"] for r in rows}
    return {"orders":sum(counts.values()),"paid":counts.get("paid",0),"pending":counts.get("pending",0),"cancelled":counts.get("cancelled",0),"sales_clp":sum(r["total"] for r in rows if r["status"]=="paid"),"orders_paid":counts.get("paid",0),"orders_pending":counts.get("pending",0),"mode":"sandbox","total_clp":sum(r["total"] for r in rows if r["status"]=="paid")}

@router.get("/orders/{oid}/receipt")
async def receipt(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    order=get_order(oid,x_internal_key,x_user_id,x_user_role)
    if order["status"]!="paid": raise HTTPException(409,"El pedido no está pagado")
    return {"merchant":"Gelato Artesanal","receipt_id":oid,"order_id":oid,"product_id":order["product_id"],"quantity":order["quantity"],"total_clp":order["total"],"status":"paid","notice":"Comprobante comercial simulado, no tributario","document_type":"Comprobante comercial simulado, no tributario"}

@router.post("/orders",status_code=201)
async def create_order(p:Order,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    if not x_user_id: raise HTTPException(401,"Sesión requerida")
    try: product_id=str(UUID(p.product_id))
    except ValueError: raise HTTPException(422,"Producto inválido")
    # UUID determinista por cuenta y clave; el precio se fija al reservar stock.
    oid=str(uuid5(NAMESPACE_URL,"gelato/order/"+x_user_id+"/"+str(p.purchase_key))) if p.purchase_key else str(uuid4())
    def result(existing):
        if existing["product_id"]!=product_id or existing["quantity"]!=p.quantity:
            raise HTTPException(409,"Clave de compra reutilizada con otros datos")
        return {"id":oid,"status":existing["status"],"total":existing["total"]}
    with conn() as c:
        existing=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(oid,x_user_id)).fetchone()
    if existing: return result(existing)
    reservation=await request_internal("inventory","POST","/reserve",{"order_id":oid,"product_id":product_id,"quantity":p.quantity})
    total=reservation["unit_price"]*p.quantity
    # Inserción única: reintentos simultáneos comparten reserva y pedido.
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT OR IGNORE INTO orders VALUES(?,?,?,?,?,?)",(oid,x_user_id,product_id,p.quantity,total,"pending"))
        existing=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(oid,x_user_id)).fetchone()
        if not existing: raise HTTPException(409,"No se pudo registrar el pedido")
        return result(existing)

@router.get("/orders")
def my_orders(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    if not x_user_id: raise HTTPException(401,"Sesión requerida")
    with conn() as c:
        if x_user_role=="admin": rows=c.execute("SELECT * FROM orders ORDER BY rowid DESC LIMIT 100").fetchall()
        else: rows=c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,)).fetchall()
    return [obj(r) for r in rows]

@router.get("/orders/{oid}")
def get_order(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    if not x_user_id: raise HTTPException(401,"Sesión requerida")
    with conn() as c: r=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
    if not r: raise HTTPException(404,"Pedido no encontrado")
    if r["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Pedido ajeno")
    return obj(r)

@router.post("/orders/{oid}/cancel")
async def cancel(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    current=get_order(oid,x_internal_key,x_user_id,x_user_role)
    if current["status"]=="cancelled": return {"status":"cancelled"}
    if current["status"] not in ("pending","cancelling"): raise HTTPException(409,"No se puede anular")
    # Transición atómica pending -> cancelling: impide competir con paid.
    if current["status"]=="pending":
        with conn() as c:
            changed=c.execute("UPDATE orders SET status='cancelling' WHERE id=? AND status='pending'",(oid,))
            if not changed.rowcount: raise HTTPException(409,"Pedido ya modificado")
    # Si la dependencia falla, conservar cancelling: reintentar no duplica stock
    # ni permite pagar un pedido cuya reserva podría haberse liberado.
    await request_internal("inventory","POST",f"/release/{oid}")
    with conn() as c:
        c.execute("UPDATE orders SET status='cancelled' WHERE id=? AND status='cancelling'",(oid,))
    return {"status":"cancelled"}

@router.post("/orders/{oid}/paid")
def mark_paid(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        existing=c.execute("SELECT status FROM orders WHERE id=?",(oid,)).fetchone()
        if not existing: raise HTTPException(404,"Pedido no encontrado")
        if existing["status"]=="paid": return {"status":"paid","idempotent":True}
        if existing["status"]!="pending": raise HTTPException(409,"Estado inválido")
        r=c.execute("UPDATE orders SET status='paid' WHERE id=? AND status='pending'",(oid,))
        if not r.rowcount: raise HTTPException(409,"Cambio concurrente")
    return {"status":"paid","idempotent":False}

