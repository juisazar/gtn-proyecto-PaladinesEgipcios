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

## 2. Costo real (pendiente de Cost Explorer)

El costo real **no se ha podido obtener** en esta sesión: el stack está destruido y el entorno local no tiene credenciales ni AWS CLI. No se inventan valores.

Para completarlo:

1. Redesplegar el stack y anotar la fecha/hora UTC de inicio y destrucción.
2. Esperar ~24 h a que Cost Explorer procese los datos.
3. Activar los tags de asignación de costos: `Curso`, `Equipo`, `Proyecto` y `Ambiente`.
4. En Cost Explorer, filtrar por `Equipo = paladines-egipcios` y `Ambiente = lab`.
5. Agrupar por servicio y exportar el CSV.
6. Reemplazar “Pendiente” en la tabla y guardar la captura/CSV en `evidencias/hito-4/entregable-21-costos-reales/`.

| Concepto | Estimado (USD/mes) | Real (USD/mes) | Diferencia y causa |
|---|---:|---:|---|
| Application Load Balancer | 22.27 | Pendiente | — |
| EC2 | 7.59 | Pendiente | — |
| EBS | 1.60 | Pendiente | — |
| RDS PostgreSQL | 15.44 | Pendiente | — |
| Public IPv4 | 10.95 | Pendiente | — |
| SNS | 0.00 | Pendiente | — |
| CloudWatch Logs | 1.01 | Pendiente | — |
| **Total** | **58.86** | **Pendiente** | — |

> En Learner Lab los créditos pueden hacer que el costo neto aparezca en USD 0.00. Documentar “Unblended cost” y “Credits” por separado.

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
