resource "helm_release" "cert_manager" {
  count            = var.enable_tls ? 1 : 0
  name             = "cert-manager"
  repository       = "oci://quay.io/jetstack/charts"
  chart            = "cert-manager"
  namespace        = "cert-manager"
  create_namespace = true
  timeout          = 600

  values = [
    yamlencode({
      crds = {
        enabled = true
      }
      config = {
        apiVersion       = "controller.config.cert-manager.io/v1alpha1"
        kind             = "ControllerConfiguration"
        enableGatewayAPI = true
      }
    })
  ]

  depends_on = [helm_release.envoy_gateway]
}

resource "helm_release" "letsencrypt_issuer" {
  count     = var.enable_tls ? 1 : 0
  name      = "letsencrypt-issuer"
  chart     = "${path.module}/charts/cert-manager-issuer"
  namespace = "cert-manager"

  values = [
    yamlencode({
      email = var.letsencrypt_email
    })
  ]

  depends_on = [helm_release.cert_manager]
}
