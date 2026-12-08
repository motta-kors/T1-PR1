"""Private read-only commercial analytics, computed from persistent service data."""
import asyncio, json, os, secrets
from collections import Counter
from pathlib import Path
import httpx
from fastapi import FastAPI, Header, HTTPException
from tracing import install_trace, operation_id

from internal_security import outbound_key, inbound_key
KEY = inbound_key("analytics")
app=FastAPI(title="Analytics privado",docs_url=None,redoc_url=None,openapi_url=None)
install_trace(app,"analytics")

@app.get("/health")
def health(): return {"status":"ok","service":"analytics"}

async def fetch(client,service,path,uid):
    response=await client.get(f"http://{service}:8000{path}",headers={"x-internal-key":outbound_key(service),"x-user-id":uid,"x-user-role":"admin","x-operation-id":operation_id.get()})
    response.raise_for_status()
    return response.json()

@app.get("/dashboard")
async def dashboard(x_internal_key:str=Header(default=""),x_user_id:str=Header(default=""),x_user_role:str=Header(default="")):
    if not secrets.compare_digest(x_internal_key,KEY) or not x_user_id or x_user_role!="admin":
        raise HTTPException(403,"Administrador requerido")
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            orders,payments,inventory,catalog=await asyncio.gather(
                fetch(client,"orders","/analytics/orders",x_user_id),
                fetch(client,"payments","/analytics/payments",x_user_id),
                fetch(client,"inventory","/analytics/inventory",x_user_id),
                fetch(client,"inventory","/products",x_user_id))
    except (httpx.HTTPError,ValueError):
        raise HTTPException(503,"Indicadores temporalmente no disponibles")
    paid={p["order_id"]:p["amount"] for p in payments["paid"]}
    names={p["id"]:p["name"] for p in catalog}
    units=Counter()
    labels={}
    revenue=discount=confirmed=0
    unmatched=0
    for order in orders["singles"]+orders["carts"]:
        if paid.get(order["id"])!=order["total"]:
            unmatched+=1
            continue
        confirmed+=1
        revenue+=order["total"]
        discount+=order.get("discount",0)
        for item in order.get("items",[order]):
            pid=item["product_id"]
            units[pid]+=item["quantity"]
            labels[pid]=names.get(pid,item.get("name","Producto "+pid[:8]))
    counts=orders["counts"]
    return {"sales_clp":revenue,"orders":sum(counts.values()),"paid":confirmed,
            "pending":sum(counts.get(k,0) for k in ("pending","creating","confirming","cancelling")),
            "cancelled":counts.get("cancelled",0),"discount_clp":discount,
            "average_ticket_clp":revenue//confirmed if confirmed else 0,
            "units_sold":sum(units.values()),"unmatched_paid_orders":unmatched,
            "top_products":[{"product_id":pid,"name":labels[pid],"units":n} for pid,n in units.most_common(5)],
            "inventory":inventory,"mode":"sandbox","period":"all_time"}
