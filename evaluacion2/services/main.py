import os, sqlite3, secrets, hashlib, time, re, json, asyncio, base64, binascii
from typing import Literal
from pathlib import Path
from uuid import uuid4, uuid5, UUID, NAMESPACE_URL
from tracing import install_trace, operation_id
from contextlib import contextmanager
import httpx
from fastapi import FastAPI, HTTPException, Header, Request
import logging
log = logging.getLogger("uvicorn.error")
from pydantic import BaseModel, Field, ConfigDict, field_validator

SERVICE = os.environ["SERVICE"]
from internal_security import outbound_key, inbound_key
KEY = inbound_key(SERVICE)
DB = Path("/data") / f"{SERVICE}.db"
URL = {n: f"http://{n}:8000" for n in ("auth","inventory","orders","clients","payments")}
app = FastAPI(title=f"{SERVICE} (privado)", docs_url=None, redoc_url=None)
install_trace(app,SERVICE)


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
                        c.execute("INSERT INTO products(id,name,price,stock,active) VALUES(?,?,?,?,1)",(str(uuid4()),name,price,stock))
                c.execute("INSERT INTO catalog_init VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_expansion(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_expansion WHERE id=1").fetchone():
                for name,price,stock in [("Pistacho artesanal",5900,20),("Frutos del bosque",5900,20),("Pote individual 250 ml",3500,15),("Paleta de corazón",2900,30),("Paleta de chocolate",2900,30),("Bombones helados",4900,20),("Brownie con helado",5500,20)]:
                    if not c.execute("SELECT 1 FROM products WHERE name=?",(name,)).fetchone():
                        c.execute("INSERT INTO products(id,name,price,stock,active) VALUES(?,?,?,?,1)",(str(uuid4()),name,price,stock))
                c.execute("INSERT INTO catalog_expansion VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_revision_250(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_revision_250 WHERE id=1").fetchone():
                if not c.execute("SELECT 1 FROM products WHERE name='Pote individual 250 ml'").fetchone():
                    c.execute("UPDATE products SET name='Pote individual 250 ml',price=3500 WHERE name='Chocolate artesanal 1000 ml'")
                if not c.execute("SELECT 1 FROM products WHERE name='Pote individual 250 ml'").fetchone():
                    c.execute("INSERT INTO products(id,name,price,stock,active) VALUES(?,?,?,?,1)",(str(uuid4()),"Pote individual 250 ml",3500,15))
                if not c.execute("SELECT 1 FROM products WHERE name='Paleta de corazón'").fetchone():
                    c.execute("INSERT INTO products(id,name,price,stock,active) VALUES(?,?,?,?,1)",(str(uuid4()),"Paleta de corazón",2900,30))
                c.execute("INSERT INTO catalog_revision_250 VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS catalog_revision_limon(id INTEGER PRIMARY KEY)")
            if not c.execute("SELECT id FROM catalog_revision_limon WHERE id=1").fetchone():
                if not c.execute("SELECT 1 FROM products WHERE name='Limón Menta Jengibre'").fetchone():
                    c.execute("UPDATE products SET name='Limón Menta Jengibre' WHERE name='Cono doble barquillo'")
                c.execute("INSERT INTO catalog_revision_limon VALUES(1)")
            c.execute("CREATE TABLE IF NOT EXISTS cart_purchases(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,purchase_key TEXT NOT NULL,request_json TEXT NOT NULL,items_json TEXT NOT NULL,subtotal INTEGER NOT NULL,discount INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL,payment_id TEXT NOT NULL,created_at INTEGER NOT NULL,UNIQUE(user_id,purchase_key))")
            columns={r["name"] for r in c.execute("PRAGMA table_info(products)")}
            if "category" not in columns: c.execute("ALTER TABLE products ADD COLUMN category TEXT")
            if "image" not in columns: c.execute("ALTER TABLE products ADD COLUMN image TEXT")
            c.execute("CREATE TABLE IF NOT EXISTS cart_promotions(code TEXT PRIMARY KEY,percent INTEGER NOT NULL,min_total INTEGER NOT NULL,active INTEGER NOT NULL)")
            c.execute("INSERT OR IGNORE INTO cart_promotions VALUES('GELATO10',10,10000,1)")
            c.execute("CREATE TABLE IF NOT EXISTS reservations(order_id TEXT PRIMARY KEY,product_id TEXT NOT NULL,quantity INTEGER NOT NULL,unit_price INTEGER)")
            if "unit_price" not in {r["name"] for r in c.execute("PRAGMA table_info(reservations)")}:
                c.execute("ALTER TABLE reservations ADD COLUMN unit_price INTEGER")
        if SERVICE=="orders":
            c.execute("CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,product_id TEXT NOT NULL,quantity INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS cart_purchases(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,purchase_key TEXT NOT NULL,request_json TEXT NOT NULL,items_json TEXT NOT NULL,subtotal INTEGER NOT NULL,discount INTEGER NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL,payment_id TEXT NOT NULL,created_at INTEGER NOT NULL,UNIQUE(user_id,purchase_key))")
        if SERVICE=="payments": c.execute("CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY,order_id TEXT UNIQUE,amount INTEGER,status TEXT)")

