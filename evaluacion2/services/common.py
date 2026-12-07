import os, sqlite3, secrets, hashlib, time, re, json, asyncio
from pathlib import Path
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from tracing import install_trace, operation_id
from contextlib import contextmanager
import httpx
from fastapi import FastAPI, HTTPException, Header, Request
from contextvars import ContextVar
import logging
operation_id = ContextVar("operation_id", default="")
log = logging.getLogger("uvicorn.error")
from pydantic import BaseModel, Field, ConfigDict

SERVICE = os.environ["SERVICE"]
KEY = __import__("pathlib").Path(os.environ["INTERNAL_SERVICE_KEY_FILE"]).read_text().strip() if os.getenv("INTERNAL_SERVICE_KEY_FILE") else os.environ["INTERNAL_SERVICE_KEY"]
DB = Path("/data") / f"{SERVICE}.db"
URL = {n: f"http://{n}:8000" for n in ("auth","inventory","orders","clients","payments")}
app = FastAPI(title=f"{SERVICE} (privado)", docs_url=None, redoc_url=None)
install_trace(app,SERVICE)

@app.middleware("http")
async def trace(request: Request, call_next):
    op = request.headers.get("x-operation-id", "")
    marker = operation_id.set(op)
    try:
        response = await call_next(request)
        if op:
            log.info("operation_id=%s service=%s method=%s status=%s", op, SERVICE, request.method, response.status_code)
        return response
    finally:
        operation_id.reset(marker)

@contextmanager
def conn():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=15)
    c.row_factory=sqlite3.Row
    try:
        yield c
        c.commit()
    except:
        c.rollback()
        raise
    finally: c.close()

