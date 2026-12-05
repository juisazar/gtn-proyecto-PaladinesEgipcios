# 🏷️ PALADINES EGIPCIO — Proyecto Reserva de Laboratorios

> **Ficha del caso** — reemplaza este archivo: es la carta de presentación de tu equipo y lo primero que verá el panel en la sustentación.

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrantes | Miguel Angel Galvis Torres - 1054 : Juan Diego Isaza Ramirez - 1054856771 : Samuel Gomez Giraldo -  1054859384 |
| URL demo | https://... |
| Costo mensual real | USD ≤ 12 |
| Despliegue | `aws cloudformation deploy --template-file iac/main.yaml --stack-name gtn-[equipo] --capabilities CAPABILITY_NAMED_IAM` |

## 🏗️ Arquitectura
![Arquitectura AWS del proyecto 09](docs/arquitectura.png)

Flujo: usuarios → ALB (2 AZ) → EC2 `t3.micro` con Docker/gunicorn → RDS PostgreSQL en subred privada. SNS envía las alertas de última hora y CloudWatch recibe los logs. Sin NAT Gateway para mantener el costo ≤ USD 12/mes. El detalle y los riesgos están en [`docs/decisiones.md`](docs/decisiones.md).

## 🔑 Decisiones (resumen — la tabla completa en docs/decisiones.md)
| Decisión | Elegimos | Alternativa descartada | Por qué |
|---|---|---|---|
| Cómputo | EC2 `t3.micro` + Docker | ECS Fargate / Lambda | Fargate sube el costo; Lambda no encaja con Flask + PostgreSQL ni con procesos largos |
| Datos | RDS PostgreSQL | DynamoDB / SQLite | Se necesita relacional y la constraint `EXCLUDE` para evitar doble reserva |
| Red | VPC 2 AZ, 4 subredes, sin NAT | NAT Gateway + EC2 privada | El NAT cuesta ~USD 32/mes; se compensa con SG encadenados |
| Concurrencia | `EXCLUDE USING gist` | Chequeo en Python / Redis | El chequeo en la app tiene condición de carrera; Redis añade infraestructura |
| Operación | Encendido por sesiones | 24/7 | USD 11.39 vs 58.35; se destruye el stack fuera de las sesiones |

## 💰 Costos
Ver `docs/costos.md` — estimado vs real y optimizaciones aplicadas.

## 🚀 Cómo levantar
1. `cd app && docker compose up --build` → local
2. `aws cloudformation deploy ...` → AWS (ver `iac/README.md`)