def verify(key,user=None,role=None,admin=False):
    if not secrets.compare_digest(key or "",KEY): raise HTTPException(403,"Servicio no autorizado")
    if admin and (not user or role!="admin"): raise HTTPException(403,"Administrador requerido")

def obj(row): return dict(row) if row else None

def hash_password(pw,salt): return hashlib.scrypt(pw.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

async def request_internal(service,method,path,body=None,user="system",role="admin"):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r=await client.request(method,URL[service]+path,json=body,headers={"x-internal-key":outbound_key(service),"x-user-id":user,"x-user-role":role,"x-operation-id":operation_id.get()})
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
    email: str
    password: str=Field(min_length=1,max_length=128)
class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str=Field(min_length=1,max_length=120)
    price: int=Field(ge=0)
    stock: int=Field(ge=0)
    active: bool=True
    category: Literal["helados","paletas","bombones","postres","formatos"] | None = None
    image: str | None = Field(default=None,max_length=700000)
    @field_validator("image")
    @classmethod
    def validate_image(cls,value):
        if value is None: return value
        match=re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)",value)
        if not match: raise ValueError("Imagen PNG, JPEG o WebP requerida")
        try: raw=base64.b64decode(match[2],validate=True)
        except (ValueError,binascii.Error): raise ValueError("Imagen inválida")
        if len(raw)>512000 or not raw: raise ValueError("Imagen superior a 500 KB o vacía")
        kind=match[1]
        if not ((kind=="png" and raw.startswith(b"\x89PNG\r\n\x1a\n")) or (kind=="jpeg" and raw.startswith(b"\xff\xd8\xff")) or (kind=="webp" and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP")):
            raise ValueError("Formato de imagen inválido")
        return value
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

if SERVICE=="auth":
    @app.post("/register",status_code=201)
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

    @app.post("/login")
    def login(p:Login,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c:
            u=c.execute("SELECT * FROM users WHERE email=?",(p.email.strip().lower(),)).fetchone()
            if not u or not secrets.compare_digest(u["hashed"],hash_password(p.password,u["salt"])):
                raise HTTPException(401,"Credenciales inválidas")
            token=secrets.token_urlsafe(32)
            c.execute("INSERT INTO tokens VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),u["id"],int(time.time())+1800))
        return {"access_token":token,"token_type":"bearer","expires_in":1800,"role":u["role"]}

    @app.post("/introspect")
    def introspect(p:dict,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        token=p.get("token","")
        with conn() as c:
            u=c.execute("SELECT u.id,u.role FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=? AND t.expires>?",(hashlib.sha256(token.encode()).hexdigest(),int(time.time()))).fetchone()
        return {"active":bool(u),"user_id":u["id"] if u else None,"role":u["role"] if u else None}

    @app.post("/logout")
    def logout(p:dict,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c: c.execute("DELETE FROM tokens WHERE token_hash=?",(hashlib.sha256(p.get("token","").encode()).hexdigest(),))
        return {"ok":True}

if SERVICE=="clients":
    @app.post("/contact",status_code=201)
    def contact(p:Contact,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",p.email): raise HTTPException(422,"Correo no válido")
        mid=str(uuid4())
        with conn() as c: c.execute("INSERT INTO contact_messages VALUES(?,?,?,?,?)",(mid,p.name,p.email,p.message,int(time.time())))
        return {"id":mid,"status":"stored"}

    @app.get("/contact")
    def list_contacts(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c: return [obj(r) for r in c.execute("SELECT * FROM contact_messages ORDER BY rowid DESC LIMIT 100")]

    @app.post("/profiles",status_code=201)
    def profile_create(p:dict,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c: c.execute("INSERT INTO profiles(user_id,email,name) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET email=excluded.email,name=excluded.name",(p["user_id"],p["email"],p["name"]))
        return {"ok":True}

    @app.get("/me")
    def my_profile(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key)
        if not x_user_id: raise HTTPException(401,"Identidad requerida")
        with conn() as c: r=c.execute("SELECT * FROM profiles WHERE user_id=?",(x_user_id,)).fetchone()
        if not r: raise HTTPException(404,"Perfil no encontrado")
        return obj(r)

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

if SERVICE=="inventory":
    @app.get("/cart/options")
    def cart_options(x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        return {"flavors":FLAVORS,"formats":{"Pote individual 250 ml":2,"Pote mediano 500 ml":2,"Pote familiar 1000 ml":4}}

    @app.get("/promotions")
    def promotions(x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c: return [obj(r) for r in c.execute("SELECT * FROM cart_promotions WHERE active=1 ORDER BY code")]

    @app.post("/promotions")
    def set_promotion(p:Promotion,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c: c.execute("INSERT INTO cart_promotions VALUES(?,?,?,?) ON CONFLICT(code) DO UPDATE SET percent=excluded.percent,min_total=excluded.min_total,active=excluded.active",(p.code.upper(),p.percent,p.min_total,int(p.active)))
        return {"ok":True,"code":p.code.upper()}

    @app.post("/cart/quote")
    def cart_quote(p:CartQuote,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c:
            c.execute("BEGIN")
            return calculate_cart(c,p)[0]

    @app.post("/cart/reservations",status_code=201)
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

    @app.get("/cart/reservations")
    def list_cart_purchases(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role)
        with conn() as c:
            rows=c.execute("SELECT * FROM cart_purchases ORDER BY rowid DESC LIMIT 100") if x_user_role=="admin" else c.execute("SELECT * FROM cart_purchases WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,))
            return [{**cart_view(r),"user_id":r["user_id"],"purchase_key":r["purchase_key"],"request_json":r["request_json"]} for r in rows]

    @app.post("/cart/reservations/{oid}/{action}")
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

    @app.get("/recovery/cart-reservations")
    def recovery_reservations(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        if x_user_id!="system": raise HTTPException(403,"Operación interna")
        with conn() as c:
            rows=c.execute("SELECT * FROM cart_purchases WHERE status='pending' ORDER BY created_at").fetchall()
        return [{**cart_view(r),"user_id":r["user_id"],"purchase_key":r["purchase_key"],"request_json":r["request_json"]} for r in rows]

    @app.get("/cart/reservations/{oid}")
    def get_cart_reservation(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role)
        with conn() as c: row=c.execute("SELECT * FROM cart_purchases WHERE id=?",(str(oid),)).fetchone()
        if not row: raise HTTPException(404,"Compra no encontrada")
        if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
        return {**cart_view(row),"user_id":row["user_id"],"purchase_key":row["purchase_key"],"request_json":row["request_json"]}

    @app.get("/analytics/inventory")
    def analytics_inventory(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            totals=obj(c.execute("SELECT COUNT(*) AS products,COALESCE(SUM(stock),0) AS units,SUM(CASE WHEN stock<=5 THEN 1 ELSE 0 END) AS low_count FROM products WHERE active=1").fetchone())
            low=[obj(r) for r in c.execute("SELECT id,name,stock FROM products WHERE active=1 AND stock<=5 ORDER BY stock,name LIMIT 20")]
        return {**totals,"low_count":totals["low_count"] or 0,"low_stock":low}

    @app.get("/products")
    def list_products(x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c: return [obj(x) for x in c.execute("SELECT id,name,price,stock,category,image FROM products WHERE active=1 ORDER BY name LIMIT 100").fetchall()]

    @app.get("/admin/products")
    def admin_products(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c: return [obj(r) for r in c.execute("SELECT id,name,price,stock,active,category,image FROM products ORDER BY name LIMIT 500")]

    @app.post("/admin/products/{pid}/activate")
    def activate_product(pid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            r=c.execute("UPDATE products SET active=1 WHERE id=?",(str(pid),))
            if not r.rowcount: raise HTTPException(404,"Producto no encontrado")
        return {"ok":True}

    @app.get("/products/{pid}")
    def get_product(pid:str,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c: p=c.execute("SELECT id,name,price,stock,category,image FROM products WHERE id=? AND active=1",(pid,)).fetchone()
        if not p: raise HTTPException(404,"Producto no encontrado")
        return obj(p)

    @app.post("/products",status_code=201)
    def add_product(p:Product,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        pid=str(uuid4())
        with conn() as c: c.execute("INSERT INTO products(id,name,price,stock,active,category,image) VALUES(?,?,?,?,?,?,?)",(pid,p.name,p.price,p.stock,int(p.active),p.category,p.image))
        return {"id":pid,**p.model_dump()}

    @app.put("/products/{pid}")
    def put_product(pid:str,p:Product,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            result=c.execute("UPDATE products SET name=?,price=?,stock=?,active=?,category=COALESCE(?,category),image=COALESCE(?,image) WHERE id=?",(p.name,p.price,p.stock,int(p.active),p.category,p.image,pid))
            if not result.rowcount: raise HTTPException(404,"Producto no encontrado")
        return {"id":pid,**p.model_dump()}

    @app.delete("/products/{pid}")
    def delete_product(pid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            r=c.execute("UPDATE products SET active=0 WHERE id=?",(pid,))
            if not r.rowcount: raise HTTPException(404,"Producto no encontrado")
        return {"ok":True}

    @app.post("/reserve")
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

    @app.post("/release/{order_id}")
    def release(order_id:str,x_internal_key:str=Header(default="")):
        verify(x_internal_key)
        with conn() as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT * FROM reservations WHERE order_id=?",(order_id,)).fetchone()
            if r:
                c.execute("UPDATE products SET stock=stock+? WHERE id=?",(r["quantity"],r["product_id"]))
                c.execute("DELETE FROM reservations WHERE order_id=?",(order_id,))
        return {"released":bool(r)}

if SERVICE=="orders":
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

    @app.post("/cart/purchases",status_code=201)
    async def create_cart(p:CartPurchase,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role)
        snapshot=await request_internal("inventory","POST","/cart/reservations",p.model_dump(mode="json"),user=x_user_id,role=x_user_role)
        return cart_view(await materialize_cart(snapshot))

    @app.get("/cart/purchases")
    async def cart_history(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role)
        snapshots=await request_internal("inventory","GET","/cart/reservations",user=x_user_id,role=x_user_role)
        for snapshot in snapshots:
            if not cart_row(snapshot["id"]) or cart_row(snapshot["id"])["status"]=="creating":
                await materialize_cart(snapshot)
        with conn() as c:
            rows=c.execute("SELECT * FROM cart_purchases ORDER BY rowid DESC LIMIT 100") if x_user_role=="admin" else c.execute("SELECT * FROM cart_purchases WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,))
            return [cart_view(r) for r in rows]

    @app.post("/cart/purchases/{oid}/{action}")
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
        snapshots=await request_internal("inventory","GET","/recovery/cart-reservations")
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

    async def reconciliation_loop():
        while True:
            await asyncio.sleep(10)
            try: await reconcile_once()
            except Exception: log.warning("recovery dependencies unavailable; will retry")

    @app.on_event("startup")
    async def start_reconciliation():
        app.state.reconciliation=asyncio.create_task(reconciliation_loop())

    @app.on_event("shutdown")
    async def stop_reconciliation():
        app.state.reconciliation.cancel()
        try: await app.state.reconciliation
        except asyncio.CancelledError: pass

    @app.get("/cart/purchases/{oid}/payment")
    async def cart_payment(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        cart_identity(x_internal_key,x_user_id,x_user_role)
        row=cart_row(str(oid))
        if not row: raise HTTPException(404,"Compra no encontrada")
        if row["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Compra ajena")
        return await request_internal("payments","GET",f"/cart-payment/{oid}")

    @app.get("/analytics/orders")
    def analytics_orders(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            c.execute("BEGIN")
            counts={r["status"]:r["n"] for r in c.execute("SELECT status,COUNT(*) AS n FROM (SELECT status FROM orders UNION ALL SELECT status FROM cart_purchases) GROUP BY status")}
            singles=[obj(r) for r in c.execute("SELECT id,product_id,quantity,total FROM orders WHERE status='paid'")]
            carts=[obj(r) for r in c.execute("SELECT id,items_json,total,discount FROM cart_purchases WHERE status='paid'")]
        return {"counts":counts,"singles":singles,"carts":[{**{k:v for k,v in r.items() if k!="items_json"},"items":json.loads(r["items_json"])} for r in carts]}

    @app.get("/admin/sales")
    @app.get("/reports/sales")
    def sales_report(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            rows=c.execute("SELECT status,COUNT(*) AS count,COALESCE(SUM(total),0) AS total FROM (SELECT status,total FROM orders UNION ALL SELECT status,total FROM cart_purchases) GROUP BY status").fetchall()
        counts={r["status"]:r["count"] for r in rows}
        return {"orders":sum(counts.values()),"paid":counts.get("paid",0),"pending":counts.get("pending",0),"cancelled":counts.get("cancelled",0),"sales_clp":sum(r["total"] for r in rows if r["status"]=="paid"),"orders_paid":counts.get("paid",0),"orders_pending":counts.get("pending",0),"mode":"sandbox","total_clp":sum(r["total"] for r in rows if r["status"]=="paid")}

    @app.get("/orders/{oid}/receipt")
    async def receipt(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        order=get_order(oid,x_internal_key,x_user_id,x_user_role)
        if order["status"]!="paid": raise HTTPException(409,"El pedido no está pagado")
        return {"merchant":"Gelato Artesanal","receipt_id":oid,"order_id":oid,"product_id":order["product_id"],"quantity":order["quantity"],"total_clp":order["total"],"status":"paid","notice":"Comprobante comercial simulado, no tributario","document_type":"Comprobante comercial simulado, no tributario"}

    @app.post("/orders",status_code=201)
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

    @app.get("/orders")
    def my_orders(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key)
        if not x_user_id: raise HTTPException(401,"Sesión requerida")
        with conn() as c:
            if x_user_role=="admin": rows=c.execute("SELECT * FROM orders ORDER BY rowid DESC LIMIT 100").fetchall()
            else: rows=c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY rowid DESC LIMIT 100",(x_user_id,)).fetchall()
        return [obj(r) for r in rows]

    @app.get("/orders/{oid}")
    def get_order(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key)
        if not x_user_id: raise HTTPException(401,"Sesión requerida")
        with conn() as c: r=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        if not r: raise HTTPException(404,"Pedido no encontrado")
        if r["user_id"]!=x_user_id and x_user_role!="admin": raise HTTPException(403,"Pedido ajeno")
        return obj(r)

    @app.post("/orders/{oid}/cancel")
    async def cancel(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key)
        current=get_order(oid,x_internal_key,x_user_id,x_user_role)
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

    @app.post("/orders/{oid}/paid")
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

if SERVICE=="payments":
    class CartPayment(BaseModel):
        id: UUID
        order_id: UUID
        amount: int=Field(ge=0)
        status: str

    def system_payment(key,user,role):
        verify(key,user,role,True)
        if user!="system": raise HTTPException(403,"Operación interna")

    @app.post("/cart-payment/ensure")
    def ensure_cart_payment(p:CartPayment,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        system_payment(x_internal_key,x_user_id,x_user_role)
        if p.status not in ("pending","paid","cancelled"): raise HTTPException(422,"Estado inválido")
        with conn() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("INSERT OR IGNORE INTO payments VALUES(?,?,?,?)",(str(p.id),str(p.order_id),p.amount,p.status))
            row=c.execute("SELECT * FROM payments WHERE order_id=?",(str(p.order_id),)).fetchone()
            if not row or row["id"]!=str(p.id) or row["amount"]!=p.amount: raise HTTPException(409,"Pago incompatible")
            return {**obj(row),"mode":"sandbox"}

    @app.get("/analytics/payments")
    def analytics_payments(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            return {"paid":[obj(r) for r in c.execute("SELECT order_id,amount FROM payments WHERE status='paid'")]}

    @app.post("/cart-payment/batch")
    def batch_cart_payments(ids:list[UUID],x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        system_payment(x_internal_key,x_user_id,x_user_role)
        if len(ids)>50: raise HTTPException(422,"Máximo 50 compras")
        if not ids: return []
        with conn() as c:
            rows=c.execute("SELECT * FROM payments WHERE order_id IN ("+",".join("?" for _ in ids)+")",tuple(map(str,ids))).fetchall()
            return [{**obj(r),"mode":"sandbox"} for r in rows]

    @app.get("/cart-payment/{oid}")
    def read_cart_payment(oid:UUID,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        system_payment(x_internal_key,x_user_id,x_user_role)
        with conn() as c: row=c.execute("SELECT * FROM payments WHERE order_id=?",(str(oid),)).fetchone()
        if not row: raise HTTPException(404,"Pago no encontrado")
        return {**obj(row),"mode":"sandbox"}

    @app.post("/cart-payment/{oid}/{target}")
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

    @app.post("/payments/{oid}")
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

    @app.post("/sandbox/confirm/{oid}")
    async def confirm(oid:str,x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
        verify(x_internal_key,x_user_id,x_user_role,True)
        with conn() as c:
            p=c.execute("SELECT * FROM payments WHERE order_id=?",(oid,)).fetchone()
            if not p: raise HTTPException(404,"Pago no encontrado")
            if p["status"]=="paid": return {"status":"paid","idempotent":True}
        await request_internal("orders","POST",f"/orders/{oid}/paid",user=x_user_id,role=x_user_role)
        with conn() as c: c.execute("UPDATE payments SET status='paid' WHERE order_id=?",(oid,))
        return {"status":"paid","idempotent":False}
