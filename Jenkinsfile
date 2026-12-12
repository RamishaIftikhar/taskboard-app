// CSC418 Assignment 3 - TaskBoard CI/CD pipeline
// Triggered by a GitHub push webhook on this repository.
// Build -> Deploy (Docker Compose) -> Selenium tests in a Docker container -> email results
// to the author of the pushed commit (address read from the commit, never hard-coded).

pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    triggers {
        githubPush()
    }

    environment {
        COMPOSE_PROJECT_NAME = 'taskboard'
        APP_URL              = 'http://localhost'          // app as seen from the EC2 host
        TESTS_REPO           = 'https://github.com/RamishaIftikhar/taskboard-selenium-tests.git'
        TEST_IMAGE           = 'taskboard-selenium-tests'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    // Who made the push? Read it from the commit itself.
                    env.COMMIT_AUTHOR_EMAIL = sh(script: 'git log -1 --format=%ae', returnStdout: true).trim()
                    env.COMMIT_AUTHOR_NAME  = sh(script: 'git log -1 --format=%an', returnStdout: true).trim()
                    env.COMMIT_SHA          = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
                    env.COMMIT_MSG          = sh(script: 'git log -1 --format=%s', returnStdout: true).trim()
                    echo "Commit ${env.COMMIT_SHA} by ${env.COMMIT_AUTHOR_NAME} <${env.COMMIT_AUTHOR_EMAIL}>: ${env.COMMIT_MSG}"
                }
            }
        }

        stage('Build') {
            steps {
                sh 'docker compose build'
            }
        }

        stage('Deploy') {
            steps {
                sh 'docker compose up -d --remove-orphans'
                sh '''
                    for i in $(seq 1 40); do
                      if curl -fsS "$APP_URL/health"; then echo; echo "TaskBoard is up"; exit 0; fi
                      sleep 3
                    done
                    docker compose ps; docker compose logs --tail=80
                    exit 1
                '''
                sh 'docker compose ps'
            }
        }

        stage('Fetch Tests') {
            steps {
                dir('selenium-tests') {
                    git url: env.TESTS_REPO, branch: 'main'
                }
            }
        }

        stage('Test (Selenium, headless Chrome in Docker)') {
            steps {
                sh 'docker build -t $TEST_IMAGE:latest selenium-tests'
                sh 'rm -rf selenium-tests/reports && mkdir -p selenium-tests/reports'
                script {
                    def rc = sh(returnStatus: true, script: '''
                        docker run --rm --network host --shm-size=1g \
                          -u "$(id -u):$(id -g)" \
                          -e APP_URL="$APP_URL" \
                          -v "$WORKSPACE/selenium-tests/reports:/tests/reports" \
                          $TEST_IMAGE:latest
                    ''')
                    echo "pytest exit code: ${rc}"
                }
            }
        }
    }

    post {
        always {
            script {
                def total = 0, failed = 0, skipped = 0, passed = 0
                if (fileExists('selenium-tests/reports/junit.xml')) {
                    def r = junit testResults: 'selenium-tests/reports/junit.xml', allowEmptyResults: true
                    total = r.totalCount; failed = r.failCount; skipped = r.skipCount; passed = r.passCount
                    archiveArtifacts artifacts: 'selenium-tests/reports/**', allowEmptyArchive: true
                }
                def status = currentBuild.currentResult
                def recipient = env.COMMIT_AUTHOR_EMAIL?.trim()
                if (recipient) {
                    emailext(
                        to: recipient,
                        subject: "[TaskBoard CI] Build #${env.BUILD_NUMBER} ${status}: ${passed}/${total} Selenium tests passed",
                        mimeType: 'text/html',
                        attachmentsPattern: 'selenium-tests/reports/report.html',
                        body: """
                            <h2>TaskBoard pipeline result: ${status}</h2>
                            <p>Hi ${env.COMMIT_AUTHOR_NAME}, here are the test results for your push.</p>
                            <table border="1" cellpadding="6" cellspacing="0">
                              <tr><td><b>Repository</b></td><td>${env.GIT_URL}</td></tr>
                              <tr><td><b>Commit</b></td><td>${env.COMMIT_SHA} - ${env.COMMIT_MSG}</td></tr>
                              <tr><td><b>Author</b></td><td>${env.COMMIT_AUTHOR_NAME} &lt;${recipient}&gt;</td></tr>
                              <tr><td><b>Total tests</b></td><td>${total}</td></tr>
                              <tr><td><b>Passed</b></td><td style="color:green">${passed}</td></tr>
                              <tr><td><b>Failed</b></td><td style="color:red">${failed}</td></tr>
                              <tr><td><b>Skipped</b></td><td>${skipped}</td></tr>
                              <tr><td><b>Deployment</b></td><td>http://${env.JENKINS_URL?.replaceAll('https?://', '')?.replaceAll(':8080/?$', '')}/</td></tr>
                            </table>
                            <p>Build log: <a href="${env.BUILD_URL}console">${env.BUILD_URL}console</a><br>
                               Test report: <a href="${env.BUILD_URL}testReport/">${env.BUILD_URL}testReport/</a></p>
                            <p>The full HTML Selenium report is attached.</p>
                        """
                    )
                    echo "Test results emailed to commit author: ${recipient}"
                } else {
                    echo 'No commit author email found; skipping notification.'
                }
            }
        }
    }
}
