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
          name      = "ecommerce-gateway"
          namespace = "envoy-gateway-system"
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
          name      = "ecommerce-gateway"
          namespace = "envoy-gateway-system"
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
          name      = "ecommerce-gateway"
          namespace = "envoy-gateway-system"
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
