from test_business_flows import account, admin_token
from test_integration import call
from uuid import UUID

def test_receipt_report_trace():
    admin, owner, outsider = admin_token(), account(), account()
    before = call("GET","/api/v1/reports/sales",admin).json()
    assert call("GET","/api/v1/reports/sales",owner).status_code==403
    p=call("POST","/api/v1/products",admin,json={"name":"Gelato comprobante","price":3500,"stock":3}).json()
    r=call("POST","/api/v1/orders",owner,json={"product_id":p["id"],"quantity":2})
    assert r.status_code==201
    assert str(UUID(r.headers["X-Operation-ID"]))==r.headers["X-Operation-ID"]
    oid=r.json()["id"]
    path="/api/v1/orders/"+oid+"/receipt"
    assert call("GET",path,owner).status_code==409
    assert call("GET",path,outsider).status_code==403
    assert call("POST","/api/v1/payments/"+oid,owner,json={}).status_code==200
    assert call("POST","/api/v1/sandbox/confirm/"+oid,admin,json={}).status_code==200
    receipt=call("GET",path,owner)
    assert receipt.status_code==200 and receipt.json()["total_clp"]==7000
    assert "no tributario" in receipt.json()["notice"]
    assert call("GET",path,outsider).status_code==403
    report=call("GET","/api/v1/reports/sales",admin).json()
    assert report["sales_clp"]==before["sales_clp"]+7000
    assert report["paid"]==before["paid"]+1
    assert call("DELETE","/api/v1/products/"+p["id"],admin).status_code==200

def test_invalid_session_and_spoofed_role():
    assert call("GET","/api/v1/reports/sales",headers={"x-user-role":"admin","x-user-id":"fake"}).status_code==401
    assert call("GET","/api/v1/me","invalid-token").status_code==401
