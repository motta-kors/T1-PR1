import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel, Field, ConfigDict
from .common import (SERVICE, KEY, DB, URL, conn, verify, obj, hash_password, request_internal,
    Contact, Register, Login, Product, Order, Reserve, FLAVORS, CartLine, CartQuote,
    CartPurchase, Promotion, flavor_limit, cart_identity, calculate_cart, cart_view)

router = APIRouter()

class CartPayment(BaseModel):
    id: UUID
    order_id: UUID
    amount: int=Field(ge=0)
    status: str

def system_payment(key,user,role):
    verify(key,user,role,True)
    if user!="system": raise HTTPException(403,"Operación interna")

@router.post("/cart-payment/ensure")
def ensure_cart_payment(p:CartPayment,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    system_payment(x_internal_key,x_user_id,x_user_role)
    if p.status not in ("pending","paid","cancelled"): raise HTTPException(422,"Estado inválido")
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT OR IGNORE INTO payments VALUES(?,?,?,?)",(str(p.id),str(p.order_id),p.amount,p.status))
        row=c.execute("SELECT * FROM payments WHERE order_id=?",(str(p.order_id),)).fetchone()
        if not row or row["id"]!=str(p.id) or row["amount"]!=p.amount: raise HTTPException(409,"Pago incompatible")
        return {**obj(row),"mode":"sandbox"}

@router.get("/analytics/payments")
def analytics_payments(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        return {"paid":[obj(r) for r in c.execute("SELECT order_id,amount FROM payments WHERE status='paid'")]}

@router.post("/cart-payment/batch")
def batch_cart_payments(ids:list[UUID],x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    system_payment(x_internal_key,x_user_id,x_user_role)
    if len(ids)>50: raise HTTPException(422,"Máximo 50 compras")
    if not ids: return []
    with conn() as c:
        rows=c.execute("SELECT * FROM payments WHERE order_id IN ("+",".join("?" for _ in ids)+")",tuple(map(str,ids))).fetchall()
        return [{**obj(r),"mode":"sandbox"} for r in rows]

@router.get("/cart-payment/{oid}")
def read_cart_payment(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    system_payment(x_internal_key,x_user_id,x_user_role)
    with conn() as c: row=c.execute("SELECT * FROM payments WHERE order_id=?",(str(oid),)).fetchone()
    if not row: raise HTTPException(404,"Pago no encontrado")
    return {**obj(row),"mode":"sandbox"}

@router.post("/cart-payment/{oid}/{target}")
def update_cart_payment(oid:UUID,target:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    system_payment(x_internal_key,x_user_id,x_user_role)
    if target not in ("paid","cancelled"): raise HTTPException(422,"Estado inválido")
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM payments WHERE order_id=?",(str(oid),)).fetchone()
        if not row: raise HTTPException(404,"Pago no encontrado")
        if row["status"] not in ("pending",target): raise HTTPException(409,"Pago incompatible")
        c.execute("UPDATE payments SET status=? WHERE order_id=?",(target,str(oid)))
        return {"status":target}

@router.post("/payments/{oid}")
async def initiate(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    if not x_user_id: raise HTTPException(401,"Sesión requerida")
    order=await request_internal("orders","GET",f"/orders/{oid}",user=x_user_id,role=x_user_role)
    if order["status"]!="pending": raise HTTPException(409,"Pedido no pagable")
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        existing=c.execute("SELECT * FROM payments WHERE order_id=?",(oid,)).fetchone()
        if existing: return obj(existing)
        pay_id=str(uuid4())
        c.execute("INSERT INTO payments VALUES(?,?,?,?)",(pay_id,oid,order["total"],"pending"))
    return {"id":pay_id,"order_id":oid,"amount":order["total"],"status":"pending","mode":"sandbox"}

@router.post("/sandbox/confirm/{oid}")
async def confirm(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c:
        p=c.execute("SELECT * FROM payments WHERE order_id=?",(oid,)).fetchone()
        if not p: raise HTTPException(404,"Pago no encontrado")
        if p["status"]=="paid": return {"status":"paid","idempotent":True}
    await request_internal("orders","POST",f"/orders/{oid}/paid",user=x_user_id,role=x_user_role)
    with conn() as c: c.execute("UPDATE payments SET status='paid' WHERE order_id=?",(oid,))
    return {"status":"paid","idempotent":False}

