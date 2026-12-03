locals {
  platform_namespaces = toset([
    "argocd",
    "mlops",
    "app",
    "monitoring",
  ])
}

resource "kubernetes_namespace" "namespaces" {
  for_each = local.platform_namespaces

  metadata {
    name = each.value
  }
}
