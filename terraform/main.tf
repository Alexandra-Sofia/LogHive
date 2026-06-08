terraform {
  required_version = ">= 1.6.0"

  required_providers {
    kind = {
      source  = "tehcyx/kind"
      version = "~> 0.4.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.13.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.30.0"
    }
  }
}

provider "kind" {}

provider "kubernetes" {
  host                   = kind_cluster.loghive.endpoint
  client_certificate     = kind_cluster.loghive.client_certificate
  client_key             = kind_cluster.loghive.client_key
  cluster_ca_certificate = kind_cluster.loghive.cluster_ca_certificate
}

provider "helm" {
  kubernetes {
    host                   = kind_cluster.loghive.endpoint
    client_certificate     = kind_cluster.loghive.client_certificate
    client_key             = kind_cluster.loghive.client_key
    cluster_ca_certificate = kind_cluster.loghive.cluster_ca_certificate
  }
}

resource "kind_cluster" "loghive" {
  name            = var.cluster_name
  wait_for_ready  = true

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role = "control-plane"

      # Traefik HTTP — all application traffic (UI, API, injector)
      extra_port_mappings {
        container_port = 30080
        host_port      = 8080
        protocol       = "TCP"
      }

      # Traefik dashboard
      extra_port_mappings {
        container_port = 30090
        host_port      = 8090
        protocol       = "TCP"
      }
    }

    node {
      role = "worker"
    }

    node {
      role = "worker"
    }

    node {
      role = "worker"
    }

    node {
      role = "worker"
    }

    node {
      role = "worker"
    }
  }
}

resource "kubernetes_namespace" "loghive" {
  metadata {
    name = var.namespace
  }

  depends_on = [kind_cluster.loghive]
}

