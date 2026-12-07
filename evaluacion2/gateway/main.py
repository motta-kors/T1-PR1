import os, time, json, logging
from collections import OrderedDict, deque
from tracing import install_trace, operation_id
from uuid import UUID
import httpx

log = logging.getLogger('uvicorn.error')
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

KEY=__import__("pathlib").Path(os.environ["INTERNAL_SERVICE_KEY_FILE"]).read_text().strip() if os.getenv("INTERNAL_SERVICE_KEY_FILE") else os.environ["INTERNAL_SERVICE_KEY"]
HOSTS={x:f"http://{x}:8000" for x in ("auth","inventory","orders","clients","payments","graphql","analytics")}
app=FastAPI(title="Gelato Artesanal - API Gateway",version="2.0")
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv("FRONTEND_ORIGIN","http://localhost:8081").split(",")],allow_methods=["GET","POST","PUT","DELETE"],allow_headers=["Authorization","Content-Type"],expose_headers=["X-Operation-ID"])

# Local sliding-window limits. Never trust caller-provided forwarded IP headers.
WINDOW=60
BUCKETS=OrderedDict()
MAX_BUCKETS=10000
def allow_request(key,limit):
    now=time.monotonic()
    if key not in BUCKETS:
        if len(BUCKETS)>=MAX_BUCKETS:
            oldest=next(iter(BUCKETS))
            if BUCKETS[oldest] and now-BUCKETS[oldest][-1]<WINDOW:
                return False
            BUCKETS.popitem(last=False)
        BUCKETS[key]=deque()
    q=BUCKETS[key]
    while q and now-q[0]>=WINDOW: q.popleft()
    BUCKETS.move_to_end(key)
    if len(q)>=limit: return False
    q.append(now)
    return True

@app.middleware("http")
async def rate_limit(request:Request,call_next):
    if not request.url.path.startswith("/api/v1/") or request.method=="OPTIONS":
        return await call_next(request)
    ip=request.client.host if request.client else "unknown"
    path=request.url.path
    # General IP ceiling plus tighter login/register limits; no tokens in logs.
    if not allow_request(("general",ip),int(os.getenv("API_RATE_LIMIT","1200"))):
        return JSONResponse({"detail":"Demasiadas solicitudes"},status_code=429,headers={"Retry-After":"60"})
    if path in ("/api/v1/auth/login","/api/v1/auth/register"):
        if not allow_request((path,ip),int(os.getenv("AUTH_RATE_LIMIT","120"))):
            return JSONResponse({"detail":"Demasiados intentos de autenticación"},status_code=429,headers={"Retry-After":"60"})
    return await call_next(request)

install_trace(app,"gateway",public=True)

# Lista cerrada: el navegador no elige destinos internos, políticas ni cabeceras de identidad.
ROUTES={
    ("GET","/api/v1/admin/analytics"):("analytics","/dashboard","admin"),
    ("GET","/api/v1/cart/options"):("inventory","/cart/options","public"),
    ("GET","/api/v1/promotions"):("inventory","/promotions","public"),
    ("POST","/api/v1/admin/promotions"):("inventory","/promotions","admin"),
    ("POST","/api/v1/cart/quote"):("inventory","/cart/quote","public"),
    ("POST","/api/v1/cart/purchases"):("orders","/cart/purchases","client"),
    ("GET","/api/v1/cart/purchases"):("orders","/cart/purchases","client"),
    ("POST","/api/v1/contact"):("clients","/contact","public"),
    ("GET","/api/v1/admin/contact"):("clients","/contact","admin"),
    ("GET","/api/v1/reports/sales"):("orders","/reports/sales","admin"),
    ("GET","/api/v1/products"):("inventory","/products","public"),
    ("GET","/api/v1/me"):("clients","/me","client"),
    ("GET","/api/v1/orders"):("orders","/orders","client"),
    ("POST","/api/v1/orders"):("orders","/orders","client"),
    ("POST","/api/v1/auth/register"):("auth","/register","public"),
    ("POST","/api/v1/auth/login"):("auth","/login","public"),
    ("POST","/api/v1/auth/logout"):("auth","/logout","client"),
    ("POST","/api/v1/products"):("inventory","/products","admin"),
    ("GET","/api/v1/admin/sales"):("orders","/reports/sales","admin"),
    ("POST","/api/v1/graphql"):("graphql","/graphql","client"),
}
async def upstream(service,method,path,body=None,identity=None,token=None):
    headers={"x-internal-key":KEY,"x-operation-id":operation_id.get()}
    if identity:
        headers.update({"x-user-id":identity["user_id"],"x-user-role":identity["role"]})
    if token: body={"token":token}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r=await client.request(method,HOSTS[service]+path,json=body,headers=headers)
    except httpx.TimeoutException:
        log.warning("operation_id=%s service=%s error=timeout", operation_id.get(), service)
        raise HTTPException(504,"Tiempo de espera del servicio agotado")
    except httpx.RequestError:
        log.warning("operation_id=%s service=%s error=connection", operation_id.get(), service)
        raise HTTPException(503,"Servicio temporalmente no disponible")
    if r.status_code >= 500:
        log.warning("operation_id=%s service=%s upstream_status=%s", operation_id.get(), service, r.status_code)
        raise HTTPException(r.status_code if r.status_code in (503, 504) else 502,"Error del servicio interno")
    if r.status_code==204: return Response(status_code=204)
    try: payload=r.json()
    except ValueError: raise HTTPException(502,"Respuesta inválida del servicio")
    return JSONResponse(payload,status_code=r.status_code)

