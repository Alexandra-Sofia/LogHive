#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="loghive"
IMAGES=("loghive-api" "loghive-injector" "loghive-ui" "loghive-seeder")

log() { echo "[$(date '+%H:%M:%S')] $*"; }

# ── 1. Build Docker images ───────────────────────────────────────────────────
log "Building Docker images..."

docker build -t loghive-api:latest     services/api/
docker build -t loghive-injector:latest services/injector/
docker build -t loghive-ui:latest      services/ui/
docker build -t loghive-seeder:latest  services/seeder/

log "Images built."

# ── 2. Provision cluster via Terraform ──────────────────────────────────────
log "Running terraform apply..."
cd terraform
terraform init -upgrade -input=false
terraform apply -auto-approve -input=false
cd ..

log "Cluster provisioned."

# ── 3. Load images into kind ─────────────────────────────────────────────────
log "Loading images into kind cluster..."
for img in "${IMAGES[@]}"; do
  kind load docker-image "${img}:latest" --name "${CLUSTER_NAME}"
  log "  Loaded ${img}:latest"
done

log "All images loaded."

# ── 4. Update kubeconfig ─────────────────────────────────────────────────────
kind get kubeconfig --name "${CLUSTER_NAME}" > ~/.kube/config
log "kubeconfig updated."

# ── 5. Wait for MongoDB replica sets to be ready ─────────────────────────────
log "Waiting for MongoDB pods..."
kubectl wait pod \
  -l app.kubernetes.io/name=mongodb \
  -n loghive \
  --for=condition=Ready \
  --timeout=300s

log "MongoDB ready."

# ── 6. Done ──────────────────────────────────────────────────────────────────
log "Loghive deployed."
log ""
log "  UI:        http://localhost:8080"
log "  API docs:  http://localhost:8080/api/docs"
log "  Injector:  http://localhost:8080/inject/docs"
log "  Traefik:   http://localhost:8090/dashboard#/"
log ""
log "Seeder job running in background. Check progress with:"
log "  kubectl logs -n loghive job/loghive-seeder -f"

