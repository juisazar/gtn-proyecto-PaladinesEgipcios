# Lab 02 — EC2 y puertos

**Instancia:** t3.micro, Amazon Linux 2023, us-east-1 · **URL:** http://98.80.118.216/health (la instancia se detiene al terminar cada sesión)

![health](lab02-navegador-health.png)
![ready](lab02-navegador-ready.png)

## ¿Por qué el Security Group solo abre lo necesario?

| Puerto | Origen | Motivo |
|---|---|---|
| 80 | 0.0.0.0/0 | Es el único puerto que usan los usuarios para entrar a la app |
| 22 | Solo mi IP | Administración por SSH; nadie más puede intentar conectarse |
| 8000 | Cerrado | Gunicorn escucha dentro del contenedor; Docker lo publica en el 80 |
| 5432 | Cerrado | PostgreSQL solo se usa dentro de la red interna de Docker |

![sg](lab02-security-group.png)
![tags](lab02-instancia-tags.png)