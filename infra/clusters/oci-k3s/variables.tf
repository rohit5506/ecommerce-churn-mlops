variable "compartment_ocid" {
  description = "OCID of the OCI compartment where the k3s cluster resources will be created"
  type        = string
}

variable "ssh_public_key_path" {
  description = "Path to the SSH public key used to access the k3s VM"
  type        = string
  default     = "~/.ssh/id_rsa.pub"
}

# Restrict to your public IP CIDR (e.g. "1.2.3.4/32") before production use
variable "admin_cidr" {
  description = "CIDR block allowed to access the Kubernetes API on port 6443"
  type        = string
  default     = "0.0.0.0/0"
}
