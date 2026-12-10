// Pipeline de despliegue automatico (Lab 04 / entregable 17).
// Corre en Jenkins instalado en la EC2 del proyecto (parametro InstalarJenkins = si en iac/main.yaml).
// Cada 2 minutos revisa el repositorio; si hay commits nuevos en la rama del job:
// valida la IaC, construye la imagen, actualiza el esquema en RDS, reemplaza el contenedor
// y verifica que la app responda en el puerto 80.
pipeline {
  agent any

  options {
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '15'))
    timeout(time: 20, unit: 'MINUTES')
  }

  // Revisa GitHub cada ~2 min. Se usa polling (y no webhook) porque el puerto 8080
  // solo esta abierto para MiIP: GitHub no puede llamar a Jenkins (ver docs/decisiones.md).
  triggers {
    pollSCM('H/2 * * * *')
  }

  environment {
    // Copia del .env creada por el UserData; solo la puede leer el usuario jenkins
    ENV_FILE = '/var/lib/jenkins/gtn.env'
    // Mismo nombre de proyecto ("app") que usa el UserData, para reemplazar el mismo contenedor
    COMPOSE  = 'docker compose -p app -f app/docker-compose.aws.yml --env-file /var/lib/jenkins/gtn.env'
  }

  stages {
    stage('Validar IaC') {
      steps {
        sh '''
          python3 -m venv .venv
          .venv/bin/pip install --quiet --upgrade cfn-lint
          .venv/bin/cfn-lint iac/*.yaml
        '''
      }
    }

    stage('Auditar dependencias') {
      steps {
        sh '''
          python3 -m venv .venv-audit
          .venv-audit/bin/pip install --quiet pip-audit
          .venv-audit/bin/pip-audit -r app/requirements.txt
        '''
      }
    }

    stage('Construir imagen') {
      steps {
        sh '$COMPOSE build'
      }
    }

    stage('Actualizar esquema en RDS') {
      steps {
        // schema.sql es idempotente (IF NOT EXISTS): se puede aplicar en cada despliegue
        sh '''
          set -a; . "$ENV_FILE"; set +a
          docker run --rm -v "$WORKSPACE/app/db/schema.sql:/schema.sql:ro" postgres:18-alpine \
            psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 -q -f /schema.sql
        '''
      }
    }

    stage('Desplegar') {
      steps {
        sh '$COMPOSE up -d'
      }
    }

    stage('Verificar puerto 80') {
      steps {
        sh '''
          for i in $(seq 1 30); do
            if curl -fs http://localhost/health && curl -fs http://localhost/ready; then
              echo ""
              echo "App respondiendo en el puerto 80"
              exit 0
            fi
            sleep 3
          done
          echo "La app no respondio en el puerto 80"
          $COMPOSE logs --tail 50 app
          exit 1
        '''
      }
    }
  }

  post {
    success {
      echo "Despliegue #${env.BUILD_NUMBER} OK (commit ${env.GIT_COMMIT})"
    }
    failure {
      echo 'Pipeline fallo: revisar la etapa en rojo y su log'
    }
    always {
      sh 'docker image prune -f || true'
    }
  }
}
