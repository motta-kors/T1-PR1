from pathlib import Path
import secrets
root=Path(__file__).resolve().parents[2]/"evaluacion2"/".internal-keys"
root.mkdir(mode=0o700, exist_ok=True)
for name in ["auth","clients","inventory","orders","payments","graphql","analytics"]:
    path=root/name
    if not path.exists():
        with path.open("x") as stream:
            path.chmod(0o600)
            stream.write(secrets.token_hex(32))
print("Secretos independientes preparados (valores no mostrados)")
