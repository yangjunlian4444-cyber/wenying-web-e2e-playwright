pipeline {
    agent any

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '20'))
        timeout(time: 30, unit: 'MINUTES')
        disableConcurrentBuilds()
    }

    parameters {
        choice(name: 'SUITE', choices: ['smoke', 'flow', 'all'], description: '用例范围：冒烟 / 业务链路 / 全量')
        string(name: 'WORKERS', defaultValue: '2', description: '并行进程数（被测环境实测 2 最稳，4 会压垮服务）')
        booleanParam(name: 'EXCLUDE_DEFECT', defaultValue: true, description: '排除已确认缺陷用例（9 条 xfail，对应 8 个缺陷）')
    }

    environment {
        PYTHON  = 'D:\\python\\python.exe'
        ALLURE  = 'C:\\Users\\a3452\\Desktop\\allure-2.46.1\\allure-2.46.1\\bin\\allure.bat'
        RESULTS = 'report_ci'
        REPORT  = 'allure-report-ci'
    }

    stages {
        stage('环境检查') {
            steps {
                bat '''
                    "%PYTHON%" --version
                    "%PYTHON%" -c "import playwright, pytest, xdist; print('依赖就绪')"
                '''
            }
        }

        stage('被测环境探活') {
            steps {
                script {
                    def code = bat(returnStatus: true, script:
                        'curl -s -o NUL -w "%%{http_code}" --max-time 8 http://121.43.169.97:8081')
                    if (code != 0) {
                        error('被测环境 8081 不可访问，终止本次构建')
                    }
                }
            }
        }

        stage('执行自动化用例') {
            steps {
                script {
                    def markExpr = ''
                    if (params.SUITE == 'smoke') { markExpr = '-m "smoke"' }
                    else if (params.SUITE == 'flow') { markExpr = '-m "flow"' }
                    if (params.EXCLUDE_DEFECT) {
                        markExpr = markExpr ? markExpr + ' and not defect' : '-m "not defect"'
                    }

                    def args = "-o addopts=\"-s --alluredir=${env.RESULTS}\" " +
                               "-n ${params.WORKERS} --dist loadgroup " +
                               "--reruns 1 --reruns-delay 2 --only-rerun TimeoutError " +
                               markExpr

                    bat "\"%PYTHON%\" -m pytest ${args}"
                }
            }
        }
    }

    post {
        always {
            script {
                // 生成 Allure 报告（失败也生成，便于定位）
                bat "\"%ALLURE%\" generate ${env.RESULTS} -o ${env.REPORT} || exit 0"
            }
            archiveArtifacts artifacts: "${env.RESULTS}/**, ${env.REPORT}/**",
                             allowEmptyArchive: true, fingerprint: true
            // HTML Publisher 插件没装时不让构建失败，仅标记不稳定
            catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
                publishHTML(target: [
                    allowMissing: true,
                    alwaysLinkToLastBuild: true,
                    keepAll: true,
                    reportDir: env.REPORT,
                    reportFiles: 'index.html',
                    reportName: 'Allure 测试报告'
                ])
            }
        }
        failure {
            echo '用例执行失败，请到 Allure 报告里查看失败截图与调用日志'
        }
    }
}
