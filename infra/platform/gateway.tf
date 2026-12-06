resource "helm_release" "envoy_gateway" {
  name             = "eg"
  repository       = "oci://docker.io/envoyproxy"
  chart            = "gateway-helm"
  namespace        = "envoy-gateway-system"
  create_namespace = true
}

resource "helm_release" "ecommerce_gateway" {
  name      = "ecommerce-gateway"
  chart     = "${path.module}/charts/ecommerce-gateway"
  namespace = "envoy-gateway-system"

  values = [
    yamlencode({
      enableTls  = var.enable_tls
      baseDomain = var.base_domain
    })
  ]

  depends_on = [
    helm_release.envoy_gateway,
    helm_release.cert_manager,
    helm_release.letsencrypt_issuer,
  ]
}
