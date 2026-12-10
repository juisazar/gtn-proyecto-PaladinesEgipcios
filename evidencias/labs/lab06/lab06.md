# Lab 06 — Auditoría de seguridad

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrante | Samuel Gómez Giraldo |
| Fecha | 2026-12-08 |
| Entregable | #18 · Auditoría de seguridad |
| Alcance | Repositorio, CloudFormation, aplicación Flask, contenedor, Jenkins y configuración de AWS del stack |
| Método | Revisión estática del código/IaC + evidencias de los entregables #14 y #17 |
| Documentos base | `iac/main.yaml`, `Jenkinsfile`, `app/`, `docs/api.md`, `docs/decisiones.md`, `evidencias/hito-3/entregable-14-computo/`, `evidencias/hito-3/entregable-17-jenkins/` |

> **Limitación de esta versión:** el stack de AWS se destruye al terminar cada sesión y en esta máquina no hay credenciales ni AWS CLI. La auditoría es estática, con verificación de código, IaC y evidencias. Las comprobaciones en vivo están listadas en el anexo y deben ejecutarse después de redesplegar. Ningún hallazgo de este documento contiene contraseñas reales.

---

## 1. Resumen ejecutivo

Se identificaron **22 hallazgos**: **5 altos**, **10 medios** y **7 bajos**. No se encontró evidencia de credenciales de AWS ni claves privadas en el repositorio, y los controles básicos de la aplicación (CSRF, hash de contraseñas, consultas parametrizadas, RDS privada y cifrada) están bien implementados.

Los riesgos que deben atenderse primero son:

