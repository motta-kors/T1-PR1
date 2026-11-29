from pathlib import Path
import secrets
root=Path(__file__).resolve().parents[2]/"evaluacion2"
secret=root/".internal-key"
if not secret.exists():
    secret.write_text(secrets.token_hex(32))
    secret.chmod(0o600)
print("Archivo local de secreto preparado (valor no mostrado)")
