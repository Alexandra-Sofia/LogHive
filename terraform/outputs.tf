output "cluster_name" {
  description = "Name of the provisioned kind cluster."
  value       = kind_cluster.loghive.name
}

output "cluster_endpoint" {
  description = "API server endpoint of the kind cluster."
  value       = kind_cluster.loghive.endpoint
}

output "kubeconfig_path" {
  description = "Path to the kubeconfig file for the kind cluster."
  value       = kind_cluster.loghive.kubeconfig_path
}

output "namespace" {
  description = "Kubernetes namespace used by Loghive."
  value       = kubernetes_namespace.loghive.metadata[0].name
}

