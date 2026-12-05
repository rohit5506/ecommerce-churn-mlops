output "k3s_public_ip" {
  description = "Public IP address of the OCI k3s VM"
  value       = oci_core_instance.k3s.public_ip
}

output "ssh_command" {
  description = "SSH command to connect to the OCI k3s VM"
  value       = "ssh ubuntu@${oci_core_instance.k3s.public_ip}"
}

output "scp_kubeconfig_command" {
  description = "SCP command to copy /etc/rancher/k3s/k3s.yaml to ~/.kube/oci-k3s.yaml"
  value       = "scp ubuntu@${oci_core_instance.k3s.public_ip}:/etc/rancher/k3s/k3s.yaml ~/.kube/oci-k3s.yaml"
}
