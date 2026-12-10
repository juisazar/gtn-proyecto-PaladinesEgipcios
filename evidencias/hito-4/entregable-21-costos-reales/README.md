# Entregable 21 — Costo real y optimizaciones

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrante | Samuel Gómez Giraldo |
| Fecha de la estimación | 2026-12-10 |
| Región | US East (N. Virginia) · us-east-1 |
| Calculadora | [AWS Pricing Calculator](https://calculator.aws/#/estimate?id=3eb2f1eb2dde07654a776d0643956744b809cc66) |
| Estado | Estimado listo. **Costo real pendiente de Cost Explorer.** |

## Estimado en AWS Pricing Calculator

Configuración usada: 730 horas/mes, On-Demand, Linux, sin Savings Plans, sin Jenkins y con la configuración optimizada del laboratorio.

| Servicio | Configuración | USD/mes |
|---|---|---:|
| Amazon EC2 | 1 × t3.micro, Linux, On-Demand, 730 h | 7.59 |
| Amazon EBS | 20 GB gp3, 1 volumen, 730 h, sin snapshots | 1.60 |
| Amazon RDS for PostgreSQL | db.t3.micro, Single-AZ, 20 GB gp3 | 15.44 |
| Elastic Load Balancing | 1 ALB, 2 AZ, 1 LCU | 22.27 |
| Amazon VPC | 3 Public IPv4 (2 ALB + 1 EC2) | 10.95 |
| Amazon SNS | 1.000 correos/mes (free tier) | 0.00 |
| Amazon CloudWatch | 1 GB de logs ingeridos/entregados | 1.01 |
| **Total** | | **58.86** |

### Capturas

- [`calculadora-resumen.png`](calculadora-resumen.png): resumen con el total mensual y el total a 12 meses.
- [`calculadora-servicios.png`](calculadora-servicios.png): detalle por servicio.

### Comparación con el estimado inicial

| Concepto | Estimado inicial (2026-12-02) | Calculator (2026-12-10) | Diferencia |
|---|---:|---:|---:|
| ALB + LCU | 22.27 | 22.27 | 0.00 |
| EC2 t3.micro | 7.59 | 7.59 | 0.00 |
| EBS 20 GB gp3 | 1.60 | 1.60 | 0.00 |
| RDS db.t3.micro + 20 GB | 15.44 | 15.44 | 0.00 |
| Public IPv4 (3) | 10.95 | 10.95 | 0.00 |
| SNS | 0.00 | 0.00 | 0.00 |
| CloudWatch Logs | 0.50 | 1.01 | +0.51 |
| **Total** | **58.35** | **58.86** | **+0.51** |

La diferencia es de **USD 0.51/mes** y se explica por el ajuste de CloudWatch Logs en la calculadora. Los demás servicios se mantienen.

## Escenario optimizado para el presupuesto

| Escenario | Supuesto | USD/mes | ¿Cumple ≤ 12? |
|---|---|---:|---|
| 24/7 app sola | 730 h de todos los servicios | 58.86 | No |
| Sesiones app sola | 100 h/mes y stack destruido | ~11.39 | Sí |
| Sesiones con Jenkins | 100 h/mes, t3.small + Jenkins | ~12.43 | No, por poco |

La única forma de cumplir el presupuesto es **destruir el stack fuera de las sesiones**. El ALB no se puede apagar; si solo se apaga la EC2, el ALB y las IPv4 siguen cobrando.

## Costo real: pendiente de Cost Explorer

No se pudo obtener el costo real en esta sesión porque el stack está destruido y no hay credenciales ni AWS CLI en el entorno. Para cerrar el #21:

1. Redesplegar el stack y anotar la ventana UTC de inicio/fin.
2. Esperar ~24 h a que Cost Explorer procese los datos.
3. Activar los tags de asignación de costos: `Curso`, `Equipo`, `Proyecto`, `Ambiente`.
4. En Cost Explorer, filtrar por `Equipo = paladines-egipcios` y `Ambiente = lab`.
5. Agrupar por servicio y exportar CSV.
6. Completar la tabla real en [`docs/costos.md`](../../../docs/costos.md) y guardar el CSV/captura en esta carpeta.

### Tabla para completar

| Servicio | Estimado (USD) | Real (USD) | Diferencia | Causa |
|---|---:|---:|---:|---|
| EC2 | 7.59 | Pendiente | — | — |
| EBS | 1.60 | Pendiente | — | — |
| RDS | 15.44 | Pendiente | — | — |
| ALB | 22.27 | Pendiente | — | — |
| Public IPv4 | 10.95 | Pendiente | — | — |
| SNS | 0.00 | Pendiente | — | — |
| CloudWatch Logs | 1.01 | Pendiente | — | — |
| **Total** | **58.86** | **Pendiente** | — | — |

> En Learner Lab los créditos pueden hacer que el costo neto aparezca en USD 0.00. Documentar “Unblended cost” y “Credits” por separado.

## Optimizaciones aplicadas

1. EC2 `t3.micro` para el día a día; `t3.small` solo si se enciende Jenkins.
2. Sin NAT Gateway.
3. RDS Single-AZ y 20 GB gp3.
4. Sin Multi-AZ, sin Route 53, sin WAF y sin S3.
5. CloudWatch Logs con retención corta y 1 GB/mes.
6. Destruir el stack fuera de las sesiones; conservar solo snapshots cuando se necesiten.
