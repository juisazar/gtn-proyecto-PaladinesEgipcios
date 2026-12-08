# Entregable 14 — Cómputo: EC2 + ALB

- La EC2 (Amazon Linux 2023, t3.micro) se configura sola con UserData: instala Docker, carga el esquema en RDS, levanta la app con `app/docker-compose.aws.yml` y crea los usuarios demo (log: `/var/log/gtn-userdata.log`).
- Flujo: internet → ALB en 2 AZ (puerto 80) → Target Group (health check `/health`) → EC2 puerto 80 → RDS PostgreSQL (subred privada).
- La app usa el rol `LabInstanceProfile` para publicar en SNS (sin access keys).
- Creación del stack: 11 min · App lista: ~4 min después · Destrucción: 7 min. El stack se destruye al terminar cada sesión, por eso la URL cambia.

## Pruebas en AWS
| Prueba | Resultado |
|---|---|
| `/health` y `/ready` por el ALB | `status: ok` y `database: ok` (conectada a RDS) |
| Target Group | EC2 en estado *healthy* |
| Concurrencia contra el ALB ([concurrencia-aws.txt](concurrencia-aws.txt)) | POST 1 → 201, POST 2 → 409, una sola reserva activa |
| Alerta de última hora (HU-05) | Notificación `sent` en RDS y correo recibido |

La interfaz aún usa datos falsos (prototipo del entregable 6); se conecta a la API en el entregable 15.

![create](e14-create-complete.png)
![outputs](e14-outputs.png)
![target](e14-target-healthy.png)
![ready](e14-ready-alb.png)
![log](e14-userdata-log.png)
![concurrencia y notificación](e14-notificacion-sent.png)
![correo](e14-correo-ultima-hora.png)
![interfaz](e14-interfaz-alb.png) 