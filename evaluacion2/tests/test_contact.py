from test_integration import call
from test_business_flows import account, admin_token
from uuid import uuid4

def test_contact_stored_and_private():
    message="Consulta ficticia "+str(uuid4())
    data={"name":"Cliente ficticio","email":"demo@example.test","message":message}
    r=call("POST","/api/v1/contact",json=data)
    assert r.status_code==201 and r.json()["status"]=="stored"
    assert call("POST","/api/v1/contact",json={**data,"email":"not-email"}).status_code==422
    assert call("GET","/api/v1/admin/contact").status_code==401
    assert call("GET","/api/v1/admin/contact",account()).status_code==403
    response=call("GET","/api/v1/admin/contact",admin_token())
    assert response.status_code==200
    assert any(row["id"]==r.json()["id"] and row["message"]==message for row in response.json())
