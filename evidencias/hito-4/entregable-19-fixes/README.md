# Entregable 19 — Fixes del Lab 06

## Alcance

Este entregable implementa los controles viables en el laboratorio y documenta los que quedan mitigados o aceptados. La auditoría base está en:

~~~text
evidencias/labs/lab06/lab06.md
~~~

## Estado de los 22 hallazgos

| ID | Estado | Evidencia |
|---|---|---|
| H-01 | Aceptado (lab) | Sin dominio/ACM no se puede activar TLS; riesgo documentado. |
| H-02 | Mitigado y verificado | La app usa `gtn_app`; se quitó `set -x` del UserData; el archivo demo queda con permisos 600. Secrets Manager queda pendiente. |
| H-03 | Resuelto y verificado en AWS | `SELECT current_user` devuelve `gtn_app`; DML sin DDL. |
| H-04 | Mitigado | Jenkins solo accesible desde `MiIP`, con autenticación y polling; rootless queda pendiente. En esta sesión se desplegó con `InstalarJenkins=no`. |
| H-05 | Mitigado | Learner Lab no permite crear roles; se usa `LabInstanceProfile`. |
| H-06 | Resuelto y verificado en AWS | Rate limiting por email/IP y logs; el sexto intento devuelve 429. |
| H-07 | Resuelto y verificado en AWS | Cabeceras CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy y Permissions-Policy. |
| H-08 | Aceptado (costo) | WAF/access logs fuera del presupuesto del lab. |
| H-09 | Mitigado y verificado en AWS | Backups a 7 días y CopyTagsToSnapshot; DeletionProtection se mantiene en false para el #22. |
| H-10 | Mitigado | Rotación de logs de Docker; CloudWatch queda pendiente. |
| H-11 | Aceptado (cuenta) | Flow Logs/CloudTrail/GuardDuty son nivel de cuenta del Learner Lab. |
| H-12 | Mitigado y verificado en AWS | `sslmode=require` y `rds.force_ssl=1`; verify-full queda pendiente por la CA. |
| H-13 | Resuelto | Dependencias fijadas y `pip-audit`; sin vulnerabilidades conocidas. |
| H-14 | Aceptado (lab) | Jenkins HTTP solo desde MiIP; TLS/HTTPS queda pendiente. |
| H-15 | Resuelto en código | `dnf update -y` al arrancar la EC2. |
| H-16 | Resuelto | `SECRET_KEY` obligatorio y `FLASK_DEBUG=0` en el ejemplo. |
| H-17 | Aceptado (demo) | Usuarios demo necesarios para la sustentación; archivo con permisos 600. |
| H-18 | Resuelto y verificado en AWS | SNS con `alias/aws/sns`. |
| H-19 | Aceptado (lab) | El stack se destruye al terminar; no se activa TerminationProtection. |
| H-20 | Aceptado (lab) | Egress por defecto de los SG; se documenta para producción. |
| H-21 | Resuelto | `MAX_CONTENT_LENGTH=1 MB`. |
| H-22 | Resuelto y verificado en AWS | Contenedor read-only, no-new-privileges, cap_drop y UID fijo. |

## Cambios implementados

### Aplicación

- Cabeceras de seguridad en `app.py`.
- `SECRET_KEY` obligatorio y límite de request.
- Rate limiting y logs de autenticación.
- Tabla `login_attempts` en `schema.sql`.
- Dependencias fijadas.
- Pruebas de headers y rate limiting.

### Infraestructura

- RDS: parameter group `rds.force_ssl=1`, backup 7 días y CopyTagsToSnapshot.
- SNS: KMS administrado por AWS.
- EC2: `dnf update -y`, sin `set -x` para no filtrar secretos.
- Base de datos: usuario `gtn_app` con DML, sin DDL.
- App: `DATABASE_URL` con `gtn_app` y `sslmode=require`.
- Jenkins: usa `MIGRATION_DATABASE_URL` para el esquema.
- Contenedor: read-only, tmpfs, no-new-privileges, cap_drop y UID 10001.
- Jenkins: etapa de `pip-audit`.

## Verificación local

- Suite: **41 pruebas OK** (`tests.txt`).
- `cfn-lint iac/main.yaml`: **OK** (`cfn-lint.txt`).
- `pip-audit -r app/requirements.txt`: **sin vulnerabilidades conocidas** (`pip-audit.txt`).

## Verificación en AWS

- Stack `gtn-paladines-egipcios`: `CREATE_COMPLETE`.
- URL: `http://gtn-paladines-egipcios-alb-194584521.us-east-1.elb.amazonaws.com`.
- `/health` y `/ready`: 200.
- Target Group: `healthy`.
- RDS: PostgreSQL 16.16, backup 7, cifrado, privado, `rds.force_ssl=1`.
- SNS: `KmsMasterKeyId=alias/aws/sns`.
- Base de datos desde la app: `current_user=gtn_app`.
- Contenedor: `readonly=true`, `no-new-privileges:true`, `capdrop=["ALL"]`.
- Rate limit: intentos 1–5 con 401; intento 6 con 429 `too_many_attempts`.

La salida completa está en `aws-verificacion.txt`.

## Evidencia

- `tests.txt`
- `cfn-lint.txt`
- `pip-audit.txt`
- `aws-verificacion.txt`

## PR

- Código: PR **#44**, mergeado en `main`.
- Esta rama agrega la evidencia AWS y actualiza `lab06.md`.
- Falta abrir el PR de evidencia y actualizar el Excel: **#19 Hecho**.
