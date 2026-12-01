"""Concurrent multi-product checkout; two clients compete for one remaining unit."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from test_integration import call
from test_business_flows import account,admin_token

def test_concurrent_cart_no_oversell():
    admin=admin_token()
    clients=[account(),account()]
    r=call("POST","/api/v1/products",admin,json={"name":"Concurrencia "+uuid4().hex,"price":2000,"stock":1})
    assert r.status_code==201,r.text
    pid=r.json()["id"]
    def purchase(token):
        return call("POST","/api/v1/cart/purchases",token,json={"items":[{"product_id":pid,"quantity":1}],"purchase_key":str(uuid4())})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(purchase,clients))
    assert sorted(r.status_code for r in results)==[201,409],[r.text for r in results]
    assert call("GET","/api/v1/products/"+pid).json()["stock"]==0
    winner=next((token,r) for token,r in zip(clients,results) if r.status_code==201)
    token,r=winner
    path="/api/v1/cart/purchases/"+r.json()["id"]+"/cancel"
    assert call("POST",path,token,json={}).status_code==200
    assert call("POST",path,token,json={}).status_code==200
    assert call("GET","/api/v1/products/"+pid).json()["stock"]==1
