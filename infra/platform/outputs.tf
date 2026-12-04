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

output "mlflow_port_forward_command" {
  description = "Command to port-forward the MLflow UI to localhost:5000"
  value       = "kubectl -n mlops port-forward svc/mlflow 5000:5000"
}

output "grafana_port_forward_command" {
  description = "Command to port-forward the Grafana UI to localhost:3000"
  value       = "kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80"
}

output "platform_urls" {
  description = "Gateway API host-based URLs for MLflow, Grafana, and ArgoCD"
  value = {
    mlflow  = "http://mlflow.${var.base_domain}"
    grafana = "http://grafana.${var.base_domain}"
    argocd  = "http://argocd.${var.base_domain}"
  }
}

output "hosts_file_reminder" {
  description = "Hosts file entry to map local Gateway hostnames"
  value       = "Add to your hosts file (e.g., C:\\Windows\\System32\\drivers\\etc\\hosts): <GATEWAY_IP_OR_127.0.0.1>  mlflow.${var.base_domain} grafana.${var.base_domain} argocd.${var.base_domain}"
}
