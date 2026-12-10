# Decisiones de arquitectura — Proyecto 09 · Reservas de laboratorios

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Equipo | Paladines Egipcios — Miguel Angel Galvis, Juan Diego Isaza, Samuel Gómez |
| Fecha | 2026-12-10 |
| Versión | 2.0 |
| Estado | Implementado y verificado en AWS. Stack `gtn-paladines-egipcios` en `CREATE_COMPLETE`; `/health` y `/ready` en 200. |
| Documentos relacionados | `docs/api.md`, `docs/costos.md`, `docs/arquitectura.png`, `iac/`, `Jenkinsfile`, `evidencias/` |

---

## 1. Contexto y alcance

El proyecto resuelve la reserva de laboratorios de cómputo con tres actores:
docente (reserva, mueve y cancela), estudiante (consulta disponibilidad) y
administrador (gestiona salas, reglas y alertas). El sistema debe evitar la
doble reserva, notificar las reservas de última hora y operar con un
presupuesto objetivo de **USD 12/mes**.

Restricciones que condicionan el diseño:

- Aplicación en contenedor y API Flask + PostgreSQL.
- Todo el entorno debe poder reproducirse con CloudFormation.
- Sin doble reserva, con prueba de concurrencia.
- Presupuesto mensual ≤ USD 12, con una región (`us-east-1`).

Este documento registra las decisiones, las alternativas descartadas y la
revisión contra los seis pilares del AWS Well-Architected Framework. El
diagrama objetivo está en `docs/arquitectura.png` y su fuente editable en
`docs/arquitectura.svg`.

---

## 2. Arquitectura en una vista

![Arquitectura AWS del proyecto 09](arquitectura.png)

**Flujo principal:** usuario → ALB (2 AZ) → EC2 con Docker/gunicorn →
RDS PostgreSQL en subred privada. La aplicación publica alertas en SNS y
escribe logs en CloudWatch. No hay NAT Gateway: la EC2 vive en una subred
pública con Security Groups encadenados y la base de datos queda aislada.

| Capa | Componente | Configuración | Responsabilidad |
|---|---|---|---|
| Entrada | Application Load Balancer | Internet-facing, 2 AZ, HTTP :80 (HTTPS con ACM pendiente) | Health checks `/health` y `/ready`, reparto entre AZ, punto único de entrada |
| Cómputo | EC2 `t3.micro` | Amazon Linux 2023, Docker, gunicorn `:8000` | API Flask, UI estática y Jenkins opcional en la misma instancia |
| Datos | RDS PostgreSQL 16.16 `db.t3.micro` | 20 GB gp3, Single-AZ, cifrado, subred privada | Salas, usuarios, reservas y notificaciones |
| Notificaciones | Amazon SNS | Topic + suscripción email del admin | Alerta de reservas con menos de 24 h |
| Observabilidad | CloudWatch Logs | Retención corta, ~1 GB/mes | Logs de gunicorn y de la aplicación |
| Red | VPC `10.0.0.0/16` | 2 AZ, 4 subredes, SG encadenados, sin NAT | Aislamiento y control de tráfico este-oeste |
| IaC | CloudFormation en un solo template | `iac/main.yaml` con capas lógicas (red, datos, cómputo) | Reproducir y destruir el entorno con un solo comando |
| CI/CD | Jenkins (opcional) | Pipeline en la EC2 con `InstalarJenkins=si` | `cfn-lint`, build de la imagen y despliegue |

> En el Laboratorio 02 se publicó el puerto 80 para acceso directo a la EC2. En la arquitectura con ALB, el contenedor se publica en **8000** (`APP_PORT=8000`) y el ALB es el único que puede alcanzarlo; el puerto 80 queda solo en el listener público del balanceador.

---

## 3. Decisiones

Cada fila incluye la alternativa descartada y el motivo concreto del descarte,
que es el criterio de cierre del entregable.

