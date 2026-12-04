resource "helm_release" "kube_prometheus_stack" {
  name       = "kube-prometheus-stack"
  repository = "https://prometheus-community.github.io/helm-charts"
  chart      = "kube-prometheus-stack"
  version    = "94.4.1"
  namespace  = kubernetes_namespace.namespaces["monitoring"].metadata[0].name
  timeout    = 600

  values = [
    yamlencode({
      grafana = {
        adminPassword = var.grafana_admin_password
        resources = {
          requests = {
            cpu    = "100m"
            memory = "128Mi"
          }
          limits = {
            cpu    = "300m"
            memory = "512Mi"
          }
        }
      }
      prometheus = {
        prometheusSpec = {
          retention                               = "2d"
          serviceMonitorSelectorNilUsesHelmValues = false
          resources = {
            requests = {
              cpu    = "100m"
              memory = "256Mi"
            }
            limits = {
              cpu    = "500m"
              memory = "512Mi"
            }
          }
        }
      }
      prometheusOperator = {
        resources = {
          requests = {
            cpu    = "50m"
            memory = "64Mi"
          }
          limits = {
            cpu    = "200m"
            memory = "128Mi"
          }
        }
      }
      alertmanager = {
        alertmanagerSpec = {
          resources = {
            requests = {
              cpu    = "25m"
              memory = "64Mi"
            }
            limits = {
              cpu    = "100m"
              memory = "128Mi"
            }
          }
        }
      }
    })
  ]
}
