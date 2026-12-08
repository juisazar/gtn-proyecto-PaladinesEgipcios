# Entregable 12 — Capa de datos (RDS + SNS)

- RDS PostgreSQL 18,3, db.t3.micro, cifrado, subred privada, sin acceso público; solo acepta 5432 desde sg-app
- SNS `gtn-paladines-egipcios-alertas` con suscripción por correo confirmada y mensaje de prueba recibido
- Contraseña de la BD como parámetro NoEcho (no está en el repo) · Creación: 9 min · Destrucción: 6 min

![create](e12-create-complete.png)
![outputs](e12-outputs.png)
![rds](e12-rds-conectividad.png)
![cifrado](e12-rds-cifrado.png)
![sns](e12-sns-suscripcion.png)
![correo](e12-correo-alerta.png)