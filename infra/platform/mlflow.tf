resource "kubernetes_persistent_volume_claim" "mlflow_sqlite" {
  metadata {
    name      = "mlflow-sqlite-pvc"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
  }

  spec {
    access_modes       = ["ReadWriteOnce"]
    storage_class_name = var.storage_class

    resources {
      requests = {
        storage = "2Gi"
      }
    }
  }

  wait_until_bound = false
}

resource "helm_release" "mlflow" {
  name       = "mlflow"
  repository = "https://community-charts.github.io/helm-charts"
  chart      = "mlflow"
  version    = "1.11.7"
  namespace  = kubernetes_namespace.namespaces["mlops"].metadata[0].name
  timeout    = 600

  values = [
    yamlencode({
      backendStore = {
        defaultSqlitePath = "/mlflow/mlflow.db"
      }
      artifactRoot = {
        proxiedArtifactStorage = true
        s3 = {
          enabled            = true
          bucket             = "mlflow-artifacts"
          awsAccessKeyId     = var.minio_root_user
          awsSecretAccessKey = var.minio_root_password
        }
      }
      extraEnvVars = {
        MLFLOW_S3_ENDPOINT_URL = "http://minio.mlops.svc.cluster.local:9000"
      }
      extraArgs = {
        workers = "1"
      }
      serverAllowedHosts = ["*"]
      corsAllowedOrigins = ["*"]
      extraVolumes = [
        {
          name = "mlflow-sqlite"
          persistentVolumeClaim = {
            claimName = kubernetes_persistent_volume_claim.mlflow_sqlite.metadata[0].name
          }
        }
      ]
      extraVolumeMounts = [
        {
          name      = "mlflow-sqlite"
          mountPath = "/mlflow"
        }
      ]
      service = {
        port = 5000
      }
      resources = {
        requests = {
          cpu    = "100m"
          memory = "256Mi"
        }
        limits = {
          cpu    = "500m"
          memory = "2Gi"
        }
      }
    })
  ]

  depends_on = [
    kubernetes_service.minio,
    kubernetes_job.minio_bucket_init,
    kubernetes_persistent_volume_claim.mlflow_sqlite,
  ]
}
