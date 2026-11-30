import os, asyncio, secrets
from tracing import install_trace, operation_id
from pathlib import Path
import httpx
from fastapi import FastAPI, Request, HTTPException
from graphql import build_schema, graphql, parse, OperationType

KEY=__import__("pathlib").Path(os.environ["INTERNAL_SERVICE_KEY_FILE"]).read_text().strip() if os.getenv("INTERNAL_SERVICE_KEY_FILE") else os.environ["INTERNAL_SERVICE_KEY"]
app=FastAPI(title="GraphQL Gateway privado",docs_url=None,redoc_url=None)
install_trace(app,"graphql")
schema=build_schema((Path(__file__).resolve().parent.parent / "docs" / "schema.graphql").read_text(encoding="utf-8"))

async def internal(service,path,uid,role,body=None):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r=await client.request("POST" if body is not None else "GET",f"http://{service}:8000{path}",json=body,headers={"x-internal-key":KEY,"x-user-id":uid,"x-user-role":role,"x-operation-id":operation_id.get()})
            r.raise_for_status()
            return r.json()
    except (httpx.RequestError,httpx.HTTPStatusError):
        raise RuntimeError("Subsistema temporalmente no disponible")

async def resolve_orders(_root,info):
    uid=info.context["uid"]
    role=info.context["role"]
    orders=await internal("orders","/orders",uid,role)
    # Batching: se consulta una vez el catálogo, no una vez por ítem.
    products=await internal("inventory","/products",uid,role)
    lookup={p["id"]:p for p in products}
    return [{**o,"product":lookup.get(o["product_id"])} for o in orders[:50]]
schema.get_type("Query").fields["myOrders"].resolve=resolve_orders


async def resolve_purchases(_root,info):
    # Orders applies ownership before IDs can reach Payments. No caller-supplied IDs.
    uid,role=info.context["uid"],info.context["role"]
    purchases,products=await asyncio.gather(
        internal("orders","/cart/purchases",uid,role),
        internal("inventory","/products",uid,role))
    purchases=purchases[:50]
    payments=await internal("payments","/cart-payment/batch","system","admin", [p["id"] for p in purchases]) if purchases else []
    by_product={p["id"]:p for p in products}
    by_order={p["order_id"]:p for p in payments}
    return [{**p,"payment":by_order.get(p["id"]),"items":[{**line,"product":by_product.get(line["product_id"])} for line in p["items"]]} for p in purchases]

schema.get_type("Query").fields["myPurchases"].resolve=resolve_purchases

def check(node,depth=0,counter=None):
    # Presupuesto global de complejidad: no se reinicia en cada subárbol.
    if counter is None: counter=[0]
    if depth>5: raise HTTPException(400,"Profundidad GraphQL excedida")
    counter[0]+=1
    if counter[0]>40: raise HTTPException(400,"Consulta demasiado compleja")
    for sel in getattr(getattr(node,"selection_set",None),"selections",[]) or []:
        if not hasattr(sel,"name"):
            raise HTTPException(400,"Fragments no permitidos")
        if sel.name.value.startswith("__"):
            raise HTTPException(400,"Introspección deshabilitada")
        check(sel,depth+1,counter)
    return counter[0]

@app.get("/health")
def health(): return {"status":"ok","service":"graphql"}

@app.post("/graphql")
async def endpoint(request:Request):
    if not secrets.compare_digest(request.headers.get("x-internal-key",""),KEY): raise HTTPException(403,"Acceso privado")
    uid=request.headers.get("x-user-id")
    role=request.headers.get("x-user-role")
    if not uid or role not in ("client","admin"): raise HTTPException(401,"Identidad requerida")
    body=await request.json()
    query=body.get("query","")
    if not isinstance(query,str) or len(query)>1800: raise HTTPException(400,"Consulta inválida")
    try: ast=parse(query)
    except Exception: raise HTTPException(400,"Sintaxis GraphQL inválida")
    if len(ast.definitions)!=1: raise HTTPException(400,"Solo una operación por solicitud")
    operation=ast.definitions[0]
    if getattr(operation,"operation",None)!=OperationType.QUERY: raise HTTPException(403,"Solo consultas")
    check(operation)
    roots=[sel.name.value for sel in operation.selection_set.selections if hasattr(sel,"name")]
    if len(roots)!=len(set(roots)): raise HTTPException(400,"Consultas raíz repetidas no permitidas")
    result=await graphql(schema,query,context_value={"uid":uid,"role":role})
    output={"data":result.data}
    if result.errors: output["errors"]=[{"message":"Error al consultar subsistemas"} for _ in result.errors]
    return output