1. **HTTP sin TLS** en el ALB (#H-01).
2. **Secretos en UserData y en archivos de la EC2** (#H-02).
3. **La aplicación usa el usuario maestro de RDS** (#H-03).
4. **Jenkins en el grupo `docker`**, que equivale a root en la EC2 (#H-04).
5. **IAM amplio** del `LabInstanceProfile` (#H-05).

La mayoría de los hallazgos medios se pueden agrupar en el PR del **entregable #19**: TLS, Secrets Manager, usuario de BD con mínimo privilegio, rate limiting, cabeceras de seguridad, logs, WAF, backups, SSL de BD y fijación de dependencias.

### Conteo por severidad

| Severidad | Cantidad |
|---|---:|
| Alta | 5 |
| Media | 10 |
| Baja | 7 |
| **Total** | **22** |

### Conteo por responsable

| Responsable | Hallazgos |
|---|---:|
| Juan Diego Isaza (infraestructura/IaC) | 15 |
| Miguel Galvis (API/aplicación) | 7 |
| **Total** | **22** |

> Los hallazgos se asignan a un dueño principal para que el #19 tenga una persona clara por arreglo. Samuel Gómez actúa como auditor y verificador del cierre.

---

## 2. Alcance y método

### 2.1 Qué se revisó

- `iac/main.yaml`: VPC, subredes, SG, RDS, SNS, EC2/UserData, ALB, Target Group, listener y outputs.
- `Jenkinsfile`: pipeline, polling, credenciales, despliegue y validaciones.
- `app/src/`: autenticación, CSRF, sesión, consultas SQL, manejo de errores, disponibilidad, reservas y notificaciones.
- `app/Dockerfile`, `app/docker-compose.aws.yml`, `app/requirements.txt`, `app/.env.example` y `.gitignore`.
- `app/src/static/`: login, manejo de CSRF, escape de HTML y sesión del navegador.
- Evidencias de #14 (EC2 + ALB) y #17 (Jenkins + Lab 04).

### 2.2 Qué no se pudo verificar en vivo

- Estado real de IAM, SG, RDS, ALB, Jenkins y CloudWatch en AWS.
- Intentos de login fallidos y ausencia/presencia de rate limiting en el ALB/WAF.
- Configuración de seguridad global de Jenkins (matriz de permisos, anonymous, HTTPS).
- Existencia de CloudTrail, GuardDuty, Security Hub y Flow Logs en la cuenta.

La sección 8 lista los comandos para completar esas verificaciones en la próxima sesión de AWS.

### 2.3 Escala de severidad

| Severidad | Criterio |
|---|---|
| **Alta** | Expone credenciales o datos, permite escalada directa o compromiso del host, o afecta a todos los usuarios. |
| **Media** | Facilita un ataque, reduce la detección o incumple una buena práctica relevante; requiere condiciones adicionales. |
| **Baja** | Endurecimiento, defensa en profundidad o riesgo acotado al laboratorio. |

### 2.4 Verificación de secretos en el repositorio

Se ejecutaron búsquedas de claves AWS y claves privadas sobre el árbol de trabajo y el historial:

```bash
git grep -I -n -E 'AKIA[0-9A-Z]{16}|aws_secret|BEGIN (RSA|OPENSSH) PRIVATE KEY'
git log --all --oneline -- app/.env .env
```

Resultado: **sin coincidencias** de claves AWS o privadas, y `.env` no aparece en el historial. `.gitignore` excluye `.env` y `app/.env`.

---

## 3. Hallazgos

| ID | Categoría | Hallazgo | Severidad | Evidencia | Responsable | Remediación | Estado |
|---|---|---|---|---|---|---|---|
| H-01 | Transporte | El ALB publica la app solo por HTTP:80; no hay listener 443 ni certificado ACM, y la cookie de sesión viaja con `SESSION_COOKIE_SECURE=0`. | Alta | `iac/main.yaml:266`, `iac/main.yaml:529-536`, `iac/main.yaml:430`; `docs/decisiones.md` | Juan Diego | ACM + listener 443 + redirect 80→443; `SESSION_COOKIE_SECURE=1`; HSTS. | Abierto (aceptado en lab) |
| H-02 | Secretos | La contraseña de RDS se inyecta en el UserData, queda en `app/.env` y se pasa en la línea de `psql`; las contraseñas demo quedan en texto plano en `/home/ec2-user/credenciales-demo.txt`. | Alta | `iac/main.yaml:425`, `iac/main.yaml:435-441`, `iac/main.yaml:447` | Juan Diego | Migrar a Secrets Manager o SSM Parameter Store, inyectar en runtime, rotar y eliminar el archivo de credenciales. | Abierto |
| H-03 | Base de datos | La aplicación se conecta con el usuario maestro `gtn` de RDS, no con un usuario de aplicación con privilegios mínimos. | Alta | `iac/main.yaml:337-338`, `iac/main.yaml:425`; `app/src/db.py:8` | Juan Diego | Crear rol `gtn_app` con DML limitado; usuario de migración separado; prohibir DDL desde la app. | Abierto |
| H-04 | CI/CD | Jenkins está en el grupo `docker` de la EC2; un compromiso de Jenkins equivale a root en el host. | Alta | `iac/main.yaml:468`; `Jenkinsfile` | Juan Diego | Jenkins rootless o agente aislado sin socket Docker; host separado; limitar credenciales y parchear. | Abierto |
| H-05 | IAM | La EC2 usa `LabInstanceProfile`, un perfil amplio del Learner Lab, en vez de un rol de mínimo privilegio para SNS y CloudWatch. | Alta | `iac/main.yaml:378`; `iac/README.md` | Juan Diego | Rol propio con `sns:Publish` al topic y escritura de logs; sin wildcards; conditions; rotación. | Abierto (mitigado parcial) |
| H-06 | Autenticación | El login no tiene rate limiting, bloqueo por intentos fallidos ni registro estructurado de autenticación. | Media | `app/src/auth.py:110-161`; `docs/api.md` | Miguel | Rate limit por IP/email, backoff/lockout, logs de éxito/fallo y alertas. | Abierto |
| H-07 | Aplicación web | No se envían cabeceras de seguridad: CSP, HSTS, X-Frame-Options/frame-ancestors, X-Content-Type-Options, Referrer-Policy ni Permissions-Policy. | Media | `app/src/app.py` (sin `after_request`); `app/src/static/index.html` | Miguel | Añadir `after_request` con CSP y cabeceras; HSTS solo cuando exista HTTPS. | Abierto |
| H-08 | Perímetro | El ALB no tiene access logs, WAF ni reglas rate-based. | Media | `iac/main.yaml:491-503`; no hay `AccessLogs` ni WAF | Juan Diego | Access logs a S3, WAF con reglas administradas y rate-based, alarmas. | Abierto |
| H-09 | Datos | RDS tiene `DeletionProtection: false`, backup de 1 día y `DeletionPolicy: Delete` sin snapshot final. | Media | `iac/main.yaml:320-345` | Juan Diego | `DeletionProtection: true`, backup de 7 a 14 días, snapshot final y `CopyTagsToSnapshot`. | Abierto |
| H-10 | Observabilidad | No hay log group/agente de CloudWatch ni alarmas; los logs quedan en Docker `json-file` y se pierden al destruir la instancia. | Media | `app/docker-compose.aws.yml:47-50`; no hay `AWS::Logs::LogGroup` | Juan Diego | CloudWatch Agent, log group con retención, alarmas de 5xx, login y latencia. | Abierto |
| H-11 | Detección | Sin VPC Flow Logs, CloudTrail propio, GuardDuty ni Security Hub. | Media | `iac/main.yaml` (no hay recursos); cuenta Learner Lab | Juan Diego | Flow Logs a S3/CloudWatch, CloudTrail, GuardDuty/Security Hub; documentar límites del Learner Lab. | Abierto |
| H-12 | Datos en tránsito | La conexión a RDS no exige SSL: no hay `sslmode` en la URL y no se fuerza `rds.force_ssl`. | Media | `app/src/db.py:8-11`; `DATABASE_URL` sin `sslmode` | Miguel | `sslmode=verify-full` con la CA de RDS; parámetro `rds.force_ssl=1`. | Abierto |
| H-13 | Cadena de suministro | Dependencias con rangos (`flask==3.*`, `psycopg==3.2.*`, etc.), imagen base mutable y pipeline sin escaneo de vulnerabilidades. | Media | `app/requirements.txt:1-5`; `app/Dockerfile:1`; `Jenkinsfile` | Miguel | Pins exactos y hashes, `pip-audit`, Trivy/ECR scan, Dependabot y reconstrucción. | Abierto |
| H-14 | CI/CD | Jenkins se expone por HTTP en 8080 (solo MiIP), sin TLS ni configuración de seguridad versionada (JCasC); no se evidencia MFA. | Media | `iac/main.yaml:282`, `iac/main.yaml:468`; `evidencias/hito-3/entregable-17-jenkins/README.md` | Juan Diego | HTTPS/reverse proxy, autenticación y autorización, deshabilitar anónimo, JCasC y MFA. | Abierto |
| H-15 | Sistema operativo | El UserData instala paquetes pero no aplica `dnf update`; no hay SSM Patch Manager ni pipeline de AMI. | Media | `iac/main.yaml:397` y UserData | Juan Diego | `dnf update` al arrancar, SSM Patch Manager, pipeline de AMI y ventana de parcheo. | Abierto |
| H-16 | Configuración | `SECRET_KEY` cae a `dev-only-change-me` si falta la variable; `.env.example` trae `FLASK_DEBUG=1`. | Baja | `app/src/app.py:26`; `app/.env.example` | Miguel | Fallar al arrancar si falta `SECRET_KEY`; quitar debug del ejemplo; usar 32+ bytes aleatorios. | Abierto |
| H-17 | Cuentas demo | Usuarios `admin@example.com`, `docente@example.com` y `estudiante@example.com` permanecen activos; las contraseñas demo están en un archivo de texto. | Baja | `init_db.py`; `iac/main.yaml:435-441`; `app/.env.example` | Miguel | Deshabilitar/rotar en producción, forzar cambio, no usar correos conocidos y borrar el archivo tras la demo. | Aceptado (lab) |
| H-18 | Notificaciones | El tema SNS no tiene cifrado KMS. | Baja | `iac/main.yaml` `TemaAlertas` (sin `KmsMasterKeyId`) | Juan Diego | SSE-KMS con clave administrada y política de topic restrictiva. | Abierto |
| H-19 | Operación | Sin `TerminationProtection` ni `DeletionProtection` en stack, EC2 y ALB; RDS ya tiene `DeletionProtection: false` (H-09). | Baja | `iac/main.yaml` (sin propiedades) | Juan Diego | Habilitar en producción; en lab mantener destrucción controlada y snapshots. | Aceptado (lab) |
| H-20 | Red | Los Security Groups tienen egress `0.0.0.0/0` por defecto; no hay NACLs dedicadas ni restricción de salida. | Baja | `iac/main.yaml` `SgAlb`, `SgApp`, `SgDb` | Juan Diego | Restringir egress a RDS, SNS, DNS y HTTPS; NACLs; documentar reglas. | Abierto |
| H-21 | Disponibilidad | Sin límite de tamaño de request (`MAX_CONTENT_LENGTH`) ni timeouts específicos de aplicación; gunicorn usa timeout 30. | Baja | `app/src/app.py`; `app/Dockerfile` | Miguel | `MAX_CONTENT_LENGTH`, timeouts, límites en WAF/ALB. | Abierto |
| H-22 | Contenedor | Imagen base `python:3.12-slim` sin digest; sin `read_only`, `no-new-privileges` ni UID fijo. | Baja | `app/Dockerfile:1-17`; `app/docker-compose.aws.yml` | Juan Diego | Digest fijo, `read_only`, `security_opt`, `cap_drop` y UID fijo. | Abierto |

---

## 4. Detalle de los hallazgos altos

### H-01 · HTTP sin TLS

El ALB solo tiene `ListenerHttp` en el puerto 80 (`iac/main.yaml:529-536`) y el SG del ALB solo abre 80 (`iac/main.yaml:266`). La cookie de sesión se configura con `SESSION_COOKIE_SECURE=0` en el UserData (`iac/main.yaml:430`), coherente con HTTP, pero eso permite que la cookie y las credenciales viajen sin cifrar.

**Impacto:** intercepción de credenciales y fijación de sesión en redes no confiables.

**Remediación:** certificado ACM, listener 443 con política TLS moderna, redirect 80→443, `SESSION_COOKIE_SECURE=1`, HSTS y actualización de `UrlApp` a HTTPS.

### H-02 · Secretos en UserData y en la EC2

La contraseña de RDS se pasa como parámetro `NoEcho`, pero se escribe en el UserData y en `app/.env` (`iac/main.yaml:425`), además de usarse en la línea de `psql` (`iac/main.yaml:447`). Las contraseñas demo se escriben en `/home/ec2-user/credenciales-demo.txt` (`iac/main.yaml:435-441`). Aunque el archivo se crea con `umask 077` y el `.env` es 600, cualquier proceso con acceso a la instancia o al UserData puede leerlas.

**Remediación:** Secrets Manager o SSM SecureString, inyección en runtime, rotación, eliminar el archivo de credenciales y no imprimir la URL de conexión en logs.

### H-03 · Usuario maestro de RDS

La app usa `gtn` como `MasterUsername` (`iac/main.yaml:337-338`) y la misma credencial en `DATABASE_URL` (`:425`). Ese usuario puede administrar la base; si la app se compromete, el atacante obtiene privilegios de DDL y de administración.

**Remediación:** crear `gtn_app` con permisos DML sobre las tablas necesarias; un usuario de migración separado para `schema.sql`; revocar DDL al usuario de la app.

### H-04 · Jenkins con acceso al socket Docker

`usermod -aG docker jenkins` (`iac/main.yaml:468`) da al usuario de Jenkins acceso al socket de Docker, que en la práctica permite montar el filesystem del host y ejecutar como root. El pipeline además construye y despliega código del repositorio.

**Remediación:** Jenkins rootless, agente separado sin socket, o Jenkins en otra instancia; si se mantiene, limitar quién puede modificar el `Jenkinsfile`, exigir revisión y parchear Jenkins/plugins.

### H-05 · IAM amplio

La EC2 usa `LabInstanceProfile` (`iac/main.yaml:378`), un perfil del Learner Lab que no se define en el template y que suele tener más permisos de los necesarios. La app solo necesita publicar en SNS y, si se agrega observabilidad, escribir logs.

**Remediación:** rol propio con `sns:Publish` al ARN del topic, `logs:CreateLogStream`/`PutLogEvents` al log group y condiciones; evitar `Resource: "*"` y permisos de administración.

---

## 5. Riesgos aceptados en el laboratorio

| Riesgo | Justificación | Responsable | Acción futura |
|---|---|---|---|
| HTTP sin TLS (H-01) | El laboratorio se usa por sesiones cortas y con datos demo; el costo/tiempo de ACM se prioriza para el #19. | Juan Diego | Implementar TLS antes de producción. |
| RDS Single-AZ | Multi-AZ duplica el costo y excede el presupuesto de USD 12/mes. | Juan Diego | Evaluar Multi-AZ si cambia el presupuesto. |
| Sin NAT Gateway | El NAT cuesta ~USD 32/mes; la EC2 queda en subred pública con SG restringido. | Juan Diego | Migrar a subred privada + NAT si el presupuesto lo permite. |
| Polling en Jenkins en vez de webhook | Evita abrir el 8080 a GitHub y reduce la superficie de ataque. | Juan Diego | Mantener polling o usar un runner con HTTPS y webhook firmado. |
| Destrucción del stack al terminar | Control de costos del laboratorio; las evidencias se capturan en la misma sesión. | Juan Diego | En producción, protección de borrado y backups. |
| Usuarios demo (H-17) | Facilitan la sustentación y las pruebas del equipo. | Miguel | Deshabilitar en producción y rotar credenciales. |
| Sin MFA en Jenkins/consola | Limitación del Learner Lab y del alcance del curso. | Juan Diego | Exigir MFA en una cuenta real. |

---

## 6. Buenas prácticas encontradas

- **Red:** SG encadenados ALB → app → BD; RDS en subred privada; sin acceso público a la BD; SSH y Jenkins solo desde `MiIP` (`iac/main.yaml:260-302`, `:341`).
- **Datos:** almacenamiento RDS cifrado y EBS cifrado (`iac/main.yaml:335`, `:383`).
- **EC2:** IMDSv2 obligatorio (`HttpTokens: required`) y límite de saltos documentado (`iac/main.yaml:385-387`).
- **Contenedor:** la imagen corre como usuario `app`, no como root (`app/Dockerfile:13-17`); healthcheck y límites de logs en `docker-compose.aws.yml`.
- **Aplicación:** CSRF en todas las escrituras, cookie `HttpOnly` y `SameSite=Lax`, hash de contraseñas con Werkzeug, consultas SQL parametrizadas, envelope de error sin stack trace y respuesta 500 genérica (`app/src/auth.py`, `app/src/errors.py`, `app/src/app.py:39-41`).
- **Privacidad:** la disponibilidad pública no expone nombres, correos ni motivos (`docs/api.md` §5.4).
- **Repositorio:** `.env` está en `.gitignore`; no se encontraron claves AWS ni claves privadas con `git grep`; no hay `.env` en el historial.
- **Protección de rama:** evidencia del entregable #1 con `main` protegida y PRs obligatorios (`evidencias/hito-0/entregable-1-repo/entregable1-proteccion-main.png`).
- **Frontend:** los datos de reservas se insertan con escape de HTML y el token CSRF no se guarda en `localStorage`; el hint de sesión solo guarda un indicador booleano (`app/src/static/js/app.js`).

---

## 7. Plan de remediación para el entregable #19

| Prioridad | Hallazgos | Acción | Responsable |
|---|---|---|---|
| P0 | H-01, H-02, H-03, H-04, H-05 | TLS/ACM y cookie Secure; Secrets Manager/SSM; usuario de BD con mínimo privilegio; Jenkins sin socket Docker; rol IAM específico. | Juan Diego + Miguel |
| P1 | H-06, H-07, H-08, H-09, H-10, H-11, H-12, H-13, H-14, H-15 | Rate limiting y logs de auth; cabeceras de seguridad; WAF/access logs; backups y protección de RDS; CloudWatch; Flow Logs/CloudTrail; SSL de BD; pins y escaneo; hardening de Jenkins; parches. | Juan Diego + Miguel |
| P2 | H-16, H-18, H-20, H-21, H-22 | `SECRET_KEY` obligatorio y debug fuera; SNS con KMS; egress restringido/NACLs; límites de request; hardening del contenedor. | Juan Diego + Miguel |
| Aceptado | H-17, H-19 | Usuarios demo y protección de borrado del laboratorio; documentar y revisar antes de producción. | Miguel + Juan Diego |

El PR del #19 debe enlazar este documento y marcar cada hallazgo como `Resuelto`, `Mitigado` o `Aceptado`, con el commit o recurso que lo demuestra.

---

## 8. Verificación en vivo pendiente

Ejecutar en AWS CloudShell después de redesplegar con `InstalarJenkins=si` e `InstanceType=t3.small`:

```bash
aws cloudformation describe-stacks --stack-name gtn-paladines-egipcios \
  --query "Stacks[0].Outputs" --output table

aws ec2 describe-security-groups \
  --filters "Name=tag:Curso,Values=GTN-2026-2" \
  --query "SecurityGroups[].{Name:GroupName,Ingress:IpPermissions,Egress:IpPermissionsEgress}" \
  --output json

aws rds describe-db-instances \
  --db-instance-identifier gtn-paladines-egipcios-db \
  --query "DBInstances[0].{Public:PubliclyAccessible,Encrypted:StorageEncrypted,MultiAZ:MultiAZ,Backup:BackupRetentionPeriod,DeletionProtection:DeletionProtection}" \
  --output table

aws elbv2 describe-load-balancers --names gtn-paladines-egipcios-alb \
  --query "LoadBalancers[0].{Scheme:Scheme,DNS:DNSName}" --output table

aws elbv2 describe-listeners --load-balancer-arn <alb-arn> \
  --query "Listeners[].{Port:Port,Protocol:Protocol}" --output table

aws iam get-instance-profile --instance-profile-name LabInstanceProfile \
  --query "InstanceProfile.Roles[].{Role:RoleName}" --output table

aws logs describe-log-groups --query "logGroups[].logGroupName" --output table
aws ec2 describe-flow-logs --query "FlowLogs[].{Id:FlowLogId,Status:FlowLogStatus}" --output table
aws cloudtrail describe-trails --query "trailList[].Name" --output table
```

Comprobaciones manuales:

- `curl -sI http://<UrlApp>/` debe mostrar las cabeceras de seguridad después del #19; antes del arreglo no las tiene.
- `curl -sI https://<UrlApp>/` debe responder 200 y redirigir desde HTTP.
- Desde fuera de `MiIP`, `curl http://<Ec2IpPublica>:8080` debe fallar; desde `MiIP`, Jenkins debe pedir autenticación.
- Revisar en Jenkins `Manage Jenkins → Security` que anonymous no tenga permisos de administración y que la autorización sea por matriz.
- Confirmar que `rds.force_ssl` está en 1 y que la app usa `sslmode=verify-full`.

---

## 9. Checklist de cierre

- [x] 22 hallazgos identificados.
- [x] Cada hallazgo tiene severidad, evidencia, responsable, remediación y estado.
- [x] 5 altos, 10 medios y 7 bajos contabilizados.
- [x] Riesgos aceptados documentados con justificación.
- [x] Buenas prácticas encontradas documentadas.
- [x] Plan de remediación priorizado para el #19.
- [x] Sin contraseñas, tokens ni claves reales en el documento.
- [x] Evidencia del #18 enlazada desde `evidencias/hito-4/entregable-18-auditoria/README.md`.
- [x] Verificación en vivo de RDS, ALB y controles de la app después del despliegue del #19.

---

## 10. Control de cambios

| Versión | Fecha | Cambio | Autor |
|---|---|---|---|
| 1.0 | 2026-12-08 | Auditoría estática inicial con 22 hallazgos y plan para #19. | Samuel Gómez Giraldo |
| — | Pendiente | Anexar resultados de la verificación en vivo y marcar hallazgos resueltos en #19. | Samuel Gómez Giraldo |

---

## 11. Estado tras el PR del entregable 19

La tabla detallada con los 22 hallazgos está en
[`evidencias/hito-4/entregable-19-fixes/README.md`](../../hito-4/entregable-19-fixes/README.md).

Resumen:

- **Resueltos:** H-03, H-06, H-07, H-13, H-15, H-16, H-18, H-21 y H-22.
- **Mitigados:** H-02, H-04, H-05, H-09, H-10 y H-12.
- **Aceptados:** H-01, H-08, H-11, H-14, H-17, H-19 y H-20.

El código del #19 quedó en el [PR #44](https://github.com/juisazar/gtn-proyecto-PaladinesEgipcios/pull/44) (mergeado). La verificación en vivo se hizo el **2026-12-10**; la salida está en `aws-verificacion.txt` y en el README del entregable.
