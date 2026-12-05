# IaC — CloudFormation (Proyecto 09 · Paladines Egipcios)

Todo el entorno vive en **un solo template**, `iac/main.yaml`, organizado por capas:

| Capa | Estado | Recursos |
|---|---|---|
| 1. Red | ✅ Entregable 10 | VPC, 2 subredes públicas + 2 privadas (2 AZ), Internet Gateway, rutas, SG del ALB, de la app y de la BD |
| 2. Datos | ⏳ Entregable 12 | RDS PostgreSQL, tema SNS |
| 3. Cómputo | ⏳ Entregable 14 | EC2 con UserData, ALB, Target Group, Listener |

Se usa un solo archivo (y no stacks anidados) porque el comando del curso despliega `iac/main.yaml` directamente; los stacks anidados exigirían subir los templates a S3 con `aws cloudformation package`.

## Validar (antes de cada PR)
```bash
pip install cfn-lint
cfn-lint iac/main.yaml
```

## Desplegar
Desde AWS CloudShell (o con la AWS CLI configurada con las credenciales del Learner Lab):
```bash
aws cloudformation deploy \
  --template-file iac/main.yaml \
  --stack-name gtn-paladines-egipcios \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides MiIP=<tu-ip>/32
```

## Ver los Outputs
```bash
aws cloudformation describe-stacks --stack-name gtn-paladines-egipcios \
  --query "Stacks[0].Outputs" --output table
```

## Destruir (¡siempre al terminar la sesión!)
```bash
aws cloudformation delete-stack --stack-name gtn-paladines-egipcios
aws cloudformation wait stack-delete-complete --stack-name gtn-paladines-egipcios
```

## Costo de esta capa
La capa de red no tiene costo: VPC, subredes, tablas de rutas, Internet Gateway y Security Groups son gratuitos. No hay NAT Gateway (≈ 32 USD/mes). El detalle del costo total está en `docs/costos.md`.
