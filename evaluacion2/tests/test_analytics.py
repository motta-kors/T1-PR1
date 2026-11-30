from test_integration import call
from test_business_flows import account,admin_token
from uuid import uuid4

def test_private_analytics_real_sales():
    admin,client=admin_token(),account()
    path="/api/v1/admin/analytics"
    assert call("GET",path).status_code==401
    assert call("GET",path,client).status_code==403
    assert call("GET","/api/v1/analytics/orders",admin).status_code==404
    before=call("GET",path,admin)
    assert before.status_code==200,before.text
    before=before.json()
    p=call("POST","/api/v1/products",admin,json={"name":"Analytics "+uuid4().hex,"price":1234,"stock":4}).json()
    purchase=call("POST","/api/v1/cart/purchases",client,json={"items":[{"product_id":p["id"],"quantity":2}],"purchase_key":str(uuid4())})
    assert purchase.status_code==201,purchase.text
    oid=purchase.json()["id"]
    pending=call("GET",path,admin).json()
    assert pending["sales_clp"]==before["sales_clp"]
    assert call("POST","/api/v1/cart/purchases/"+oid+"/confirm",admin,json={}).status_code==200
    after=call("GET",path,admin)
    assert after.status_code==200,after.text
    a=after.json()
    assert a["sales_clp"]==before["sales_clp"]+2468
    assert a["paid"]==before["paid"]+1
    assert a["units_sold"]==before["units_sold"]+2
    assert a["average_ticket_clp"]==a["sales_clp"]//a["paid"]
    assert a["inventory"]["low_count"]==before["inventory"]["low_count"]+1
    assert a["mode"]=="sandbox"
