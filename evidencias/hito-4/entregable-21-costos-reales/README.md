# Entregable 21 — Costo real y optimizaciones

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrante | Samuel Gómez Giraldo |
| Fecha de la estimación | 2026-12-10 |
| Región | US East (N. Virginia) · us-east-1 |
| Calculadora | [AWS Pricing Calculator](https://calculator.aws/#/estimate?id=3eb2f1eb2dde07654a776d0643956744b809cc66) |
| Estado | Estimado listo. **Costo real consultado; créditos del Learner Lab cubren el 100%.** |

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

## Costo real observado (Cost Explorer)

Consulta: **2026-12-10**, cuenta `343467885057`, región `us-east-1`.

### Limitación del Learner Lab

- `ListCostAllocationTags` devuelve `AccessDeniedException`.
- El filtro por `Equipo = paladines-egipcios` devuelve 0.00.
- El análisis se hace a nivel de cuenta; en este laboratorio la cuenta se usa para el proyecto.

### Método

`GetCostAndUsage` con `RECORD_TYPE=Usage` para el costo bruto y
`RECORD_TYPE=Credit` para los créditos. Sin ese filtro, el neto por servicio
queda en ~0.

### Costo bruto por día

| Fecha | Total USD | Detalle |
|---|---:|---|
| 2026-12-01 | 0.295484 | EC2 - Other + VPC |
| 2026-12-05 | 1.509126 | EC2, RDS, VPC, EBS |
| 2026-12-06 | 1.461135 | EC2, VPC, EBS, RDS |
| 2026-12-07 | 0.941722 | VPC, EBS, EC2 |
| 2026-12-08 | 0.807742 | VPC, CloudWatch, EBS |
| 2026-12-09 | 1.034603 | VPC, EC2, CloudWatch, EBS |
| 2026-12-10 | Sin procesar | Stack actual creado a las 08:20 UTC |

Los días 2–4 son iguales al 1 (consumo base de la cuenta). El detalle completo y los totales por servicio están en `cost-explorer-real.txt` y en `docs/costos.md`. El resumen diario también está en `cost-explorer-real.csv`.

### Comparación

| Concepto | Estimado USD/mes | Real observado | Causa |
|---|---:|---|---|
| ALB | 22.27 | Sin datos | No procesado; el ALB se verificó el 10 dic |
| EC2 | 7.59 | 0.2545 el 9 dic (×30 = 7.64) | Coincide |
| EBS | 1.60 | 0.0783 el 9 dic (×30 = 2.35) | ~29 GB usados |
| RDS | 15.44 | 0.4450 en 2 días | Parcial |
| VPC / IPv4 | 10.95 | 0.4515/día activo (×30 = 13.55) | IPv4 idle |
| SNS | 0.00 | Sin datos | No procesado |
| CloudWatch | 1.01 | 0.1656 el 9 dic (×30 = 4.97) | Dashboards |
| **Total** | **58.86** | **6.9363 bruto; 0.00 neto** | Créditos del Learner Lab |

> El ALB y SNS del stack actual se crearon el 10 dic; Cost Explorer los procesará a partir del 11 dic. Para el dato exacto, repetir la consulta y actualizar la tabla.

### Hallazgos

- IPv4 idle: 0.3600 USD el 9 dic (35%).
- Dashboard de CloudWatch: 0.1613 USD el 9 dic (16%).
- Mezcla de `t2.micro`, `t3.micro` y `t3.small` el mismo día.
- El neto es 0 por los créditos, pero el uso bruto es real.

## Optimizaciones aplicadas

1. EC2 `t3.micro` para el día a día; `t3.small` solo si se enciende Jenkins.
2. Sin NAT Gateway.
3. RDS Single-AZ y 20 GB gp3.
4. Sin Multi-AZ, sin Route 53, sin WAF y sin S3.
5. CloudWatch Logs con retención corta y 1 GB/mes.
6. Destruir el stack fuera de las sesiones; conservar solo snapshots cuando se necesiten.
