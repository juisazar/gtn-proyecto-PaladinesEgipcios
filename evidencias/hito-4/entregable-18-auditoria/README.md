# Entregable 18 — Auditoría de seguridad (Lab 06)

| Campo | Valor |
|---|---|
| Proyecto | 09 · Reservas de laboratorios |
| Integrante | Samuel Gómez Giraldo |
| Fecha | 2026-12-08 |
| Dependencias | #14 (EC2 + ALB) y #17 (Jenkins + Lab 04), ambas mergeadas |
| Documento principal | [`evidencias/labs/lab06/lab06.md`](../../labs/lab06/lab06.md) |

## Qué se entregó

La auditoría completa está en
[`evidencias/labs/lab06/lab06.md`](../../labs/lab06/lab06.md). Incluye:

- **22 hallazgos** con severidad, evidencia, responsable, remediación y estado.
- **5 altos, 10 medios y 7 bajos**.
- Detalle de los cinco hallazgos de severidad alta.
- Riesgos aceptados del laboratorio (HTTP, Single-AZ, sin NAT, polling de Jenkins,
  usuarios demo, destrucción del stack).
- Buenas prácticas encontradas (SG encadenados, RDS privada/cifrada, IMDSv2,
  contenedor no-root, CSRF, hash de contraseñas, SQL parametrizado, secretos fuera
  del repo).
- Plan de remediación priorizado para el **entregable #19**.
- Comandos de verificación en vivo para la próxima sesión de AWS.

## Hallazgos altos

| ID | Hallazgo | Responsable |
|---|---|---|
| H-01 | ALB solo HTTP, sin TLS ni cookie `Secure` | Juan Diego |
| H-02 | Contraseña de RDS y credenciales demo en UserData/archivos de la EC2 | Juan Diego |
| H-03 | La app usa el usuario maestro de RDS | Juan Diego |
| H-04 | Jenkins en el grupo `docker` (root efectivo en la EC2) | Juan Diego |
| H-05 | `LabInstanceProfile` amplio en vez de un rol de mínimo privilegio | Juan Diego |

## Verificación realizada

- [x] Revisión de `iac/main.yaml`, `Jenkinsfile`, `app/src/`, `Dockerfile`,
  `docker-compose.aws.yml`, `requirements.txt`, `.env.example` y `.gitignore`.
- [x] Revisión de las evidencias del #14 y del #17.
- [x] Cada hallazgo tiene un responsable asignado.
- [x] Conteo de severidades verificado.
- [x] Sin contraseñas, tokens ni claves reales en el documento.
- [x] Enlaces relativos comprobados.

## Pendiente

- Verificación en vivo de IAM, SG, RDS, ALB, Jenkins y logs después de redesplegar.
  El stack de AWS se destruye al terminar cada sesión y en esta máquina no hay
  credenciales ni AWS CLI.

El PR del **#19** debe usar esta tabla como entrada y marcar cada hallazgo como
`Resuelto`, `Mitigado` o `Aceptado`, con la evidencia correspondiente.
