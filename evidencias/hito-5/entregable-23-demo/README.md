# Entregable 23 — Demo final

## Última verificación registrada (2026-12-10)

| Campo | Valor |
|---|---|
| Stack | `gtn-paladines-egipcios` |
| Estado | `CREATE_COMPLETE` |
| Región | `us-east-1` |
| URL | http://gtn-paladines-egipcios-alb-1858925789.us-east-1.elb.amazonaws.com |
| `/health` | 200 `{"service":"gtn-reservas","status":"ok","version":"1.1"}` |
| `/ready` | 200 `{"database":"ok","status":"ready"}` |
| Target Group | `healthy` |

> El stack se destruye al terminar cada sesión. Antes de la demo, recrearlo con el comando de `iac/README.md`; la URL del ALB cambia al recrear, así que hay que tomar el Output `UrlApp`. Si la URL no responde, el stack está apagado.

## Flujo de la demo

1. **Login** con un usuario demo.
2. **Crear** una reserva válida.
3. **Mover** la reserva a otra franja.
4. **Cancelar** la reserva.
5. **Solape:** dos reservas simultáneas de la misma franja → `201` y `409`.
6. **Rate limit:** intentos de login repetidos → `429`.
7. **SNS:** reserva con menos de 24 h → correo al admin.

## Evidencias

- Login, crear, mover y cancelar: [`../../hito-2/entregable-15-ui/`](../../hito-2/entregable-15-ui/)
- Stack, ALB y concurrencia: [`../../hito-3/entregable-14-computo/`](../../hito-3/entregable-14-computo/)
- Controles de seguridad y rate limit: [`../../hito-4/entregable-19-fixes/`](../../hito-4/entregable-19-fixes/)
- Costos reales: [`../../hito-4/entregable-21-costos-reales/`](../../hito-4/entregable-21-costos-reales/)
- Recreación del stack: [`../../hito-3/entregable-22-recrear/`](../../hito-3/entregable-22-recrear/)

## Verificación rápida

~~~bash
URL=$(aws cloudformation describe-stacks --stack-name gtn-paladines-egipcios --query "Stacks[0].Outputs[?OutputKey=='UrlApp'].OutputValue" --output text)
curl "$URL/health"
curl "$URL/ready"
~~~

## Nota

No se grabó video ni guion. La demo se hace en vivo con este checklist y las capturas enlazadas.
