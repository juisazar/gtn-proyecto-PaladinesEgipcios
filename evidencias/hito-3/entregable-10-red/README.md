# Entregable 10 — Capa de red (CloudFormation)

- Plantilla: `iac/main.yaml` · Validación: `cfn-lint` sin errores
- Stack: gtn-paladines-egipcios · Creación: 48 s · Destrucción: 35 s
- Sin NAT Gateway: RDS en subred privada sin salida a internet (ahorro ≈ 32 USD/mes)

![create](e10-create-complete.png)
![recursos](e10-recursos.png)
![outputs](e10-outputs.png)
![sg](e10-sg-app.png)