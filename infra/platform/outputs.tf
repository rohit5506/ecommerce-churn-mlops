output "minio_port_forward_command" {
  description = "Command to port-forward the MinIO Console to localhost:9001"
  value       = "kubectl -n mlops port-forward svc/minio 9001:9001"
}

output "argocd_port_forward_command" {
  description = "Command to port-forward the ArgoCD Server UI to localhost:8080"
  value       = "kubectl -n argocd port-forward svc/argocd-server 8080:80"
}

output "argocd_initial_admin_password_command" {
  description = "Command to decode the initial ArgoCD admin password"
  value       = "kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath=\"{.data.password}\" | base64 -d"
}