| # | Decisión | Alternativas descartadas | Elegida | Por qué se descartaron las alternativas | Pilar(es) |
|---|---|---|---|---|---|
| 1 | Plataforma de cómputo | ECS Fargate; AWS Lambda | EC2 `t3.micro` con Docker | Fargate no tiene free tier y sube el costo; Lambda no encaja con Flask + PostgreSQL ni con procesos largos, y añade cold starts. La EC2 permite reutilizar la instancia para Jenkins. | Costos, excelencia operativa |
| 2 | Base de datos | DynamoDB; SQLite | RDS PostgreSQL | El modelo es relacional y la no duplicidad se garantiza con `EXCLUDE USING gist`; DynamoDB no ofrece esa restricción de rango y obligaría a reescribir el modelo. SQLite no soporta concurrencia multiusuario ni backups gestionados. | Fiabilidad, seguridad |
| 3 | Red | NAT Gateway con EC2 privada; una sola subred | VPC 2 AZ, 4 subredes, EC2 pública con SG restringido, RDS privada | El NAT cuesta ~USD 32/mes y rompe el límite de 12; una sola subred pierde aislamiento y no permite que el ALB cubra 2 AZ. Se compensa con SG encadenados, SSH solo desde la IP del administrador y sin exponer 8000/5432. | Costos, seguridad |
| 4 | Punto de entrada | Nginx o Elastic IP directo a la EC2; API Gateway | ALB internet-facing | Nginx en la EC2 es un punto único, sin health checks ni reparto entre AZ; API Gateway añade costo y latencia para un monolito. El ALB da health checks y desacople del cómputo. | Fiabilidad, excelencia operativa |
| 5 | Notificaciones | SES; webhook propio | SNS con suscripción email | SES exige verificar dominio y salir del sandbox; un webhook propio requiere otro servicio. SNS es pub/sub, se integra con boto3 y el correo se suscribe sin infraestructura adicional. | Excelencia operativa, costos |
| 6 | Concurrencia | `SELECT` + `INSERT` en Python; lock en Redis | Constraint `EXCLUDE` en PostgreSQL | El chequeo en la aplicación tiene condición de carrera entre dos requests; Redis añade un componente y un punto de fallo. La constraint es atómica y la API traduce la violación a `409 reservation_overlap`. | Fiabilidad |
| 7 | Empaquetado | Python + venv en la EC2; AMI a medida | Docker + gunicorn | La instalación directa depende del host y complica el rollback; una AMI a medida es lenta de construir y mantener. Docker da paridad local/AWS y despliegue reproducible. | Excelencia operativa |
| 8 | Infraestructura como código | Terraform; AWS CDK | CloudFormation en capas | Terraform y CDK agregan toolchain y estado externo; el curso exige CloudFormation YAML y el CI ya corre `cfn-lint`. | Excelencia operativa, sostenibilidad |
| 9 | CI/CD | GitHub Actions; despliegue manual | Jenkins en la EC2 | Actions es más simple pero no cumple el laboratorio; el despliegue manual no es reproducible. Jenkins en la misma EC2 evita una instancia adicional y su costo. | Excelencia operativa, costos |
| 10 | Autenticación | JWT; OAuth externo | Sesión Flask + CSRF | JWT obliga a gestionar expiración, rotación y almacenamiento en el cliente; OAuth añade un proveedor. La cookie HttpOnly con CSRF es suficiente para un monolito same-origin. | Seguridad |
| 11 | Interfaz | React/Vue con build; SSR | HTML/CSS/JS estático | Un framework exige Node, build y más superficie de ataque; el prototipo estático es same-origin, rápido y suficiente para las historias. | Eficiencia, sostenibilidad |
| 12 | Operación y costos | 24/7; Auto Scaling | Encendido por sesiones y destrucción del stack | 24/7 cuesta USD 58.86 y Auto Scaling no se justifica con la carga del laboratorio. Por sesiones baja a USD 11.39; el riesgo de indisponibilidad se mitiga con demo programada y snapshots. | Costos, sostenibilidad |
| 13 | Alta disponibilidad de datos | RDS Multi-AZ; réplica de lectura | RDS Single-AZ con backups | Multi-AZ duplica el costo de RDS y excede el presupuesto; una réplica no aporta para la carga. Se acepta el riesgo con backups automáticos y snapshots. | Fiabilidad, costos |
| 14 | Observabilidad | ELK/OpenSearch; APM de terceros | CloudWatch Logs | ELK requiere instancias y almacenamiento; un APM externo añade costo. CloudWatch es nativo, con ~1 GB/mes (USD 0.50) y retención corta. | Excelencia operativa, costos |

