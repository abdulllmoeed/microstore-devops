// CI/CD pipeline for MicroStore. Stages run in order; a failed stage stops all later ones.
def SERVICES = ['frontend', 'product-service', 'order-service']

pipeline {
    agent any

    triggers { githubPush() }   // started by the GitHub webhook

    parameters {
        booleanParam(name: 'CLEANUP', defaultValue: true,
                     description: 'Remove the deployment, monitoring and images at the end')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '30',
               description: 'Time to inspect the application and dashboards before cleanup')
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        skipDefaultCheckout()
        buildDiscarder(logRotator(numToKeepStr: '15'))
        timeout(time: 3, unit: 'HOURS')
    }

    environment {
        PIP_CACHE_DIR = "${WORKSPACE}/.pip-cache"
        PYTHONDONTWRITEBYTECODE = '1'
    }

    stages {
        stage('1. Code Fetch') {
            steps {
                script {
                    def scmInfo = checkout scm
                    env.BRANCH = scmInfo.GIT_BRANCH.replaceFirst('origin/', '')
                    env.REPO_URL = scmInfo.GIT_URL
                    env.SHORT_COMMIT = scmInfo.GIT_COMMIT.take(7)
                    env.COMMIT_MESSAGE = sh(script: 'git log -1 --pretty=%s', returnStdout: true).trim()
                    env.IMAGE_TAG = "${env.BUILD_NUMBER}-${env.SHORT_COMMIT}"
                    env.APP_VERSION = "${readFile('VERSION').trim()}-build${env.BUILD_NUMBER}"
                    currentBuild.description = "${env.APP_VERSION}: ${env.COMMIT_MESSAGE}"
                }
                sh '''
                    echo "Repository : $REPO_URL"
                    echo "Branch     : $BRANCH"
                    echo "Commit     : $(git log -1 --pretty='%h by %an, %ad')"
                    echo "Message    : $COMMIT_MESSAGE"
                    echo "Checkout   : OK, $(git ls-files | wc -l) files, $(git status --porcelain --untracked-files=no | wc -l) modified"
                '''
            }
        }

        stage('2. Code Build') {
            steps {
                script {
                    docker.image('python:3.12-slim').inside('-e HOME=/tmp') {
                        def builds = SERVICES.collectEntries { service ->
                            [(service): {
                                sh """
                                    cd services/${service}
                                    python -m venv --clear .venv
                                    .venv/bin/pip install -q --disable-pip-version-check -r requirements.txt -r ../requirements-test.txt
                                    .venv/bin/pip check
                                    python -c "import ast, sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]" app.py ../common/*.py
                                    echo "${service}: build OK"
                                """
                            }]
                        }
                        builds.failFast = true
                        parallel builds
                    }
                }
            }
        }

        stage('3. Unit Tests') {
            steps {
                script {
                    def net = "unit-${env.BUILD_NUMBER}"
                    sh "docker network create ${net}"
                    try {
                        docker.image('postgres:17-alpine').withRun("--network ${net} --network-alias db -e POSTGRES_PASSWORD=test -e POSTGRES_DB=test") { db ->
                            sh "timeout 60 sh -c 'until docker exec ${db.id} pg_isready -q -h 127.0.0.1 -U postgres; do sleep 1; done'"
                            docker.image('python:3.12-slim').inside("--network ${net} -e HOME=/tmp -e DATABASE_URL=postgresql://postgres:test@db/test -e PYTHONPATH=${env.WORKSPACE}/services/common") {
                                parallel SERVICES.collectEntries { service ->
                                    [(service): {
                                        sh "cd services/${service} && .venv/bin/python -m pytest -v -p no:cacheprovider --junitxml=reports/unit-${service}.xml -o junit_suite_name=${service}"
                                    }]
                                }
                            }
                        }
                    } finally {
                        sh "docker network rm ${net}"
                    }
                }
            }
            post { always { junit 'services/*/reports/unit-*.xml' } }
        }

        stage('4. Docker Images') {
            steps {
                script {
                    withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'HUB_USER', passwordVariable: 'HUB_TOKEN')]) {
                        env.IMAGE_PREFIX = HUB_USER
                    }
                    def images = SERVICES.collect { service ->
                        docker.build("${env.IMAGE_PREFIX}/microstore-${service}:${env.IMAGE_TAG}",
                                     "--build-arg APP_VERSION=${env.APP_VERSION} -f services/${service}/Dockerfile services")
                    }
                    docker.withRegistry('', 'dockerhub') {
                        images.each { image ->
                            image.push()
                            image.push('latest')
                        }
                    }
                }
                sh 'docker images --filter "reference=$IMAGE_PREFIX/microstore-*"'
            }
        }

        stage('5. Functional Tests') {
            environment { COMPOSE = "docker compose -p functional-${BUILD_NUMBER} -f tests/functional/docker-compose.yml" }
            steps {
                sh '''
                    rm -rf reports/functional && mkdir -p reports
                    $COMPOSE build -q tests
                    $COMPOSE up -d --quiet-pull frontend chrome
                    $COMPOSE run --name "functional-tests-$BUILD_NUMBER" tests
                '''
            }
            post {
                always {
                    sh '''
                        docker cp "functional-tests-$BUILD_NUMBER:/tests/reports" reports/functional || true
                        $COMPOSE logs --no-color frontend product-service order-service > reports/functional/services.log 2>&1 || true
                        $COMPOSE down -v --remove-orphans --rmi local || true
                        docker rm -f "functional-tests-$BUILD_NUMBER" 2>/dev/null || true
                    '''
                    junit testResults: 'reports/functional/functional.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'reports/functional/**', allowEmptyArchive: true
                    publishHTML(target: [reportName: 'Functional Test Report', reportDir: 'reports/functional',
                                         reportFiles: 'index.html', keepAll: true, allowMissing: true, alwaysLinkToLastBuild: true])
                }
            }
        }

        stage('6. Kubernetes Deployment') {
            steps {
                sh 'scripts/deploy.sh'
                sh 'scripts/fault-recovery.sh'
            }
        }

        stage('7. Prometheus and Grafana') {
            steps { sh 'scripts/monitoring.sh' }
        }

        stage('8. Cleanup') {
            // Add [keep-running] to a commit message to leave the application up.
            when { expression { params.CLEANUP && !env.COMMIT_MESSAGE.contains('[keep-running]') } }
            steps {
                echo "Cleanup starts in ${params.CLEANUP_DELAY_MINUTES} minutes."
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                sh 'scripts/cleanup.sh'
            }
        }
    }

    post {
        success { echo "Pipeline finished: ${env.APP_VERSION}" }
        failure { echo 'Pipeline failed. The stages after the failed one were skipped.' }
    }
}
