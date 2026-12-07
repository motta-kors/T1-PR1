import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel, Field, ConfigDict
from .common import (SERVICE, KEY, DB, URL, conn, verify, obj, hash_password, request_internal,
    Contact, Register, Login, Product, Order, Reserve, FLAVORS, CartLine, CartQuote,
    CartPurchase, Promotion, flavor_limit, cart_identity, calculate_cart, cart_view)

router = APIRouter()

# Igualar el trabajo criptográfico incluso cuando el correo no existe.
DUMMY_SALT = secrets.token_hex(16)
DUMMY_HASH = hash_password(secrets.token_hex(32), DUMMY_SALT)

class SessionToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=128)


@router.post("/register",status_code=201)
async def register(p:Register,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    email=p.email.strip().lower()
    if "@" not in email: raise HTTPException(422,"Correo no válido")
    uid,salt=str(uuid4()),secrets.token_hex(16)
    try:
        with conn() as c: c.execute("INSERT INTO users VALUES(?,?,?,?,?)",(uid,email,hash_password(p.password,salt),salt,"client"))
    except sqlite3.IntegrityError: raise HTTPException(409,"Correo registrado")
    try: await request_internal("clients","POST","/profiles",{"user_id":uid,"name":p.name,"email":email})
    except HTTPException:
        with conn() as c: c.execute("DELETE FROM users WHERE id=?",(uid,))
        raise
    return {"user_id":uid}

@router.post("/login")
def login(p:Login,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c:
        u=c.execute("SELECT * FROM users WHERE email=?",(p.email.strip().lower(),)).fetchone()
        candidate = hash_password(p.password, u["salt"] if u else DUMMY_SALT)
        valid = secrets.compare_digest(u["hashed"] if u else DUMMY_HASH, candidate)
        if not u or not valid:
            raise HTTPException(401,"Credenciales inválidas")
        c.execute("DELETE FROM tokens WHERE expires<=?", (int(time.time()),))
        token=secrets.token_urlsafe(32)
        c.execute("INSERT INTO tokens VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),u["id"],int(time.time())+1800))
    return {"access_token":token,"token_type":"bearer","expires_in":1800,"role":u["role"]}

@router.post("/introspect")
def introspect(p:SessionToken,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    token=p.token
    with conn() as c:
        u=c.execute("SELECT u.id,u.role FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=? AND t.expires>?",(hashlib.sha256(token.encode()).hexdigest(),int(time.time()))).fetchone()
    return {"active":bool(u),"user_id":u["id"] if u else None,"role":u["role"] if u else None}

@router.post("/logout")
def logout(p:SessionToken,x_internal_key:str=Header(default="")):
    verify(x_internal_key)
    with conn() as c: c.execute("DELETE FROM tokens WHERE token_hash=?",(hashlib.sha256(p.token.encode()).hexdigest(),))
    return {"ok":True}

