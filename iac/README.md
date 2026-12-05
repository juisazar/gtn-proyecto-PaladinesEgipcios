# IaC — CloudFormation (Proyecto 09 · Paladines Egipcios)

Todo el entorno vive en **un solo template**, `iac/main.yaml`, organizado por capas:

| Capa | Estado | Recursos |
|---|---|---|
| 1. Red | ✅ Entregable 10 | VPC, 2 subredes públicas + 2 privadas (2 AZ), Internet Gateway, rutas, SG del ALB, de la app y de la BD |
| 2. Datos | ✅ Entregable 12 | RDS PostgreSQL (versión por defecto de RDS, db.t3.micro, cifrado, subred privada, sin acceso público), tema SNS con suscripción por correo |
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
  --parameter-overrides MiIP=<tu-ip>/32 DBPassword=<clave-12+> AdminEmail=<correo-admin>
```
- La creación tarda unos **8 a 10 minutos** (RDS es lo más lento).
- AWS envía un correo a `AdminEmail` con el asunto *AWS Notification - Subscription Confirmation*: hay que abrirlo y hacer clic en **Confirm subscription**, o las alertas no llegan.
- La contraseña de la BD **no se escribe en ningún archivo del repo**: se pasa como parámetro `NoEcho`.

## Parámetros
| Parámetro | Ejemplo | Para qué |
|---|---|---|
| `MiIP` | `181.50.10.20/32` | Única IP que puede entrar por SSH (22) y a Jenkins (8080) |
| `DBPassword` | 12 a 41 letras y números | Usuario maestro `gtn` de RDS |
| `DBInstanceClass` | `db.t3.micro` (por defecto) | Tamaño de RDS |
| `DBEngineVersion` | vacío (por defecto) | Vacío = RDS usa su versión por defecto de PostgreSQL. Para fijar una, consultar las disponibles con `aws rds describe-db-engine-versions --engine postgres --query "DBEngineVersions[].EngineVersion"` |
| `AdminEmail` | `admin@unal.edu.co` | Recibe las alertas de reservas de última hora (HU-05) |
| `NombreEquipo`, `Proyecto`, `Ambiente` | ya tienen valor por defecto | Tags obligatorios |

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

## Costo por capa
| Capa | Costo aproximado (us-east-1, precio de lista) |
|---|---|
| Red | 0 USD: VPC, subredes, rutas, IGW y SG son gratuitos. Sin NAT Gateway (≈ 32 USD/mes) |
| Datos | RDS db.t3.micro ≈ 0.018 USD/h + 20 GB gp3 ≈ 2.30 USD/mes · SNS: los primeros 1.000 correos/mes son gratis |

RDS cobra por hora mientras exista, así que **se destruye el stack al terminar cada sesión**. El detalle del costo total está en `docs/costos.md`.
