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
Abrir http://localhost:8081/index.php. Para restaurar SOLO datos ficticios: desde evaluacion2, docker compose down -v; repetir inicio y provisión. No usar sobre datos reales.
## Expediente
- [Plan y matriz](plan.md)
- [Registro, incidencias y conclusiones](registro.md)
- [Pruebas navegador](tests/flows.spec.js)
- [Arquitectura](arquitectura.md)
Los resultados de Unidad 2 son históricos. No cuentan como ejecución de Unidad 3. Las pruebas de API existentes siguen disponibles mediante pytest.
