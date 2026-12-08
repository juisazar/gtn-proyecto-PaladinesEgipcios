# Entregable 17 — Despliegue automático con Jenkins (Lab 04)

- Jenkins instalado en la EC2 del proyecto por el UserData (`InstalarJenkins = si`, t3.small), puerto 8080 abierto solo para MiIP.
- Job `gtn-despliegue`: *Pipeline script from SCM* con el `Jenkinsfile` del repo.
- Etapas: validar IaC (cfn-lint) → construir imagen → actualizar esquema en RDS → desplegar → verificar puerto 80.
- Disparo: *polling* cada ~2 min. No se usa webhook porque abrir el 8080 a GitHub ampliaría la superficie de ataque.

| | Antes (manual) | Después (automático) |
|---|---|---|
| Disparo | Build Now (#1) | `git push` (#2, "Started by an SCM change") |
| Versión en `/health` | 1.0 | 1.1 |
| Resultado | SUCCESS, puerto 80 OK | SUCCESS, puerto 80 OK |

![job](e17-job-config.png)
![manual: inicio](e17-build1-manual1.png) ![manual: fin](e17-build1-manual2.png) ![antes](e17-version-antes.png)
![automático: inicio](e17-build2-automatico1.png) ![automático: fin](e17-build2-automatico2.png) ![después](e17-version-despues.png)
![historial](e17-historial.png)