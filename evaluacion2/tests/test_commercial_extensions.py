"""Regresión de trazabilidad, reintentos y comprobantes. Solo datos ficticios."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4, UUID
from test_integration import call
from test_business_flows import account, admin_token

def test_purchase_retry_receipt_and_sales():
    admin=admin_token()
    user,other=account(),account()
    product=call("POST","/api/v1/products",admin,json={"name":"Gelato "+uuid4().hex,"price":2500,"stock":5,"active":True})
    assert product.status_code==201
    pid=product.json()["id"]
    body={"product_id":pid,"quantity":2,"purchase_key":str(uuid4())}
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda _:call("POST","/api/v1/orders",user,json=body),range(2)))
    assert all(r.status_code==201 for r in responses)
    oid=responses[0].json()["id"]
    assert responses[1].json()["id"]==oid
    assert call("GET","/api/v1/products/"+pid).json()["stock"]==3
    assert call("POST","/api/v1/orders",user,json={**body,"quantity":1}).status_code==409
    assert call("GET","/api/v1/orders/"+oid+"/receipt",user).status_code==409
    assert call("GET","/api/v1/orders/"+oid+"/receipt",other).status_code==403
    assert call("POST","/api/v1/payments/"+oid,user,json={}).status_code==200
    assert call("POST","/api/v1/sandbox/confirm/"+oid,admin,json={}).status_code==200
    receipt=call("GET","/api/v1/orders/"+oid+"/receipt",user)
    assert receipt.status_code==200 and receipt.json()["total_clp"]==5000
    assert "no tributario" in receipt.json()["document_type"]
    assert call("GET","/api/v1/admin/sales",user).status_code==403
    report=call("GET","/api/v1/admin/sales",admin)
    assert report.status_code==200 and report.json()["orders_paid"]>=1 and report.json()["total_clp"]>=5000

def test_operation_id_generated_by_gateway():
    spoof=str(uuid4())
    a=call("GET","/api/v1/products",headers={"X-Operation-ID":spoof})
    b=call("GET","/api/v1/orders")
    assert a.status_code==200 and b.status_code==401
    assert str(UUID(a.headers["X-Operation-ID"]))!=spoof
    assert str(UUID(b.headers["X-Operation-ID"]))!=a.headers["X-Operation-ID"]
