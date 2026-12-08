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

# Generate a local CA-trusted development certificate using OpenSSL.
import subprocess
tls=root.parent/".tls"
tls.mkdir(mode=0o700,exist_ok=True)
cert=tls/"localhost.crt"
key=tls/"localhost.key"
if not cert.exists() or not key.exists():
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","30","-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost,IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
key.chmod(0o600)
print("Certificado TLS de desarrollo disponible")
