resource "helm_release" "loghive_mongo" {
  name      = "loghive-mongo"
  chart     = "${path.module}/../helm/loghive-mongo"
  namespace = var.namespace

  set {
    name  = "mongoStrong.persistence.storageClass"
    value = var.storage_class
  }

  set {
    name  = "mongoEventual.persistence.storageClass"
    value = var.storage_class
  }

  timeout    = 300
  wait       = true
  depends_on = [kubernetes_namespace.loghive, helm_release.traefik]
}

resource "helm_release" "loghive_api" {
  name      = "loghive-api"
  chart     = "${path.module}/../helm/loghive-api"
  namespace = var.namespace

  timeout    = 120
  wait       = true
  depends_on = [helm_release.loghive_mongo]
}

resource "helm_release" "loghive_injector" {
  name      = "loghive-injector"
  chart     = "${path.module}/../helm/loghive-injector"
  namespace = var.namespace

  timeout    = 120
  wait       = true
  depends_on = [helm_release.loghive_mongo]
}

resource "helm_release" "loghive_ui" {
  name      = "loghive-ui"
  chart     = "${path.module}/../helm/loghive-ui"
  namespace = var.namespace

  timeout    = 120
  wait       = true
  depends_on = [helm_release.loghive_api, helm_release.loghive_injector]
}

resource "helm_release" "loghive_seeder" {
  name      = "loghive-seeder"
  chart     = "${path.module}/../helm/loghive-seeder"
  namespace = var.namespace

  set {
    name  = "seeder.nLogs"
    value = var.seeder_n_logs
  }

  timeout    = 600
  wait       = false   # Job runs async; don't block terraform apply
  depends_on = [helm_release.loghive_api]
}

