import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel, Field, ConfigDict
from .common import (SERVICE, KEY, DB, URL, conn, verify, obj, hash_password, request_internal,
    Contact, Register, Login, Product, Order, Reserve, FLAVORS, CartLine, CartQuote,
    CartPurchase, Promotion, flavor_limit, cart_identity, calculate_cart, cart_view)

router = APIRouter()

@router.post("/contact",status_code=201)
def contact(p:Contact,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",p.email): raise HTTPException(422,"Correo no válido")
    mid=str(uuid4())
    with conn() as c: c.execute("INSERT INTO contact_messages VALUES(?,?,?,?,?)",(mid,p.name,p.email,p.message,int(time.time())))
    return {"id":mid,"status":"stored"}

@router.get("/contact")
def list_contacts(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key,x_user_id,x_user_role,True)
    with conn() as c: return [obj(r) for r in c.execute("SELECT * FROM contact_messages ORDER BY rowid DESC LIMIT 100")]

@router.post("/profiles",status_code=201)
def profile_create(p:dict,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c: c.execute("INSERT INTO profiles(user_id,email,name) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET email=excluded.email,name=excluded.name",(p["user_id"],p["email"],p["name"]))
    return {"ok":True}

@router.get("/me")
def my_profile(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    verify(x_internal_key)
    if not x_user_id: raise HTTPException(401,"Identidad requerida")
    with conn() as c: r=c.execute("SELECT * FROM profiles WHERE user_id=?",(x_user_id,)).fetchone()
    if not r: raise HTTPException(404,"Perfil no encontrado")
    return obj(r)