### 3.1 Detalle de las decisiones críticas

**Red y costo (decisiones 3, 4 y 12).** La restricción de USD 12/mes es la que más
condiciona la arquitectura. Un NAT Gateway cuesta más que el presupuesto
completo, así que la EC2 queda en subred pública con un Security Group que solo
acepta 8000 desde el ALB y 22 desde la IP del administrador. La base de datos sí
queda en subred privada, sin ruta a Internet. Es un intercambio consciente:
menos aislamiento para la EC2, compensado con SG encadenados y auditoría en el
Lab 06. Si el presupuesto cambiara, la evolución natural es mover la EC2 a la
subred privada y agregar NAT.

**Concurrencia (decisión 6).** La garantía de no doble reserva no depende de un
`SELECT` previo en Python. PostgreSQL tiene una constraint de exclusión sobre
`room_id` y el rango `[inicio, fin)` para reservas activas. Dos transacciones
simultáneas no pueden insertar la misma franja: una gana y la otra recibe
`ExclusionViolation`, que la API convierte en `409`. La prueba oficial son dos
`POST` simultáneos y el script `tests/concurrencia.sh` del entregable #16.

**Operación y disponibilidad (decisiones 9, 12 y 13).** El stack se enciende para las
sesiones de trabajo y se destruye al terminar, conservando snapshots. El ALB no
se puede detener, por eso la única forma de dejar de pagarlo es eliminar el
stack. Jenkins corre en la misma EC2 para no sumar otra instancia. La
disponibilidad 24/7 no es un requisito del laboratorio; el riesgo se documenta y
se mitiga con una demo programada.

---

## 4. Revisión de los 6 pilares (Well-Architected)

