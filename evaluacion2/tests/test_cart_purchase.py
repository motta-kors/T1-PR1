from test_integration import call
from test_business_flows import account,admin_token
from uuid import uuid4

def test_atomic_cart_discount_personalization():
    admin,client,other=admin_token(),account(),account()
    def product(name,price,stock):
        r=call("POST","/api/v1/products",admin,json={"name":name,"price":price,"stock":stock})
        assert r.status_code==201,r.text
        return r.json()["id"]
    a=product("Pote mediano 500 ml",6000,3)
    b=product("Paleta de prueba",4000,2)
    code="TEST"+uuid4().hex[:10]
    promo={"code":code,"percent":10,"min_total":10000,"active":True}
    assert call("POST","/api/v1/admin/promotions",client,json=promo).status_code==403
    assert call("POST","/api/v1/admin/promotions",admin,json=promo).status_code==200
    def stock(pid): return call("GET","/api/v1/products/"+pid).json()["stock"]
    key=str(uuid4())
    items=[{"product_id":a,"quantity":1,"flavors":["Pistacho","Chocolate"]},{"product_id":b,"quantity":1}]
    data={"items":items,"coupon":code,"purchase_key":key}
    invalid={"items":[{**items[0],"flavors":["Inventado"]},items[1]],"coupon":code}
    assert call("POST","/api/v1/cart/quote",json=invalid).status_code==422
    bad={**data,"items":[items[0],{**items[1],"quantity":3}]}
    assert call("POST","/api/v1/cart/purchases",client,json=bad).status_code==409
    assert (stock(a),stock(b))==(3,2)
    assert call("GET","/api/v1/cart/purchases",client).json()==[]
    quote=call("POST","/api/v1/cart/quote",json={"items":items,"coupon":code})
    assert quote.status_code==200,quote.text
    assert quote.json()["total"]==9000
    assert call("POST","/api/v1/cart/purchases",json=data).status_code==401
    r=call("POST","/api/v1/cart/purchases",client,json=data)
    assert r.status_code==201,r.text
    purchase=r.json();oid=purchase["id"]
    payment=call("GET","/api/v1/cart/purchases/"+oid+"/payment",client)
    assert payment.status_code==200,payment.text
    assert payment.json()["id"]==purchase["payment_id"] and payment.json()["amount"]==9000 and payment.json()["status"]=="pending"
    assert call("GET","/api/v1/cart/purchases/"+oid+"/payment",other).status_code==403
    assert purchase["total"]==9000 and purchase["discount"]==1000
    assert purchase["items"][0]["flavors"]==["Pistacho","Chocolate"]
    assert (stock(a),stock(b))==(2,1)
    assert call("POST","/api/v1/cart/purchases",client,json=data).json()["id"]==oid
    assert (stock(a),stock(b))==(2,1)
    assert call("GET","/api/v1/cart/purchases",other).json()==[]
    path="/api/v1/cart/purchases/"+oid
    assert call("POST",path+"/cancel",other,json={}).status_code==403
    assert call("POST",path+"/confirm",client,json={}).status_code==403
    assert call("POST",path+"/confirm",admin,json={}).json()["status"]=="paid"
    assert call("GET",path+"/payment",client).json()["status"]=="paid"
    assert call("POST",path+"/confirm",admin,json={}).json()["status"]=="paid"
    assert call("POST",path+"/cancel",client,json={}).status_code==409
    second=call("POST","/api/v1/cart/purchases",client,json={**data,"purchase_key":str(uuid4())})
    assert second.status_code==201,second.text
    cancel="/api/v1/cart/purchases/"+second.json()["id"]+"/cancel"
    assert call("POST",cancel,client,json={}).json()["status"]=="cancelled"
    assert call("POST",cancel,client,json={}).json()["status"]=="cancelled"
    assert (stock(a),stock(b))==(2,1)

    assert call("GET",cancel.rsplit("/",1)[0]+"/payment",client).json()["status"]=="cancelled"

    query={"query":"query { myPurchases { id total status items { name quantity flavors unit_price product { id stock } } payment { id amount status } } }"}
    response=call("POST","/api/v1/graphql",client,json=query)
    assert response.status_code==200,response.text
    assert not response.json().get("errors"),response.text
    purchases={p["id"]:p for p in response.json()["data"]["myPurchases"]}
    assert purchases[oid]["payment"]["status"]=="paid"
    assert purchases[oid]["payment"]["amount"]==9000
    assert purchases[oid]["items"][0]["product"]["id"]==a
    assert purchases[oid]["items"][0]["product"]["stock"]==2
    assert purchases[second.json()["id"]]["payment"]["status"]=="cancelled"
    assert call("POST","/api/v1/graphql",other,json=query).json()["data"]["myPurchases"]==[]
    assert call("POST","/api/v1/graphql",json=query).status_code==401
    assert call("POST","/api/v1/graphql",client,json={"query":"{ a:myPurchases { id } b:myPurchases { id } }"}).status_code==400
    assert call("POST","/api/v1/cart-payment/batch",admin,json=[oid]).status_code==404
