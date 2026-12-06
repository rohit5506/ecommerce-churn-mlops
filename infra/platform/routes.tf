resource "kubernetes_manifest" "mlflow_route" {
  manifest = {
    apiVersion = "gateway.networking.k8s.io/v1"
    kind       = "HTTPRoute"
    metadata = {
      name      = "mlflow-route"
      namespace = kubernetes_namespace.namespaces["mlops"].metadata[0].name
    }
    spec = {
      parentRefs = [
        {
          name        = "ecommerce-gateway"
          namespace   = "envoy-gateway-system"
          sectionName = var.enable_tls ? "https-mlflow" : "http"
        }
      ]
      hostnames = ["mlflow.${var.base_domain}"]
      rules = [
        {
          matches = [
            {
              path = {
                type  = "PathPrefix"
                value = "/"
              }
            }
          ]
          backendRefs = [
            {
              name = "mlflow"
              port = 5000
            }
          ]
        }
      ]
    }
  }

  depends_on = [
    helm_release.envoy_gateway,
    helm_release.ecommerce_gateway,
    helm_release.mlflow,
  ]
}

resource "kubernetes_manifest" "grafana_route" {
  manifest = {
    apiVersion = "gateway.networking.k8s.io/v1"
    kind       = "HTTPRoute"
    metadata = {
      name      = "grafana-route"
      namespace = kubernetes_namespace.namespaces["monitoring"].metadata[0].name
    }
    spec = {
      parentRefs = [
        {
          name        = "ecommerce-gateway"
          namespace   = "envoy-gateway-system"
          sectionName = var.enable_tls ? "https-grafana" : "http"
        }
      ]
      hostnames = ["grafana.${var.base_domain}"]
      rules = [
        {
          matches = [
            {
              path = {
                type  = "PathPrefix"
                value = "/"
              }
            }
          ]
          backendRefs = [
            {
              name = "kube-prometheus-stack-grafana"
              port = 80
            }
          ]
        }
      ]
    }
  }

  depends_on = [
    helm_release.envoy_gateway,
    helm_release.ecommerce_gateway,
    helm_release.kube_prometheus_stack,
  ]
}

resource "kubernetes_manifest" "argocd_route" {
  manifest = {
    apiVersion = "gateway.networking.k8s.io/v1"
    kind       = "HTTPRoute"
    metadata = {
      name      = "argocd-route"
      namespace = kubernetes_namespace.namespaces["argocd"].metadata[0].name
    }
    spec = {
      parentRefs = [
        {
          name        = "ecommerce-gateway"
          namespace   = "envoy-gateway-system"
          sectionName = var.enable_tls ? "https-argocd" : "http"
        }
      ]
      hostnames = ["argocd.${var.base_domain}"]
      rules = [
        {
          matches = [
            {
              path = {
                type  = "PathPrefix"
                value = "/"
              }
            }
          ]
          backendRefs = [
            {
              name = "argocd-server"
              port = 80
            }
          ]
        }
      ]
    }
  }

  depends_on = [
    helm_release.envoy_gateway,
    helm_release.ecommerce_gateway,
    helm_release.argocd,
  ]
}

resource "kubernetes_manifest" "http_to_https_redirect" {
  count = var.enable_tls ? 1 : 0

  manifest = {
    apiVersion = "gateway.networking.k8s.io/v1"
    kind       = "HTTPRoute"
    metadata = {
      name      = "http-to-https-redirect"
      namespace = "envoy-gateway-system"
    }
    spec = {
      parentRefs = [
        {
          name        = "ecommerce-gateway"
          namespace   = "envoy-gateway-system"
          sectionName = "http"
        }
      ]
      hostnames = [
        var.base_domain,
        "mlflow.${var.base_domain}",
        "grafana.${var.base_domain}",
        "argocd.${var.base_domain}",
      ]
      rules = [
        {
          filters = [
            {
              type = "RequestRedirect"
              requestRedirect = {
                scheme     = "https"
                statusCode = 301
              }
            }
          ]
        }
      ]
    }
  }

  depends_on = [
    helm_release.envoy_gateway,
    helm_release.ecommerce_gateway,
  ]
}
