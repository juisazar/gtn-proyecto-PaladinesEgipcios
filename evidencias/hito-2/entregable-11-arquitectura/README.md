# Entregable 11 — Arquitectura y decisiones (Nota 2)

| Campo | Valor |
|---|---|
| Integrante | Samuel Gómez Giraldo |
| Proyecto | 09 — Reservas de laboratorios |
| Fecha | 2026-12-05 |
| Dependencias | #4 (costos, mergeado) y #10 (red, pendiente) |

## Entregables

| Archivo | Contenido |
|---|---|
| [`docs/arquitectura.png`](../../../docs/arquitectura.png) | Diagrama de arquitectura objetivo (3600 × 2300, exportado a 2x). |
| [`docs/arquitectura.svg`](../../../docs/arquitectura.svg) | Fuente editable del diagrama. |
| [`docs/decisiones.md`](../../../docs/decisiones.md) | Decisiones con alternativas descartadas, revisión de los 6 pilares, riesgos y trazabilidad. |
| [`README.md`](../../../README.md) | Diagrama y resumen de decisiones en la ficha del proyecto. |

## Qué cubre

- **14 decisiones** de arquitectura (cómputo, datos, red, entrada, notificaciones,
  concurrencia, empaquetado, IaC, CI/CD, autenticación, UI, costos, alta
  disponibilidad y observabilidad). Cada una indica la alternativa descartada y
  el motivo del descarte.
- **Revisión de los 6 pilares** del Well-Architected Framework: cómo lo cumple,
  riesgo detectado y mitigación.
- **Riesgos aceptados** con responsable y entregable asociado.
- **Trazabilidad HU-01 a HU-12** contra los componentes de la arquitectura.
- **Diagrama** con VPC de 2 AZ, 4 subredes, SG encadenados, ALB, EC2 con Docker,
  RDS privada, SNS, CloudWatch y la decisión explícita de no usar NAT.

## Verificación realizada

- [x] El diagrama se genera desde `docs/arquitectura.svg` y abre a 3600 × 2300 px.
- [x] Coincide con `docs/costos.md`: EC2 pública, RDS privada, Single-AZ, ALB,
      SNS, sin NAT y presupuesto de USD 11.39 con apagado por sesiones.
- [x] Las 14 decisiones tienen alternativa descartada y justificación.
- [x] Los 6 pilares tienen riesgo y mitigación, sin filas vacías.
- [x] El README muestra el diagrama y el resumen de decisiones.
- [x] No se modificó el código de la aplicación ni las plantillas de IaC.

## Estado

El diagrama es la **arquitectura objetivo**. Cuando se mergeen `iac/red.yaml`
(#10), `iac/datos.yaml` (#12) e `iac/computo.yaml` (#14) se actualizan los
nombres/CIDR si cambian y se vuelve a exportar el PNG en el mismo PR.

## Cómo revisarlo

- Abrir `docs/arquitectura.png` o el visor de imágenes del IDE.
- Ver `docs/decisiones.md` renderizado en GitHub o en la vista previa de Markdown.
- El fuente `docs/arquitectura.svg` se puede editar en draw.io, Inkscape o VS Code.
