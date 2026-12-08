# Unidad 3 — Gelato Artesanal
Estado: implementación y protocolo, no certificación de pruebas. Confirmar número oficial del caso e integrantes.
## Inicio
Desde la raíz, con Docker Compose v2, Python y Node 22:
```sh
python evaluacion3/scripts/prepare.py
cd evaluacion2
docker compose up --build -d --wait
# Definir ADMIN_EMAIL y ADMIN_PASSWORD ficticios en el entorno
docker compose exec -T -e ADMIN_EMAIL -e ADMIN_PASSWORD auth python -m services.provision_admin
cd ..
npm --prefix evaluacion3 install
npx --prefix evaluacion3 playwright install chromium
npm --prefix evaluacion3 test
```
Abrir https://localhost:8443/index.php con el certificado local .tls/localhost.crt confiado por el navegador para esta demo (OpenSSL requerido). HTTP localhost:8081 y API 8000 se conservan exclusivamente para regresión local. TLS termina en Nginx; tráfico interno HTTP. No utilizar certificado ni datos de prueba en producción. Para restaurar SOLO datos ficticios: desde evaluacion2, docker compose down -v; repetir inicio y provisión. No usar sobre datos reales.
## Expediente
- [Plan y matriz](plan.md)
- [Registro, incidencias y conclusiones](registro.md)
- [Pruebas navegador](tests/flows.spec.js)
- [Arquitectura](arquitectura.md)
Los resultados de Unidad 2 son históricos. No cuentan como ejecución de Unidad 3. Las pruebas de API existentes siguen disponibles mediante pytest.
