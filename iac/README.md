# IaC — CloudFormation (Proyecto 09 · Paladines Egipcios)

Todo el entorno vive en **un solo template**, `iac/main.yaml`, organizado por capas:

| Capa | Estado | Recursos |
|---|---|---|
| 1. Red | ✅ Entregable 10 | VPC, 2 subredes públicas + 2 privadas (2 AZ), Internet Gateway, rutas, SG del ALB, de la app y de la BD |
| 2. Datos | ✅ Entregable 12 | RDS PostgreSQL 16.16 (parámetro `DBEngineVersion`), db.t3.micro, cifrado, subred privada, sin acceso público; tema SNS con suscripción por correo |
| 3. Cómputo | ✅ Entregable 14 | EC2 Amazon Linux 2023 con UserData (Docker, esquema en RDS, app y usuarios demo), ALB en 2 AZ, Target Group con health check en `/health`, Listener HTTP 80 |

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
  --parameter-overrides \
    MiIP=<tu-ip>/32 \
    DBPassword=<clave-12+> \
    AdminEmail=<correo-admin> \
    DBEngineVersion=16.16 \
    RamaGit=main \
    InstalarJenkins=no
```
- La creación tarda unos **10 a 12 minutos** (RDS es lo más lento). Cuando la pila llega a CREATE_COMPLETE, la EC2 todavía necesita **3 a 5 minutos** más para construir la imagen y arrancar la app.
- La URL de la app sale en el Output `UrlApp`.
- AWS envía un correo a `AdminEmail` con el asunto *AWS Notification - Subscription Confirmation*: hay que abrirlo y hacer clic en **Confirm subscription**, o las alertas no llegan.
- La contraseña de la BD **no se escribe en ningún archivo del repo**: se pasa como parámetro `NoEcho`.

## Parámetros
| Parámetro | Ejemplo | Para qué |
|---|---|---|
| `MiIP` | `181.50.10.20/32` | Única IP que puede entrar por SSH (22) y a Jenkins (8080) |
| `DBPassword` | 12 a 41 letras y números | Usuario maestro `gtn` de RDS |
| `DBInstanceClass` | `db.t3.micro` (por defecto) | Tamaño de RDS |
| `DBEngineVersion` | `16.16` (por defecto) | Debe ser **16.x**, porque el grupo de parámetros `ParametrosRds` (que fuerza SSL) es de la familia `postgres16`. Si AWS retira la 16.16, elegir otra 16.x de `aws rds describe-db-engine-versions --engine postgres --engine-version 16 --query "DBEngineVersions[].EngineVersion"` |
| `AdminEmail` | `admin@unal.edu.co` | Recibe las alertas de reservas de última hora (HU-05) |
| `InstalarJenkins` | `no` | `si` instala Jenkins en la EC2 (puerto 8080, solo desde `MiIP`) para el despliegue automático |
| `InstanceType` | `t3.micro` | Tamaño de la EC2. Con Jenkins usar `t3.small` (Jenkins + app no caben bien en 1 GB) |
| `KeyName` | `vockey` | Llave SSH del Learner Lab |
| `InstanceProfileName` | `LabInstanceProfile` | Rol de la EC2: permite publicar en SNS sin access keys |
| `RepoUrl`, `RamaGit` | repo del equipo, `main` | Qué código despliega la EC2. Para probar una rama antes del merge, poner su nombre |
| `NombreEquipo`, `Proyecto`, `Ambiente` | ya tienen valor por defecto | Tags obligatorios |

## Qué hace la EC2 al arrancar (UserData)
1. Instala Docker, los plugins compose y buildx, y crea 1 GB de swap (el build no cabe en 1 GB de RAM sin swap).
2. Clona el repo (`RepoUrl`, rama `RamaGit`) en `/opt/gtn`.
3. Escribe `app/.env` con el endpoint de RDS, el ARN de SNS y claves aleatorias (`SECRET_KEY` y contraseñas de los usuarios demo).
4. Carga `app/db/schema.sql` en RDS con `psql` desde un contenedor temporal (el esquema es idempotente).
5. Levanta la app con `docker compose -f docker-compose.aws.yml up -d --build` y crea los usuarios demo con `init_db.py`.

Log del despliegue: `sudo tail -f /var/log/gtn-userdata.log` (termina con `DESPLIEGUE TERMINADO`).
Contraseñas de los usuarios demo: `cat ~/credenciales-demo.txt` (solo dentro de la EC2).

## Jenkins (despliegue automático)
Con `InstalarJenkins = si`, la EC2 instala Jenkins al final del UserData (el log termina con `JENKINS LISTO en el puerto 8080`) y deja una copia del `.env` en `/var/lib/jenkins/gtn.env`.

- URL: Output `UrlJenkins` (solo accesible desde `MiIP`).
- Contraseña inicial: `sudo cat /var/lib/jenkins/secrets/initialAdminPassword`.
- Job: *Pipeline script from SCM* → este repo → rama `*/main` → `Jenkinsfile`.
- El `Jenkinsfile` revisa el repo cada ~2 min (*polling*): valida la IaC con `cfn-lint`, construye la imagen, aplica `schema.sql` en RDS, reemplaza el contenedor y verifica `/health` y `/ready` en el puerto 80.
- Se usa *polling* y no *webhook* porque el puerto 8080 solo está abierto para `MiIP`; abrirlo a GitHub ampliaría la superficie de ataque.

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
| Datos | RDS db.t3.micro ≈ 0.018 USD/h (≈ 13.14 USD/mes) + 20 GB gp3 ≈ 2.30 USD/mes · SNS: los primeros 1.000 correos/mes son gratis |
| Cómputo | EC2 t3.micro ≈ 0.0104 USD/h (t3.small ≈ 0.0208 USD/h con Jenkins) + 20 GB gp3 · ALB ≈ 0.0225 USD/h + LCU · IP pública ≈ 0.005 USD/h |

RDS cobra por hora mientras exista, así que **se destruye el stack al terminar cada sesión**. El total estimado 24/7 es **USD 58.86/mes**; el escenario por sesiones es **USD 11.39/mes**. El detalle está en `docs/costos.md`.
