# Costos (FinOps)

*Proyecto:* 09 — Reservas de laboratorios
*Región:* us-east-1 (N. Virginia)
*Fecha de estimación:* 2026-12-02
*Fuente:* AWS Pricing Calculator y precios públicos de AWS
*Tipo de precio:* On-Demand, Linux, sin descuentos
*Supuestos:* 730 horas/mes; tráfico de laboratorio; 1 LCU promedio en el ALB; 1.000 correos SNS/mes; 1 GB de logs/mes.

## Estimado mensual

| Concepto | Configuración | Estimado (USD/mes) | Real (USD/mes) | Diferencia y causa |
|---|---|---:|---:|---|
| Application Load Balancer | Internet-facing, HTTP, 2 AZ | 16.43 | Pendiente | — |
| ALB Capacity Units | 1 LCU promedio | 5.84 | Pendiente | — |
| EC2 | t3.micro, Linux, On-Demand | 7.59 | Pendiente | — |
| EBS | gp3, 20 GB | 1.60 | Pendiente | — |
| RDS PostgreSQL | db.t3.micro, Single-AZ | 13.14 | Pendiente | — |
| RDS storage | gp3, 20 GB | 2.30 | Pendiente | — |
| Public IPv4 | 2 del ALB + 1 de la EC2 | 10.95 | Pendiente | — |
| SNS | 1.000 correos/mes | 0.00 | Pendiente | — |
| CloudWatch Logs | 1 GB de ingesta/mes | 0.50 | Pendiente | — |
| *Total* | | *58.35* | Pendiente | Se actualiza con Cost Explorer |

## Comparación con el presupuesto

| Escenario | Supuesto | USD/mes | ¿Cumple ≤ 12? |
|---|---|---:|---|
| A. 24/7, precio de lista | 730 h de todos los servicios | 58.35 | No |
| B. 24/7 con free tier clásico | EC2, EBS y RDS cubiertos por free tier | 33.72 | No |
| C. Encendido por sesiones | 100 h/mes; el resto se apaga o se destruye | 11.39 | Sí |

> El free tier clásico aplica solo a cuentas creadas antes del 15 de julio de 2025. Las cuentas nuevas reciben créditos; verificar en la consola.

## Optimizaciones aplicadas

1. Sin NAT Gateway: EC2 en subred pública con SG restringido y RDS en subred privada.
2. RDS Single-AZ y almacenamiento gp3 de 20 GB.
3. Sin Multi-AZ, sin Route 53 y sin Secrets Manager.
4. Apagar o destruir el stack fuera de las sesiones de trabajo; conservar solo snapshots.
5. CloudWatch con retención corta y 1 GB/mes.

## Notas

- Los valores son precios de lista. La captura oficial de AWS Pricing Calculator está en evidencias/labs/lab01/estimacion.png.
- RDS detenido se reinicia automáticamente después de 7 días; para pausas largas, tomar snapshot y eliminar la instancia.
- El ALB no se puede detener; para dejar de pagarlo hay que eliminar el stack.
- La estimación no incluye Jenkins. Si va en una EC2 aparte, sumar aproximadamente USD 7.59/mes más disco.
- La transferencia de salida estimada es menor a 1 GB/mes; no alcanza a USD 0.10.