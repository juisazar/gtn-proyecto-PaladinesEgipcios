# Lab 03 — App en contenedor sobre EC2

Dockerfile versionado en `app/Dockerfile` (python:3.12-slim, usuario sin privilegios, gunicorn, healthcheck).
Se levanta con `docker compose up -d --build` usando `APP_PORT=80` en `.env`.

![docker ps](lab03-docker-ps.png)