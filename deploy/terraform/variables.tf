variable "kubeconfig_path" {
  description = "Path to the k3s kubeconfig file (kept separate from ~/.kube/config)."
  type        = string
  default     = "~/.kube/k3s.yaml"
}

variable "monitoring_namespace" {
  description = "Kubernetes namespace for the observability stack."
  type        = string
  default     = "monitoring"
}

variable "grafana_admin_password" {
  description = "Admin password for Grafana (override via TF_VAR_grafana_admin_password)."
  type        = string
  default     = "admin"
  sensitive   = true
}
