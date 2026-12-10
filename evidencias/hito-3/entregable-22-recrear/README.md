# Entregable 22 — Recreación del stack desde cero

**Integrante:** Juan Diego Isaza (autorizado para esta sesión)  
**Fecha:** 2026-12-10  
**Región:** us-east-1

## Resultado

- Stack: `gtn-paladines-egipcios`
- Estado final: `CREATE_COMPLETE`
- Recreación desde cero: **616.7 segundos (10 min 16.7 s)**
- Comando de recreación: un solo `aws cloudformation deploy`
- URL: `http://gtn-paladines-egipcios-alb-1858925789.us-east-1.elb.amazonaws.com`
- `/health`: 200
- `/ready`: 200, base de datos OK
- Target Group: `healthy`

## Comando usado

~~~bash
aws cloudformation deploy   --template-file iac/main.yaml   --stack-name gtn-paladines-egipcios   --capabilities CAPABILITY_NAMED_IAM   --parameter-overrides     MiIP=38.51.247.200/32     DBPassword=<oculta>     AdminEmail=mgalvist@unal.edu.co     DBEngineVersion=16.16     RamaGit=main     InstalarJenkins=no
~~~

La contraseña de RDS no se escribe en el repositorio.

## Evidencia

- `recreacion.txt`: salida del comando, tiempos, outputs y verificación.
- `/health` y `/ready` verificados por el ALB después de la recreación.

## Notas

- La destrucción se hizo antes de la recreación. El `delete_seconds=4.8` corresponde al comando de espera cuando el stack ya estaba eliminado; no se usa como tiempo representativo de borrado.
- El dato cronometrado principal es la **recreación desde cero: 616.7 s**.
- El stack se deja arriba para poder completar el #21 con Cost Explorer.
- No se modificó código de la aplicación.
