# Entregable 19 — Fixes del Lab 06

## Alcance

Este PR implementa los controles viables en el laboratorio y documenta los que quedan mitigados o aceptados. La tabla completa del Lab 06 está en:

~~~text
evidencias/labs/lab06/lab06.md
~~~

## Estado de los 22 hallazgos

| ID | Estado en este PR | Acción / evidencia |
|---|---|---|
| H-01 | Aceptado (lab) | Sin dominio/ACM no se puede activar TLS; se documenta el riesgo. |
| H-02 | Mitigado | La app usa `gtn_app`; se quitó `set -x` del UserData; el archivo demo queda con permisos 600. Secrets Manager queda como pendiente. |
| H-03 | Resuelto en código | Usuario `gtn_app` con DML y sin DDL. Verificar en AWS con `SELECT current_user`. |
| H-04 | Mitigado | Jenkins solo accesible desde `MiIP`, con autenticación y polling; rootless queda pendiente. |
| H-05 | Mitigado | Learner Lab no permite crear roles; se documenta el uso de `LabInstanceProfile`. |
| H-06 | Resuelto | Rate limiting por email/IP y logs de login; prueba local. |
| H-07 | Resuelto | Cabeceras CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy y Permissions-Policy; prueba local. |
| H-08 | Aceptado (costo) | WAF/access logs fuera del presupuesto del lab. |
| H-09 | Mitigado | Backups a 7 días y CopyTagsToSnapshot; DeletionProtection se mantiene en false para el #22. |
| H-10 | Mitigado | Rotación de logs de Docker; CloudWatch queda pendiente. |
| H-11 | Aceptado (cuenta) | Flow Logs/CloudTrail/GuardDuty son nivel de cuenta del Learner Lab. |
| H-12 | Mitigado | `sslmode=require` y `rds.force_ssl=1`; verify-full queda pendiente por la CA. |
| H-13 | Resuelto | Dependencias fijadas y `pip-audit` en Jenkins; sin vulnerabilidades conocidas en la auditoría local. |
| H-14 | Aceptado (lab) | Jenkins HTTP solo desde MiIP; TLS/HTTPS queda pendiente. |
| H-15 | Resuelto en código | `dnf update -y` al arrancar la EC2. |
| H-16 | Resuelto | `SECRET_KEY` obligatorio y `FLASK_DEBUG=0` en el ejemplo. |
| H-17 | Aceptado (demo) | Usuarios demo necesarios para la sustentación; archivo con permisos 600. |
| H-18 | Resuelto en código | SNS con `alias/aws/sns`. |
| H-19 | Aceptado (lab) | El stack se destruye al terminar; no se activa TerminationProtection. |
| H-20 | Aceptado (lab) | Egress por defecto de los SG; se documenta para producción. |
| H-21 | Resuelto | `MAX_CONTENT_LENGTH=1 MB`. |
| H-22 | Resuelto | Contenedor read-only, no-new-privileges, cap_drop y UID fijo. |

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

## Verificación pendiente en AWS

1. Desplegar el stack y esperar `CREATE_COMPLETE`.
2. Verificar headers:

~~~bash
curl -sI http://<UrlApp>/ | grep -Ei "content-security|x-frame|x-content|referrer|permissions"
~~~

3. Verificar el usuario de base de datos:

~~~bash
psql "$DATABASE_URL" -c "SELECT current_user;"
~~~

Debe devolver `gtn_app`.

4. Verificar RDS:

~~~bash
aws rds describe-db-parameters --db-parameter-group-name <grupo>   --query "Parameters[?ParameterName=='rds.force_ssl']"
~~~

5. Verificar SNS:

~~~bash
aws sns get-topic-attributes --topic-arn <arn>   --query "Attributes.KmsMasterKeyId"
~~~

6. Verificar el contenedor:

~~~bash
docker inspect <container> --format '{{json .HostConfig.ReadonlyRootfs}}'
~~~

7. Intentar login fallido 6 veces y confirmar `429 too_many_attempts`.

## PR

- Rama: `fix/lab06-entregable-19`.
- PR pendiente de abrir y enlazar en `evidencias/labs/lab06/lab06.md`.
- Al mergear, actualizar el estado del #19 en el Excel.
