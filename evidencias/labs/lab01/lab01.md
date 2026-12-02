# Lab 01 — Consola AWS y calculadora de costos

*Integrante:* Samuel Gómez Giraldo
*Proyecto:* 09 — Reservas de laboratorios
*Fecha:* 2026-12-02
*Región:* us-east-1 (N. Virginia)
*Presupuesto objetivo:* USD 12/mes

## 1. Objetivo

Identificar los servicios que necesita el proyecto y estimar su costo mensual antes de desplegar la arquitectura en AWS.

## 2. Servicios identificados

| Servicio | Configuración | USD/mes |
|---|---|---:|
| Application Load Balancer | Internet-facing, 2 AZ, 1 LCU | 22.27 |
| EC2 | t3.micro, Linux, 20 GB gp3 | 9.19 |
| RDS PostgreSQL | db.t3.micro, 20 GB gp3, Single-AZ | 15.44 |
| Public IPv4 | 3 direcciones | 10.95 |
| SNS | 1.000 correos/mes | 0.00 |
| CloudWatch Logs | 1 GB/mes | 0.50 |
| *Total* | | *58.35* |

## 4. Comparación con el presupuesto

| Escenario | USD/mes | ¿Cumple ≤ 12? |
|---|---:|---|
| A. Todo encendido 24/7 | 58.35 | No |
| B. 24/7 con free tier clásico | 33.72 | No |
| C. Encendido 100 h/mes | 11.39 | Sí |

## 5. Conclusión

El stack encendido 24/7 a precio de lista cuesta aproximadamente USD 58/mes, por encima del presupuesto de USD 12. Incluso con free tier clásico queda en aproximadamente USD 34/mes, porque el ALB y las IPv4 públicas no están cubiertos.

La opción que sí cumple el presupuesto es encender el stack solo durante las sesiones de trabajo: aproximadamente 100 horas al mes, con un costo estimado de USD 11.39/mes. Por eso se recomienda desplegar para las demos y destruir el stack al terminar, conservando snapshots de la base de datos.