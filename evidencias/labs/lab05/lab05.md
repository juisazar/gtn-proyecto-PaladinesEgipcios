# Lab 05 — Todo el entorno en CloudFormation

**Plantilla:** [`iac/main.yaml`](../../../iac/main.yaml), un solo template con las 3 capas (red, datos y cómputo). Se valida con `cfn-lint` sin errores (también en cada ejecución de Jenkins).

**Despliegue con un solo comando** (detalle y parámetros en [`iac/README.md`](../../../iac/README.md)):

~~~bash
aws cloudformation deploy \
  --template-file iac/main.yaml \
  --stack-name gtn-paladines-egipcios \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides MiIP=<ip>/32 DBPassword=<clave> AdminEmail=<correo>
~~~

## Prueba de reproducibilidad (destruir y recrear)

| Capa del stack | Creación | Destrucción | Evidencia |
|---|---|---|---|
| Red | 48 s | 35 s | [entregable 10](../../hito-3/entregable-10-red/README.md) |
| Red + datos (RDS, SNS) | 9 min | 6 min | [entregable 12](../../hito-3/entregable-12-datos/README.md) |
| Completo (red + datos + EC2 + ALB) | 11 min (+ ~4 min de arranque de la app) | 7 min | [entregable 14](../../hito-3/entregable-14-computo/README.md) |
| **Completo, desde cero con `aws cloudformation deploy`** | **616.7 s (10 min 17 s)** | — | [entregable 22](../../hito-3/entregable-22-recrear/README.md) |

Después de cada recreación, la app respondió por el ALB en `/health` y `/ready` (conectada a RDS) y el Target Group quedó *healthy*. Las capturas del stack en `CREATE_COMPLETE` están en las evidencias de los entregables 10, 12 y 14.
