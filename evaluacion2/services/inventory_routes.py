import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel, Field, ConfigDict
from .common import (SERVICE, KEY, DB, URL, conn, verify, obj, hash_password, request_internal,
    Contact, Register, Login, Product, Order, Reserve, FLAVORS, CartLine, CartQuote,
    CartPurchase, Promotion, flavor_limit, cart_identity, calculate_cart, cart_view)

router = APIRouter()

@router.get("/cart/options")
def cart_options(x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    return {"flavors":FLAVORS,"formats":{"Pote individual 250 ml":2,"Pote mediano 500 ml":2,"Pote familiar 1000 ml":4}}

@router.get("/promotions")
def promotions(x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c: return [obj(r) for r in c.execute("SELECT * FROM cart_promotions WHERE active=1 ORDER BY code")]

@router.post("/promotions")
def set_promotion(p:Promotion,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c: c.execute("INSERT INTO cart_promotions VALUES(?,?,?,?) ON CONFLICT(code) DO UPDATE SET percent=excluded.percent,min_total=excluded.min_total,active=excluded.active",(p.code.upper(),p.percent,p.min_total,int(p.active)))
    return {"ok":True,"code":p.code.upper()}

@router.post("/cart/quote")
def cart_quote(p:CartQuote,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c:
        c.execute("BEGIN")
        return calculate_cart(c,p)[0]

@router.post("/cart/reservations",status_code=201)
def purchase_cart(p:CartPurchase,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    key=str(p.purchase_key)
    payload=json.dumps(p.model_dump(mode="json",exclude={"purchase_key"}),sort_keys=True,ensure_ascii=False)
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        existing=c.execute("SELECT * FROM cart_purchases WHERE user_id=? AND purchase_key=?",(x_user_id,key)).fetchone()
        if existing:
            if existing["request_json"]!=payload: raise HTTPException(409,"Clave de compra reutilizada con otros datos")
            return {**cart_view(existing),"user_id":existing["user_id"],"purchase_key":existing["purchase_key"],"request_json":existing["request_json"]}
        quote,stock=calculate_cart(c,p)
        for pid,quantity in stock.items():
            changed=c.execute("UPDATE products SET stock=stock-? WHERE id=? AND active=1 AND stock>=?",(quantity,pid,quantity))
            if not changed.rowcount: raise HTTPException(409,"Stock insuficiente")
        oid=str(uuid5(NAMESPACE_URL,"gelato/cart/"+x_user_id+"/"+key))
        payment_id=str(uuid5(NAMESPACE_URL,"gelato/payment/"+oid))
        c.execute("INSERT INTO cart_purchases VALUES(?,?,?,?,?,?,?,?,?,?,?)",(oid,x_user_id,key,payload,json.dumps(quote["items"],ensure_ascii=False),quote["subtotal"],quote["discount"],quote["total"],"pending",payment_id,int(time.time())))
        return {**cart_view(c.execute("SELECT * FROM cart_purchases WHERE id=?",(oid,)).fetchone()),"user_id":x_user_id,"purchase_key":key,"request_json":payload}

@router.get("/cart/reservations")
def list_cart_purchases(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    with conn() as c:
        rows=c.execute("SELECT * FROM cart_purchases ORDER BY rowid DESC LIMIT 100") if x_user_role=="admin" else c.execute("SELECT * FROM cart_purchases WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,))
        return [{**cart_view(r),"user_id":r["user_id"],"purchase_key":r["purchase_key"],"request_json":r["request_json"]} for r in rows]

@router.post("/cart/reservations/{oid}/{action}")
def transition_cart(oid:UUID,action:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    if action not in ("confirm","cancel"): raise HTTPException(404,"Acción no válida")
    cart_identity(x_internal_key,x_user_id,x_user_role,action=="confirm")
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM cart_purchases WHERE id=?",(str(oid),)).fetchone()
        if not row: raise HTTPException(404,"Compra no encontrada")
        if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
        target="paid" if action=="confirm" else "cancelled"
        if row["status"]==target: return cart_view(row)
        if row["status"]!="pending": raise HTTPException(409,"Estado incompatible")
        if action=="cancel":
            for line in json.loads(row["items_json"]):
                c.execute("UPDATE products SET stock=stock+? WHERE id=?",(line["quantity"],line["product_id"]))
        c.execute("UPDATE cart_purchases SET status=? WHERE id=?",(target,str(oid)))
        return cart_view(c.execute("SELECT * FROM cart_purchases WHERE id=?",(str(oid),)).fetchone())

@router.get("/recovery/cart-reservations")
def recovery_reservations(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    if x_user_id!="system": raise HTTPException(403,"Operación interna")
    with conn() as c:
        rows=c.execute("SELECT * FROM cart_purchases WHERE status='pending' ORDER BY created_at").fetchall()
    return [{**cart_view(r),"user_id":r["user_id"],"purchase_key":r["purchase_key"],"request_json":r["request_json"]} for r in rows]

@router.get("/cart/reservations/{oid}")
def get_cart_reservation(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    cart_identity(x_internal_key,x_user_id,x_user_role)
    with conn() as c: row=c.execute("SELECT * FROM cart_purchases WHERE id=?",(str(oid),)).fetchone()
    if not row: raise HTTPException(404,"Compra no encontrada")
    if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
    return {**cart_view(row),"user_id":row["user_id"],"purchase_key":row["purchase_key"],"request_json":row["request_json"]}

@router.get("/analytics/inventory")
def analytics_inventory(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        totals=obj(c.execute("SELECT COUNT(*) AS products,COALESCE(SUM(stock),0) AS units,SUM(CASE WHEN stock<=5 THEN 1 ELSE 0 END) AS low_count FROM products WHERE active=1").fetchone())
        low=[obj(r) for r in c.execute("SELECT id,name,stock FROM products WHERE active=1 AND stock<=5 ORDER BY stock,name LIMIT 20")]
    return {**totals,"low_count":totals["low_count"] or 0,"low_stock":low}

@router.get("/products")
def list_products(x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c: return [obj(x) for x in c.execute("SELECT id,name,price,stock FROM products WHERE active=1 ORDER BY name LIMIT 100").fetchall()]

@router.get("/products/{pid}")
def get_product(pid:str,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c: p=c.execute("SELECT id,name,price,stock FROM products WHERE id=? AND active=1",(pid,)).fetchone()
    if not p: raise HTTPException(404,"Producto no encontrado")
    return obj(p)

@router.post("/products",status_code=201)
def add_product(p:Product,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    pid=str(uuid4())
    with conn() as c: c.execute("INSERT INTO products VALUES(?,?,?,?,?)",(pid,p.name,p.price,p.stock,int(p.active)))
    return {"id":pid,**p.model_dump()}

@router.put("/products/{pid}")
def put_product(pid:str,p:Product,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        result=c.execute("UPDATE products SET name=?,price=?,stock=?,active=? WHERE id=?",(p.name,p.price,p.stock,int(p.active),pid))
        if not result.rowcount: raise HTTPException(404,"Producto no encontrado")
    return {"id":pid,**p.model_dump()}

@router.delete("/products/{pid}")
def delete_product(pid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        r=c.execute("UPDATE products SET active=0 WHERE id=?",(pid,))
        if not r.rowcount: raise HTTPException(404,"Producto no encontrado")
    return {"ok":True}

@router.post("/reserve")
def reserve(p:Reserve,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        exists=c.execute("SELECT * FROM reservations WHERE order_id=?",(p.order_id,)).fetchone()
        if exists:
            if exists["product_id"]!=p.product_id or exists["quantity"]!=p.quantity:
                raise HTTPException(409,"Reserva incompatible")
            if exists["unit_price"] is None:
                raise HTTPException(409,"Reserva histórica sin precio")
            return {"reserved":True,"unit_price":exists["unit_price"]}
        product=c.execute("SELECT price FROM products WHERE id=? AND active=1",(p.product_id,)).fetchone()
        if not product: raise HTTPException(404,"Producto no encontrado")
        r=c.execute("UPDATE products SET stock=stock-? WHERE id=? AND active=1 AND stock>=?",(p.quantity,p.product_id,p.quantity))
        if not r.rowcount: raise HTTPException(409,"Stock insuficiente")
        c.execute("INSERT INTO reservations(order_id,product_id,quantity,unit_price) VALUES(?,?,?,?)",(p.order_id,p.product_id,p.quantity,product["price"]))
        return {"reserved":True,"unit_price":product["price"]}

@router.post("/release/{order_id}")
def release(order_id:str,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT * FROM reservations WHERE order_id=?",(order_id,)).fetchone()
        if r:
            c.execute("UPDATE products SET stock=stock+? WHERE id=?",(r["quantity"],r["product_id"]))
            c.execute("DELETE FROM reservations WHERE order_id=?",(order_id,))
    return {"released":bool(r)}