@app.on_event("startup")
def setup():
    with conn() as c:
        if SERVICE=="auth":
            c.execute("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE,hashed TEXT,salt TEXT,role TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS tokens(token_hash TEXT PRIMARY KEY,user_id TEXT,expires INTEGER)")
        if SERVICE=="clients":
            c.execute("CREATE TABLE IF NOT EXISTS profiles(user_id TEXT PRIMARY KEY,email TEXT,name TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS contact_messages(id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL,message TEXT NOT NULL,created_at INTEGER NOT NULL)")
        if SERVICE=="inventory":
            c.execute("CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT NOT NULL,price INTEGER NOT NULL,stock INTEGER NOT NULL,active INTEGER DEFAULT 1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_init(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_init WHERE id=1").fetchone():
                if not c.execute("SELECT 1 FROM products LIMIT 1").fetchone():
                    for name,price,stock in [("Limón Menta Jengibre",4500,30),("Pote familiar 1000 ml",9900,20),("Pote mediano 500 ml",5900,25),("Pistacho y frutos del bosque",6500,15),("Stracciatella artesanal",5900,20),("Chocolate artesanal",5900,20)]:
                        c.execute("INSERT INTO products VALUES(?,?,?,?,1)",(str(uuid4()),name,price,stock))
                c.execute("INSERT INTO catalog_init VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_expansion(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_expansion WHERE id=1").fetchone():
                for name,price,stock in [("Pistacho artesanal",5900,20),("Frutos del bosque",5900,20),("Pote individual 250 ml",3500,15),("Paleta de corazón",2900,30),("Paleta de chocolate",2900,30),("Bombones helados",4900,20),("Brownie con helado",5500,20)]:
                    if not c.execute("SELECT 1 FROM products WHERE name=?",(name,)).fetchone():
                        c.execute("INSERT INTO products VALUES(?,?,?,?,1)",(str(uuid4()),name,price,stock))
                c.execute("INSERT INTO catalog_expansion VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_revision_250(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_revision_250 WHERE id=1").fetchone():
                if not c.execute("SELECT 1 FROM products WHERE name='Pote individual 250 ml'").fetchone():
                    c.execute("UPDATE products SET name='Pote individual 250 ml',price=3500 WHERE name='Chocolate artesanal 1000 ml'")
                if not c.execute("SELECT 1 FROM products WHERE name='Pote individual 250 ml'").fetchone():
                    c.execute("INSERT INTO products VALUES(?,?,?,?,1)",(str(uuid4()),"Pote individual 250 ml",3500,15))
                if not c.execute("SELECT 1 FROM products WHERE name='Paleta de corazón'").fetchone():
                    c.execute("INSERT INTO products VALUES(?,?,?,?,1)",(str(uuid4()),"Paleta de corazón",2900,30))
                c.execute("INSERT INTO catalog_revision_250 VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_revision_limon(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_revision_limon WHERE id=1").fetchone():
                if not c.execute("SELECT 1 FROM products WHERE name='Limón Menta Jengibre'").fetchone():
                    c.execute("UPDATE products SET name='Limón Menta Jengibre' WHERE name='Cono doble barquillo'")
                c.execute("INSERT INTO catalog_revision_limon VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS cart_purchases(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,purchase_key TEXT NOT NULL,request_json TEXT NOT NULL,items_json TEXT NOT NULL,subtotal INTEGER NOT NULL,discount INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL,payment_id TEXT NOT NULL,created_at INTEGER NOT NULL,UNIQUE(user_id,purchase_key))")
            c.execute("CREATE TABLE IF NOT EXISTS cart_promotions(code TEXT PRIMARY KEY,percent INTEGER NOT NULL,min_total INTEGER NOT NULL,active INTEGER NOT NULL)")
            c.execute("INSERT OR IGNORE INTO cart_promotions VALUES('GELATO10',10,10000,1)")
            c.execute("CREATE TABLE IF NOT EXISTS reservations(order_id TEXT PRIMARY KEY,product_id TEXT NOT NULL,quantity INTEGER NOT NULL,unit_price INTEGER)")
            if "unit_price" not in {r["name"] for r in c.execute("PRAGMA table_info(reservations)")}:
                c.execute("ALTER TABLE reservations ADD COLUMN unit_price INTEGER")
        if SERVICE=="orders":
            c.execute("CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,product_id TEXT NOT NULL,quantity INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS cart_purchases(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,purchase_key TEXT NOT NULL,request_json TEXT NOT NULL,items_json TEXT NOT NULL,subtotal INTEGER NOT NULL,discount INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL,payment_id TEXT NOT NULL,created_at INTEGER NOT NULL,UNIQUE(user_id,purchase_key))")
        if SERVICE=="payments": c.execute("CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY,order_id TEXT UNIQUE,amount INTEGER,status TEXT)")

        # Índices aditivos: se crean también sobre bases existentes, sin borrar datos.
        indexes = {
            "auth": (
                "CREATE INDEX IF NOT EXISTS idx_tokens_expires ON tokens(expires)",
                "CREATE INDEX IF NOT EXISTS idx_tokens_user ON tokens(user_id)",
            ),
            "inventory": (
                "CREATE INDEX IF NOT EXISTS idx_products_active_name ON products(active,name)",
                "CREATE INDEX IF NOT EXISTS idx_products_active_stock_name ON products(active,stock,name)",
                "CREATE INDEX IF NOT EXISTS idx_cart_status_created ON cart_purchases(status,created_at)",
            ),
            "orders": (
                "CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)",
                "CREATE INDEX IF NOT EXISTS idx_cart_status_created ON cart_purchases(status,created_at)",
            ),
            "payments": (
                "CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status)",
            ),
        }
        for statement in indexes.get(SERVICE, ()):
            c.execute(statement)


def verify(key,user=None,role=None,admin=False):
    if not secrets.compare_digest((key or "").encode("utf-8"),KEY.encode("utf-8")): raise HTTPException(403,"Servicio no autorizado")
    if admin and (not user or role!="admin"): raise HTTPException(403,"Administrador requerido")

def obj(row): return dict(row) if row else None

