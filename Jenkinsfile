pipeline {
    environment {
        ECR_URL = "https://781495285324.dkr.ecr.ap-south-1.amazonaws.com"
        REPOSITORY_NAME="voice-bot-backend"
        IMAGE_REGISTRY="781495285324.dkr.ecr.ap-south-1.amazonaws.com/${REPOSITORY_NAME}"
    }
     agent {
        kubernetes {
            defaultContainer 'ci'
            label 'kubeagent'
        }
    }
    options {
        skipStagesAfterUnstable()
    }
    parameters {
        string(name: 'JIRA_ISSUE', defaultValue: "", description: 'Provide a Jira task ID to proceed with the build.')
    }
    stages {
        stage('Cloning Bot Repository From BitBucket') {
            steps {
                script{
                checkout scm
                }
            }
        }
        stage('Build Web Docker Image Locally') {
            steps { container(name: 'ci') {
            sh 'ls /workspace'    
            sh  "/kaniko/executor --dockerfile `pwd`/server/Dockerfile --context `pwd`/server/  --cache=true  --cache-dir=/workspace/cache --cache-repo ${IMAGE_REGISTRY} --destination ${IMAGE_REGISTRY}:${env.GIT_COMMIT[0..6]}"
            
              }
            }
        }
        
       stage('Pass IMAGE TAG to manifests'){
            steps{
                script{
                    build job: 'voice-bot-pipecat_cd',
                    parameters: [string(name:'IMAGE_TAG', value:"${env.GIT_COMMIT[0..6]}"),
                                 string(name:'REPOSITORY_NAME', value:"${REPOSITORY_NAME}"),
                                 string(name:'JIRA_ISSUE', value:"${params.JIRA_ISSUE}")]
                }
            }
        }
    }
}