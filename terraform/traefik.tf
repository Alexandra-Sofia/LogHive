resource "helm_release" "traefik" {
  name             = "traefik"
  repository       = "https://helm.traefik.io/traefik"
  chart            = "traefik"
  version          = "26.1.0"
  namespace        = "traefik"
  create_namespace = true
  wait             = true

  # Expose Traefik via NodePort so kind port mappings work
  set {
    name  = "service.type"
    value = "NodePort"
  }

  # HTTP NodePort — maps to host port 8080
  set {
    name  = "ports.web.nodePort"
    value = "30080"
  }

  # Enable the Traefik dashboard
  set {
    name  = "dashboard.enabled"
    value = "true"
  }

  set {
    name  = "api.dashboard"
    value = "true"
  }

  # Expose dashboard via NodePort — maps to host port 8090
  set {
    name  = "ports.traefik.expose.default"
    value = "true"
  }

  set {
    name  = "ports.traefik.nodePort"
    value = "30090"
  }

  # Allow dashboard access without authentication in dev
  set {
    name  = "api.insecure"
    value = "true"
  }

  depends_on = [kubernetes_namespace.loghive]
}

