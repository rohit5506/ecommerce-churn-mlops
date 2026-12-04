variable "kubeconfig_path" {
  description = "Path to the kubeconfig file"
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "Kubeconfig context name for the target cluster"
  type        = string
}

variable "storage_class" {
  description = "Kubernetes StorageClass used for persistent volumes"
  type        = string
  default     = "standard"
}

variable "minio_root_user" {
  description = "Root username for MinIO"
  type        = string
}

variable "minio_root_password" {
  description = "Root password for MinIO"
  type        = string
  sensitive   = true
}

variable "grafana_admin_password" {
  description = "Admin password for Grafana"
  type        = string
  sensitive   = true
}
