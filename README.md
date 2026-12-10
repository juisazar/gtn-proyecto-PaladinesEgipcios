# 🏷️ Paladines Egipcios — Proyecto 09 · Reservas de laboratorios

Ficha del caso y carta de presentación del equipo para la sustentación.

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrantes | Miguel Angel Galvis Torres - 1054858621 · Juan Diego Isaza Ramirez - 1054856771 · Samuel Gomez Giraldo - 1054859384 |
| URL demo | Output `UrlApp` del stack (cambia al recrear; ver `iac/README.md`) |
| Costo | USD 11.39/mes en el escenario por sesiones · USD 0.00 neto con créditos del Learner Lab |
| Despliegue | Un solo `aws cloudformation deploy` con `iac/main.yaml` (ver `iac/README.md`) |
| Stack | `gtn-paladines-egipcios` · `us-east-1` |

> La URL demo sale en el Output `UrlApp` del stack. El stack se destruye al terminar la sesión para no pagar el ALB ni las IPv4; se recrea con un solo comando y la URL cambia.

## 🏗️ Arquitectura

![Arquitectura AWS del proyecto 09](docs/arquitectura.png)

Flujo: usuarios → ALB (2 AZ) → EC2 `t3.micro` con Docker/gunicorn → RDS PostgreSQL 16.16 en subred privada. SNS envía las alertas de última hora y CloudWatch recibe los logs. Sin NAT Gateway para mantener el costo bajo control. El detalle está en [`docs/decisiones.md`](docs/decisiones.md).

## 🔑 Decisiones (resumen — tabla completa en docs/decisiones.md)

| Decisión | Elegimos | Alternativa descartada | Por qué |
|---|---|---|---|
| Cómputo | EC2 `t3.micro` + Docker | ECS Fargate / Lambda | Fargate sube el costo; Lambda no encaja con Flask + PostgreSQL ni con procesos largos |
| Datos | RDS PostgreSQL | DynamoDB / SQLite | Se necesita relacional y la constraint `EXCLUDE` para evitar doble reserva |
| Red | VPC 2 AZ, 4 subredes, sin NAT | NAT Gateway + EC2 privada | El NAT cuesta ~USD 32/mes; se compensa con SG encadenados |
| Concurrencia | `EXCLUDE USING gist` | Chequeo en Python / Redis | El chequeo en la app tiene condición de carrera; Redis añade infraestructura |
| Operación | Encendido por sesiones | 24/7 | USD 11.39/mes vs USD 58.86/mes; se destruye el stack fuera de las sesiones |
| Seguridad | SG encadenados + controles del Lab 06 | Puertos abiertos / IAM amplio | Headers, rate limit, RDS SSL y contenedor hardened (#19) |

## 💰 Costos

- Estimado 24/7: **USD 58.86/mes**.
- Escenario por sesiones: **USD 11.39/mes** (100 h/mes, stack destruido al terminar).
- Costo real observado en el Learner Lab (1–9 dic): **USD 6.9363 bruto**, **USD 0.00 neto** por créditos.
- Detalle: [`docs/costos.md`](docs/costos.md) y [`evidencias/hito-4/entregable-21-costos-reales/`](evidencias/hito-4/entregable-21-costos-reales/).

## 🚀 Cómo levantar

**Local:**

~~~bash
cd app
docker compose up --build
~~~

Abrir `http://localhost:8000/`.

**AWS:**

~~~bash
aws cloudformation deploy \
  --template-file iac/main.yaml \
  --stack-name gtn-paladines-egipcios \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    MiIP=<tu-ip>/32 \
    DBPassword=<clave-12+> \
    AdminEmail=<correo-admin> \
    DBEngineVersion=16.16 \
    RamaGit=main \
    InstalarJenkins=no
~~~

Verificación:

~~~bash
curl http://<alb>/health
curl http://<alb>/ready
~~~

El comando completo, los parámetros y la destrucción están en [`iac/README.md`](iac/README.md).

## 🎬 Demo

Flujo de la sustentación: login → crear reserva → mover → cancelar → intento de solape (`409`) → rate limit (`429`) → alerta SNS. El checklist y las capturas están en [`evidencias/hito-5/entregable-23-demo/`](evidencias/hito-5/entregable-23-demo/); el orden de la presentación está en [`evidencias/hito-5/sustentacion/`](evidencias/hito-5/sustentacion/).

## 📚 Evidencias

- [Interfaz en el ALB](evidencias/hito-2/entregable-15-ui/)
- [Stack AWS y concurrencia](evidencias/hito-3/entregable-14-computo/)
- [Auditoría y controles de seguridad](evidencias/hito-4/entregable-19-fixes/)
- [Costos reales](evidencias/hito-4/entregable-21-costos-reales/)
- [Recreación del stack](evidencias/hito-3/entregable-22-recrear/)
