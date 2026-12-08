"""Fault injection and persistence with synthetic data; isolated CI only."""
import os, subprocess, time
from pathlib import Path
from uuid import uuid4
import httpx
root=Path(__file__).resolve().parents[2]/"evaluacion2"
base="http://127.0.0.1:8000/api/v1"
def compose(*args):
    subprocess.run(["docker","compose",*args],cwd=root,check=True)
def call(method,path,token=None,**kwargs):
    return httpx.request(method,base+path,headers={"Authorization":"Bearer "+token} if token else {},timeout=30,**kwargs)
def login(email,password):
    r=call("POST","/auth/login",json={"email":email,"password":password})
    r.raise_for_status()
    return r.json()["access_token"]
def wait_for(check):
    for _ in range(30):
        try:
            if check(): return
        except (httpx.HTTPError,KeyError,ValueError): pass
        time.sleep(1)
    raise AssertionError("Recovery deadline exceeded")
admin=login(os.environ["ADMIN_EMAIL"],os.environ["ADMIN_PASSWORD"])
email=f"recovery-{uuid4().hex}@example.test"
password="SyntheticPassword2026!"
assert call("POST","/auth/register",json={"email":email,"name":"Recovery test","password":password}).status_code==201
user=login(email,password)
p=call("POST","/products",admin,json={"name":"Recovery "+uuid4().hex,"price":2500,"stock":3})
assert p.status_code==201
pid=p.json()["id"]
body={"items":[{"product_id":pid,"quantity":1}],"purchase_key":str(uuid4())}
def stock(): return call("GET","/products/"+pid).json()["stock"]
try:
    compose("stop","payments")
    failed=call("POST","/cart/purchases",user,json=body)
    assert failed.status_code==503,failed.status_code
    assert stock()==2
finally:
    compose("up","-d","--wait","payments")
r=call("POST","/cart/purchases",user,json=body)
assert r.status_code==201,r.status_code
oid=r.json()["id"]
path="/cart/purchases/"+oid
assert stock()==2
try:
    compose("stop","inventory")
    failed=call("POST",path+"/confirm",admin,json={})
    assert failed.status_code==503,failed.status_code
finally:
    compose("up","-d","--wait","inventory")
wait_for(lambda: any(x["id"]==oid and x["status"]=="paid" for x in call("GET","/cart/purchases",user).json()))
assert call("GET",path+"/payment",user).json()["status"]=="paid"
assert stock()==2
print("Payment outage, inventory outage, recovery and no double reservation: OK")
try:
    compose("stop","orders")
    assert call("GET","/orders",user).status_code==503
finally:
    compose("up","-d","--wait","orders")
assert any(x["id"]==oid and x["status"]=="paid" for x in call("GET","/cart/purchases",user).json())
assert stock()==2
print("Orders outage and persistence after restart: OK")
