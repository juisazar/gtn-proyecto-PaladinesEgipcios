# Costos (FinOps)

*Proyecto:* 09 — Reservas de laboratorios
*Región:* us-east-1 (N. Virginia)
*Tipo de precio:* On-Demand, Linux, sin Savings Plans
*Supuestos:* 730 horas/mes; 1 LCU promedio en el ALB; 1.000 correos SNS/mes; 1 GB de logs/mes.
*Última actualización:* 2026-12-10

## 1. Estimado con AWS Pricing Calculator

[Ver estimado en AWS Pricing Calculator](https://calculator.aws/#/estimate?id=3eb2f1eb2dde07654a776d0643956744b809cc66)

Configuración: EC2 `t3.micro` sin Jenkins, EBS gp3 de 20 GB, RDS PostgreSQL `db.t3.micro` Single-AZ con 20 GB gp3, 1 ALB en 2 AZ, 3 IPv4 públicas, SNS para 1.000 correos y CloudWatch Logs de 1 GB. Sin NAT Gateway, sin WAF, sin Route 53, sin S3 y sin Multi-AZ.

| Concepto | Configuración | Estimado (USD/mes) |
|---|---|---:|
| Application Load Balancer | 1 ALB, internet-facing, 2 AZ, 1 LCU | 22.27 |
| EC2 | t3.micro, Linux, On-Demand, 730 h | 7.59 |
| EBS | gp3, 20 GB, 1 volumen, 730 h | 1.60 |
| RDS PostgreSQL | db.t3.micro, Single-AZ, 20 GB gp3 | 15.44 |
| Public IPv4 | 2 del ALB + 1 de la EC2 | 10.95 |
| SNS | 1.000 correos/mes | 0.00 |
| CloudWatch Logs | 1 GB de ingesta/entrega | 1.01 |
| **Total** | | **58.86** |

> El total a 12 meses que muestra la calculadora es **USD 706.32**.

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

La diferencia de **USD 0.51/mes** corresponde al ajuste de CloudWatch Logs en la calculadora; los demás servicios se mantienen.

## 2. Costo real observado (Cost Explorer, Learner Lab)

Consulta: **2026-12-10**, cuenta `343467885057`, región `us-east-1`.

### Limitación de etiquetas

`ListCostAllocationTags` responde `AccessDenied` y el filtro por
`Equipo = paladines-egipcios` devuelve **0.00** en todos los días. La cuenta
vinculada del Learner Lab no permite usar etiquetas de asignación de costos,
así que el análisis se hace a nivel de cuenta. En este laboratorio la cuenta
se usa para el proyecto, por lo que el total es una aproximación razonable
del costo del stack.

### Método

`GetCostAndUsage` con `Granularidad=DAILY` y `Métrica=UnblendedCost`.
Para ver el costo bruto se filtra `RECORD_TYPE=Usage`; para los créditos,
`RECORD_TYPE=Credit`. Sin ese filtro, Cost Explorer netea uso y crédito y el
desglose por servicio queda en ~0.

### Costo bruto por día

| Fecha | Total USD | Detalle por servicio |
|---|---:|---|
| 2026-12-01 | 0.295484 | EC2 - Other 0.175484; Amazon VPC 0.120000 |
| 2026-12-02 | 0.295484 | EC2 - Other 0.175484; Amazon VPC 0.120000 |
| 2026-12-03 | 0.295484 | EC2 - Other 0.175484; Amazon VPC 0.120000 |
| 2026-12-04 | 0.295484 | EC2 - Other 0.175484; Amazon VPC 0.120000 |
| 2026-12-05 | 1.509126 | EC2 - Compute 0.613459; RDS 0.359696; EC2 - Other 0.280892; VPC 0.254683; CloudWatch 0.000360 |
| 2026-12-06 | 1.461135 | EC2 - Compute 0.638463; VPC 0.523138; EC2 - Other 0.213585; RDS 0.085332; CloudWatch 0.000600 |
| 2026-12-07 | 0.941722 | VPC 0.539451; EC2 - Other 0.210180; EC2 - Compute 0.187679; CloudWatch 0.004407 |
| 2026-12-08 | 0.807742 | VPC 0.480000; CloudWatch 0.193548; EC2 - Other 0.134194 |
| 2026-12-09 | 1.034603 | VPC 0.460444; EC2 - Compute 0.254501; CloudWatch 0.165629; EC2 - Other 0.154024 |
| 2026-12-10 | Sin procesar | El stack actual se creó a las 08:20 UTC; Cost Explorer aún no procesa el día |

> El detalle omite cargos menores (< 0.0001 USD) de CloudWatch Events y S3;
> el total de cada fila es el valor exacto de la API.

Los días 1–4 solo tienen consumo base de la cuenta (EC2 - Other + VPC,
0.2955 USD/día); el consumo de la app aparece del 5 al 9 de diciembre.

### Total por servicio (1–9 dic)

| Servicio | USD |
|---|---:|
| Amazon Virtual Private Cloud | 2.737717 |
| EC2 - Other (EBS y otros) | 1.694809 |
| Amazon Elastic Compute Cloud - Compute | 1.694101 |
| Amazon Relational Database Service | 0.445028 |
| AmazonCloudWatch | 0.364545 |
| CloudWatch Events | 0.000042 |
| Amazon Simple Storage Service | 0.000022 |
| **Total bruto** | **6.936263** |

### Créditos

| Concepto | USD |
|---|---:|
| Uso bruto 1–9 dic | 6.936263 |
| Créditos del Learner Lab | -6.936263 |
| **Neto pagado** | **0.00** |

### Comparación con el estimado

| Concepto | Estimado USD/mes | Real observado | Diferencia y causa |
|---|---:|---|---|
| Application Load Balancer | 22.27 | Sin datos | El ALB se verificó el 10 dic; Cost Explorer no ha procesado ese día |
| EC2 | 7.59 | 0.2545 el 9 dic (×30 = 7.64) | Coincide con el estimado en un día completo |
| EBS | 1.60 | 0.0783 el 9 dic (×30 = 2.35) | Superior: el uso equivale a ~29 GB, no a 20 GB |
| RDS PostgreSQL | 15.44 | 0.4450 en 2 días | Parcial: la instancia no facturó todos los días |
| Public IPv4 / VPC | 10.95 | 0.4515/día en días activos (×30 = 13.55) | Superior por direcciones IPv4 idle |
| SNS | 0.00 | Sin datos | No procesado |
| CloudWatch Logs | 1.01 | 0.1656 el 9 dic (×30 = 4.97) | Superior por dashboards de CloudWatch |
| **Total** | **58.86** | **6.9363 bruto; 0.00 neto** | Los créditos cubren el 100% del uso |

> El total real de 6.9363 USD corresponde a 9 días y no es comparable
> directamente con el estimado mensual. El día 9, con la app activa, el costo
> bruto fue 1.0346 USD; si se suma el ALB estimado (0.7423 USD/día), el total
> sería 1.7769 USD/día, un 9.4% por debajo del estimado diario de 1.962 USD.
> La diferencia se explica porque RDS no estaba facturando ese día.

> El ALB y SNS del stack actual se crearon el 10 dic; Cost Explorer los
> procesará a partir del 11 dic. Para el dato exacto, repetir la consulta y
> actualizar la tabla.

### Hallazgos de optimización

- **IPv4 idle:** 0.3600 USD el 9 dic (35% del día). Liberar Elastic IPs no asociadas.
- **Dashboard de CloudWatch:** 0.1613 USD el 9 dic (16% del día). Eliminar dashboards que no se usen.
- **Tipos de instancia mezclados:** el 9 dic aparecen `t2.micro`, `t3.micro` y `t3.small`; consolidar en un solo tipo.
- **Créditos del Learner Lab:** el neto es 0, pero el uso bruto es real; el control debe hacerse sobre el uso, no sobre el neto.

La evidencia completa de la consulta está en
`evidencias/hito-4/entregable-21-costos-reales/cost-explorer-real.txt`.

## 3. Comparación con el presupuesto

| Escenario | Supuesto | USD/mes | ¿Cumple ≤ 12? |
|---|---|---:|---|
| A. 24/7, app sola | 730 h de todos los servicios | 58.86 | No |
| B. 24/7 con free tier clásico | EC2, EBS y RDS cubiertos por free tier | 33.72 | No |
| C. Encendido por sesiones, app sola | 100 h/mes y stack destruido | ~11.39 | Sí |
| D. Encendido por sesiones con Jenkins | 100 h/mes, t3.small + Jenkins | ~12.43 | No, por poco |

> El free tier clásico aplica solo a cuentas creadas antes del 15 de julio de 2025. Las cuentas nuevas reciben créditos; verificar en la consola.

## 4. Optimizaciones aplicadas

1. **EC2 `t3.micro`** para el día a día; `t3.small` solo si se enciende Jenkins.
2. **Sin NAT Gateway**: EC2 en subred pública con SG restringido y RDS en subred privada.
3. **RDS Single-AZ** y almacenamiento gp3 de 20 GB.
4. **Sin Multi-AZ, sin Route 53, sin WAF, sin S3 y sin Secrets Manager.**
5. **CloudWatch Logs** con retención corta y 1 GB/mes.
6. **Apagar o destruir el stack** fuera de las sesiones de trabajo; conservar solo snapshots cuando se necesiten.
7. **Jenkins en la misma EC2**, no en una instancia aparte.

## 5. Evidencia

- [`evidencias/hito-4/entregable-21-costos-reales/README.md`](../evidencias/hito-4/entregable-21-costos-reales/README.md)
- `evidencias/hito-4/entregable-21-costos-reales/calculadora-resumen.png`
- `evidencias/hito-4/entregable-21-costos-reales/calculadora-servicios.png`
- Estimado compartido: <https://calculator.aws/#/estimate?id=3eb2f1eb2dde07654a776d0643956744b809cc66>

## 6. Notas

- El ALB no se puede detener; para dejar de pagarlo hay que eliminar el stack.
- RDS detenido se reinicia automáticamente después de 7 días; para pausas largas, tomar snapshot y eliminar la instancia.
- La estimación no incluye Jenkins en una EC2 aparte; el diseño actual lo instala en la misma instancia.
- La transferencia de salida estimada es menor a 1 GB/mes; no alcanza a USD 0.10.
- La calculadora no modela un stack apagado; el escenario de 100 h se calcula aparte y se valida con Cost Explorer.
