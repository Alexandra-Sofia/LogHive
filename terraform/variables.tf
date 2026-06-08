variable "cluster_name" {
  description = "Name of the kind cluster."
  type        = string
  default     = "loghive"
}

variable "namespace" {
  description = "Kubernetes namespace for all Loghive services."
  type        = string
  default     = "loghive"
}

variable "storage_class" {
  description = "Kubernetes storage class for MongoDB PVCs. Use 'standard' for kind, 'standard-rwo' for GKE, 'gp2' for EKS."
  type        = string
  default     = "standard"
}

variable "seeder_n_logs" {
  description = "Number of synthetic log documents to generate."
  type        = number
  default     = 50000
}

