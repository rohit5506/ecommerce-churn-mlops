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

  depends_on = [helm_release.envoy_gateway]
}