| Pilar | Cómo lo cumple el diseño | Riesgo detectado | Mitigación / acción |
|---|---|---|---|
| Excelencia operativa | Todo el entorno en CloudFormation, pipeline Jenkins opcional, health checks `/health` y `/ready`, logs en CloudWatch y runbook en `iac/README.md`. | Jenkins en la misma EC2 es punto único; un fallo de la instancia detiene el despliegue. | Pipeline versionado en el repo, stack recreable con un comando y despliegue manual documentado como respaldo. |
| Seguridad | SG encadenados (ALB → app → DB), RDS sin acceso público, contraseñas con hash, cookies HttpOnly, CSRF y SSH solo desde la IP del administrador. | El laboratorio usa HTTP sin TLS; la EC2 está en subred pública. | HTTPS con ACM antes de producción (nota en el diagrama); SG restringidos, sin 8000/5432 abiertos y auditoría del Lab 06 con hallazgos y responsables. |
| Fiabilidad | ALB con health checks, backups automáticos de RDS, snapshots y stack reproducible; la constraint de exclusión protege la integridad. | RDS y EC2 en una sola AZ; no hay failover automático. | Backups y snapshots; reconstrucción del stack; la prueba de concurrencia valida la integridad aunque haya fallos. |
| Eficiencia de rendimiento | gunicorn con workers/threads, consultas parametrizadas con índices, paginación en los listados y disponibilidad agregada por franjas. | `t3.micro` y `db.t3.micro` son el mínimo; picos de laboratorio pueden saturar. | Prueba de carga y right-sizing; el ALB permite escalar el cómputo más adelante sin cambiar la entrada. |
| Optimización de costos | Sin NAT, gp3 de 20 GB, Single-AZ, SNS, retención corta de logs y apagado por sesiones (USD 11.39 vs 58.86). | El ALB cobra 24/7 y el presupuesto depende de apagar/destruir el stack. | Calendario de sesiones, `delete-stack` al terminar, snapshots para conservar datos y revisión con Cost Explorer (#21). |
| Sostenibilidad | Right-sizing, contenedores livianos, apagado de recursos y retención corta de logs. | Recursos encendidos sin uso entre sesiones. | Destruir el stack fuera de sesiones; evitar NAT y servicios administrados innecesarios. |

---

## 5. Riesgos aceptados y pendientes

| Riesgo | Impacto | Mitigación | Responsable / entregable |
|---|---|---|---|
| HTTP sin TLS en el laboratorio | Credenciales y sesión viajan sin cifrar. | TLS con ACM y redirección 443 antes de producción. | #14 / #18 |
| EC2 en subred pública sin NAT | Mayor superficie expuesta. | SG encadenados, SSH solo IP admin, puertos 8000/5432 cerrados. | #10 / #18 |
| RDS Single-AZ | Caída de la AZ deja la base sin servicio. | Backups automáticos, snapshots y reconstrucción del stack. | #12 / #22 |
| Jenkins en la misma EC2 | Si la instancia falla, no hay despliegue automático. | Pipeline versionado y despliegue manual documentado. | #17 |
| Presupuesto depende de apagar/destruir | Costo real mayor a USD 12 si se deja encendido. | Calendario, `delete-stack`, alarmas de Cost Explorer. | #21 |
| Suscripción de SNS requiere confirmar el correo | La alerta no llega hasta confirmar. | Documentar el paso en `iac/README.md` y en la demo. | #13 / #23 |

---

## 6. Trazabilidad: historias → arquitectura

| Historia | Necesidad | Componente / decisión |
|---|---|---|
| HU-01 Reservar sin choques | Crear reserva validando reglas y solapes | API Flask en EC2 + RDS + constraint `EXCLUDE` (decisión 6) |
| HU-02 Cancelar o mover | Conservar la reserva y liberar la franja | API + RDS; el movimiento mantiene el ID |
| HU-03 Administrar salas y reglas | CRUD de salas y mínimos por sala | RDS + endpoints de admin |
| HU-04 Consultar disponibilidad | Grilla semanal pública sin datos personales | UI estática + `GET /api/availability` |
| HU-05 Alertar última hora | Correo al admin si faltan < 24 h | SNS + suscripción email (decisión 5) |
| HU-06 Evitar doble reserva | Garantía atómica ante concurrencia | Constraint de exclusión en PostgreSQL (decisión 6) |
| HU-07 Autenticación y roles | Sesión, CSRF y permisos por rol | Cookie HttpOnly + CSRF + tabla `users` (decisión 10) |
| HU-08 Infraestructura reproducible | Crear/destruir todo el entorno | CloudFormation en capas (decisión 8) |
| HU-09 Pipeline CI/CD | Validar y desplegar en cada push | Jenkins en la EC2 (decisión 9) |
| HU-10 Costos ≤ USD 12 | Operar dentro del presupuesto | Sin NAT, Single-AZ, apagado por sesiones (decisión 12) |
| HU-11 Auditoría de seguridad | Revisar permisos y hallazgos | Lab 06 + SG encadenados + IAM mínimo |
| HU-12 Documentación y demo | Explicar y reproducir la arquitectura | README final + `docs/decisiones.md` + `docs/arquitectura.png` + evidencias |

---

## 7. Cómo se reproduce

**Local:**

```bash
cd app
docker compose up --build
```

Abrir `http://localhost:8000/` (redirige al prototipo de la interfaz).

**AWS (stack completo):**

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

Validar las plantillas antes de cada PR:

```bash
cfn-lint iac/*.yaml
```

**Verificación mínima:**

- `GET /health` responde `200` con `status: ok`.
- `GET /ready` responde `200` con `database: ok`.
- Dos reservas simultáneas de la misma franja devuelven `[201, 409]`.
- El correo de última hora llega al admin tras confirmar la suscripción SNS.

---

## 8. Control de cambios

| Versión | Fecha | Cambio | Autor |
|---|---|---|---|
| 1.0 | 2026-12-05 | Diagrama objetivo y decisiones iniciales con los 6 pilares. | Samuel Gómez Giraldo |
| 2.0 | 2026-12-10 | Estado final: stack recreado y verificado, costos reales, seguridad y evidencias enlazadas. | Equipo Paladines Egipcios |
