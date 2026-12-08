"""Integration checks: run only on isolated Compose stack."""
import subprocess
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[2]/"evaluacion2"
def compose(*args):
    return subprocess.check_output(["docker","compose",*args],cwd=root,text=True)
# Do not print or export secrets.
code="""from pathlib import Path
import httpx
keys={p.name:p.read_text().strip() for p in Path('/run/secrets').glob('key_*')}
assert len(keys)==7 and len(set(keys.values()))==7
url='http://inventory:8000/products'
for key in ('invalid',keys['key_auth']):
    assert httpx.get(url,headers={'x-internal-key':key}).status_code==403
assert httpx.get(url,headers={'x-internal-key':keys['key_inventory']}).status_code==200
print('Distinct keys and wrong-destination rejection: OK')"""
print(compose("exec","-T","gateway","python","-c",code).strip())
cert=root/".tls"/"localhost.crt"
import ssl
ctx=ssl.create_default_context(cafile=str(cert))
with httpx.Client(verify=ctx,timeout=15) as client:
    page=client.get("https://localhost:8443/index.php")
    assert page.status_code==200 and "Gelato" in page.text
    r=client.get("https://localhost:8443/api/v1/products")
    assert r.status_code==200 and isinstance(r.json(),list)
    assert client.get("https://localhost:8443/api/v1/orders").status_code==401
print("TLS certificate verified; frontend, API and authorization: OK")