def hash_password(pw,salt): return hashlib.scrypt(pw.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

async def request_internal(service,method,path,body=None,user="system",role="admin"):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r=await client.request(method,URL[service]+path,json=body,headers={"x-internal-key":KEY,"x-user-id":user,"x-user-role":role,"x-operation-id":operation_id.get()})
    except httpx.RequestError: raise HTTPException(503,"Dependencia no disponible")
    if r.status_code>=400:
        try: msg=r.json().get("detail","Error del servicio")
        except ValueError: msg="Error del servicio"
        raise HTTPException(r.status_code,msg)
    return r.json() if r.content else None

class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str=Field(min_length=1,max_length=100)
    email: str=Field(min_length=5,max_length=150)
    message: str=Field(min_length=5,max_length=2000)

class Register(BaseModel):
    email: str=Field(min_length=5,max_length=150)
    name: str=Field(min_length=1,max_length=100)
    password: str=Field(min_length=10,max_length=128)
class Login(BaseModel):
    email: str=Field(min_length=1,max_length=150)
    password: str=Field(min_length=1,max_length=128)
class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str=Field(min_length=1,max_length=120)
    price: int=Field(ge=0)
    stock: int=Field(ge=0)
    active: bool=True
class Order(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str
    quantity: int=Field(ge=1,le=50)
    purchase_key: UUID | None = None
class Reserve(BaseModel):
    order_id: str
    product_id: str
    quantity: int=Field(ge=1,le=50)

@app.get("/health")
def health(): return {"status":"ok","service":SERVICE}

FLAVORS=("Pistacho","Chocolate","Vainilla","Stracciatella","Frutos del bosque","Lúcuma","Limón Menta Jengibre")
class CartLine(BaseModel):
    model_config=ConfigDict(extra="forbid")
    product_id: UUID
    quantity: int=Field(ge=1,le=50)
    flavors: list[str]=Field(default_factory=list,max_length=4)
class CartQuote(BaseModel):
    model_config=ConfigDict(extra="forbid")
    items: list[CartLine]=Field(min_length=1,max_length=20)
    coupon: str=Field(default="",max_length=30)
class CartPurchase(CartQuote):
    purchase_key: UUID
class Promotion(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    code: str=Field(min_length=3,max_length=30,pattern=r"^[A-Za-z0-9_-]+$")
    percent: int=Field(ge=1,le=50)
    min_total: int=Field(ge=0,le=10000000)
    active: bool=True

def flavor_limit(name):
    n=name.lower()
    if n=="pote familiar 1000 ml": return 4
    if n in ("pote mediano 500 ml","pote individual 250 ml"): return 2
    return 0

def cart_identity(key,user,role,admin=False):
    verify(key,user,role,admin)
    if not user: raise HTTPException(401,"Sesión requerida")

def calculate_cart(c,p):
    lines=[]; stock_by_product={}
    for line in p.items:
        pid=str(line.product_id)
        product=c.execute("SELECT * FROM products WHERE id=? AND active=1",(pid,)).fetchone()
        if not product: raise HTTPException(404,"Producto no disponible")
        limit=flavor_limit(product["name"])
        if len(set(line.flavors))!=len(line.flavors) or any(f not in FLAVORS for f in line.flavors) or len(line.flavors)>limit:
            raise HTTPException(422,"Selección de sabores no válida para el formato")
        stock_by_product[pid]=stock_by_product.get(pid,0)+line.quantity
        if stock_by_product[pid]>product["stock"]: raise HTTPException(409,"Stock insuficiente: "+product["name"])
        lines.append({"product_id":pid,"name":product["name"],"quantity":line.quantity,"flavors":line.flavors,"unit_price":product["price"],"total":product["price"]*line.quantity})
    subtotal=sum(l["total"] for l in lines)
    discount=0
    if p.coupon.strip():
        promo=c.execute("SELECT * FROM cart_promotions WHERE code=? AND active=1",(p.coupon.strip().upper(),)).fetchone()
        if not promo: raise HTTPException(422,"Cupón no válido")
        if subtotal<promo["min_total"]: raise HTTPException(422,"Compra mínima para el cupón: "+str(promo["min_total"]))
        discount=subtotal*promo["percent"]//100
    return {"items":lines,"subtotal":subtotal,"discount":discount,"total":subtotal-discount},stock_by_product

def cart_view(row):
    return {"id":row["id"],"items":json.loads(row["items_json"]),"subtotal":row["subtotal"],"discount":row["discount"],"total":row["total"],"status":row["status"],"payment_id":row["payment_id"],"mode":"sandbox","created_at":row["created_at"]}
