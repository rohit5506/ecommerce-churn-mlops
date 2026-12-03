resource "kubernetes_secret" "minio_credentials" {
  metadata {
    name      = "minio-credentials"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
  }

  data = {
    root-user     = var.minio_root_user
    root-password = var.minio_root_password
  }
}

resource "kubernetes_persistent_volume_claim" "minio" {
  metadata {
    name      = "minio-pvc"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
  }

  spec {
    access_modes       = ["ReadWriteOnce"]
    storage_class_name = var.storage_class

    resources {
      requests = {
        storage = "10Gi"
      }
    }
  }

  wait_until_bound = false
}

resource "kubernetes_deployment" "minio" {
  metadata {
    name      = "minio"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
    labels = {
      app = "minio"
    }
  }

  spec {
    replicas = 1

    strategy {
      type = "Recreate"
    }

    selector {
      match_labels = {
        app = "minio"
      }
    }

    template {
      metadata {
        labels = {
          app = "minio"
        }
      }

      spec {
        security_context {
          fs_group = 65532
        }

        container {
          name  = "minio"
          image = "cgr.dev/chainguard/minio:latest"
          args  = ["server", "/data", "--console-address", ":9001"]

          env {
            name = "MINIO_ROOT_USER"
            value_from {
              secret_key_ref {
                name = kubernetes_secret.minio_credentials.metadata[0].name
                key  = "root-user"
              }
            }
          }

          env {
            name = "MINIO_ROOT_PASSWORD"
            value_from {
              secret_key_ref {
                name = kubernetes_secret.minio_credentials.metadata[0].name
                key  = "root-password"
              }
            }
          }

          port {
            name           = "api"
            container_port = 9000
          }

          port {
            name           = "console"
            container_port = 9001
          }

          resources {
            requests = {
              cpu    = "100m"
              memory = "256Mi"
            }
            limits = {
              cpu    = "500m"
              memory = "512Mi"
            }
          }

          readiness_probe {
            http_get {
              path = "/minio/health/ready"
              port = 9000
            }
            initial_delay_seconds = 5
            period_seconds        = 10
          }

          volume_mount {
            name       = "data"
            mount_path = "/data"
          }
        }

        volume {
          name = "data"
          persistent_volume_claim {
            claim_name = kubernetes_persistent_volume_claim.minio.metadata[0].name
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "minio" {
  metadata {
    name      = "minio"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
    labels = {
      app = "minio"
    }
  }

  spec {
    selector = {
      app = "minio"
    }

    port {
      name        = "api"
      port        = 9000
      target_port = 9000
    }

    port {
      name        = "console"
      port        = 9001
      target_port = 9001
    }
  }
}

resource "kubernetes_job" "minio_bucket_init" {
  metadata {
    name      = "minio-bucket-init"
    namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
  }

  spec {
    backoff_limit = 5

    template {
      metadata {
        labels = {
          app = "minio-bucket-init"
        }
      }

      spec {
        restart_policy = "OnFailure"

        container {
          name    = "mc"
          image   = "docker.io/bitnamilegacy/minio-client:latest"
          command = ["/bin/sh", "-c"]
          args = [
            <<-EOT
            export MC_CONFIG_DIR=/tmp/.mc
            until mc alias set local http://minio.mlops.svc.cluster.local:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"; do
              echo "Waiting for MinIO..."
              sleep 3
            done
            mc mb --ignore-existing local/mlflow-artifacts local/dvc-storage
            EOT
          ]

          env {
            name = "MINIO_ROOT_USER"
            value_from {
              secret_key_ref {
                name = kubernetes_secret.minio_credentials.metadata[0].name
                key  = "root-user"
              }
            }
          }

          env {
            name = "MINIO_ROOT_PASSWORD"
            value_from {
              secret_key_ref {
                name = kubernetes_secret.minio_credentials.metadata[0].name
                key  = "root-password"
              }
            }
          }
        }
      }
    }
  }

  depends_on = [
    kubernetes_deployment.minio,
    kubernetes_service.minio,
  ]
}