async def who(request):
    authorization=request.headers.get("authorization","")
    if not authorization.startswith("Bearer "): raise HTTPException(401,"Token requerido")
    token=authorization[7:].strip()
    if not token: raise HTTPException(401,"Token requerido")
    r=await upstream("auth","POST","/introspect",{"token":token})
    if r.status_code in (401, 403):
        raise HTTPException(401,"Sesión inválida o expirada")
    if r.status_code != 200:
        raise HTTPException(502,"Respuesta inválida de autenticación")
    try:
        data=json.loads(r.body)
    except (ValueError, AttributeError):
        raise HTTPException(502,"Respuesta inválida de autenticación")
    if not isinstance(data, dict) or not isinstance(data.get("active"), bool):
        raise HTTPException(502,"Respuesta inválida de autenticación")
    if not data["active"]:
        raise HTTPException(401,"Sesión inválida o expirada")
    if not isinstance(data.get("user_id"), str) or not data["user_id"] or data.get("role") not in ("client", "admin"):
        raise HTTPException(502,"Identidad inválida del servicio de autenticación")
    return data,token

@app.get("/health")
def health(): return {"status":"ok","service":"gateway"}

@app.api_route("/api/v1/{remaining:path}",methods=["GET","POST","PUT","DELETE"])
async def gateway(remaining:str,request:Request):
    path="/api/v1/"+remaining
    match=ROUTES.get((request.method,path))
    # Se admiten IDs solo con caracteres de UUID y subrutas concretas.
    pieces=remaining.split("/")
    def valid_id(raw):
        try: return str(UUID(raw))==raw.lower()
        except (ValueError, AttributeError): return False
    if not match and len(pieces)==2 and pieces[0]=="products" and valid_id(pieces[1]):
        if request.method=="GET": match=("inventory","/products/"+pieces[1],"public")
        if request.method in ("PUT","DELETE"): match=("inventory","/products/"+pieces[1],"admin")
    if not match and len(pieces)==2 and pieces[0]=="orders" and valid_id(pieces[1]) and request.method=="GET":
        match=("orders","/orders/"+pieces[1],"client")
    if not match and len(pieces)==3 and pieces[0]=="orders" and valid_id(pieces[1]) and pieces[2]=="receipt" and request.method=="GET":
        match=("orders","/orders/"+pieces[1]+"/receipt","client")
    if not match and len(pieces)==3 and pieces[0]=="orders" and valid_id(pieces[1]) and pieces[2]=="cancel" and request.method=="POST":
        match=("orders","/orders/"+pieces[1]+"/cancel","client")
    if not match and len(pieces)==2 and pieces[0]=="payments" and valid_id(pieces[1]) and request.method=="POST":
        match=("payments","/payments/"+pieces[1],"client")
    if not match and len(pieces)==3 and pieces[0]=="sandbox" and pieces[1]=="confirm" and valid_id(pieces[2]) and request.method=="POST":
        match=("payments","/sandbox/confirm/"+pieces[2],"admin")
    if not match and len(pieces)==4 and pieces[:2]==["cart","purchases"] and valid_id(pieces[2]) and pieces[3] in ("confirm","cancel") and request.method=="POST":
        match=("orders","/cart/purchases/"+pieces[2]+"/"+pieces[3],"admin" if pieces[3]=="confirm" else "client")
    if not match and len(pieces)==4 and pieces[:2]==["cart","purchases"] and valid_id(pieces[2]) and pieces[3]=="payment" and request.method=="GET":
        match=("orders","/cart/purchases/"+pieces[2]+"/payment","client")
    if not match: raise HTTPException(404,"Ruta no permitida")
    service,target,policy=match
    identity=None;token=None
    if policy!="public":
        identity,token=await who(request)
        if policy=="admin" and identity["role"]!="admin": raise HTTPException(403,"No autorizado")
    try: body=await request.json() if request.method in ("POST","PUT") else None
    except ValueError: raise HTTPException(400,"JSON inválido")
    if service=="auth" and target=="/logout":
        return await upstream(service,request.method,target,identity=identity,token=token)
    return await upstream(service,request.method,target,body,identity)
