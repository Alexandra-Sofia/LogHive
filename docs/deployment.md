# Deployment

## First deploy

From the repo root, with all tooling installed and Helm dependencies fetched:

```bash
bash deploy.sh
```

The script runs the following steps in order:

1. Builds four Docker images: `loghive-api`, `loghive-injector`, `loghive-ui`, `loghive-seeder`
2. Runs `terraform init` and `terraform apply` — provisions the kind cluster and deploys all Helm releases
3. Loads the four images into the kind cluster (bypasses a registry)
4. Updates `~/.kube/config` with the kind cluster credentials
5. Waits for MongoDB pods to reach Ready state
6. Prints the access URLs

Expected duration: 5–10 minutes on first run (Bitnami chart pulls are slow).

---

## Verify deployment

```bash
# All pods should be Running or Completed
kubectl get pods -n loghive

# Expected output (approximate):
# loghive-api-xxxx-xxxx          Running
# loghive-api-xxxx-xxxx          Running
# loghive-injector-xxxx-xxxx     Running
# loghive-mongo-eventual-0       Running
# loghive-mongo-eventual-1       Running
# loghive-mongo-eventual-2       Running
# loghive-mongo-strong-0         Running
# loghive-mongo-strong-1         Running
# loghive-mongo-strong-2         Running
# loghive-seeder-xxxx            Running / Completed
# loghive-ui-xxxx-xxxx           Running
```

Check the seeder is populating data:

```bash
kubectl logs -n loghive job/loghive-seeder -f
# Watch for the final summary line:
# [SEED] END | strong_logs=XXXX eventual_logs=XXXX admins=500 ...
```

Check service health:

```bash
curl http://localhost:8080/api/health
# {"ok": true, "ts": "..."}

curl http://localhost:8080/inject/health
# {"ok": true}
```

---

## Access URLs

| Service | URL |
|---|---|
| Loghive UI | http://localhost:8080 |
| API (FastAPI docs) | http://localhost:8080/api/docs |
| Injector (FastAPI docs) | http://localhost:8080/inject/docs |
| Traefik dashboard | http://localhost:8090/dashboard#/ |

---

## Iterative development workflow

When you change application code and want to redeploy a single service:

```bash
# Rebuild and reload a single image (example: api)
docker build -t loghive-api:latest services/api/
kind load docker-image loghive-api:latest --name loghive

# Restart the deployment to pick up the new image
kubectl rollout restart deployment/loghive-api -n loghive
kubectl rollout status deployment/loghive-api -n loghive
```

When you change a Helm chart (values or templates):

```bash
helm upgrade loghive-api ./helm/loghive-api -n loghive
```

When you change Terraform (cluster config, provider versions):

```bash
cd terraform
terraform apply
```

---

## Teardown

Delete the entire cluster and all data:

```bash
kind delete cluster --name loghive
```

Terraform state will be out of sync after this. Reset it:

```bash
cd terraform
terraform destroy -auto-approve
```

---

## Rebuild from scratch

```bash
kind delete cluster --name loghive 2>/dev/null || true
bash deploy.sh
```

The seeder runs with `MODE=fail` by default — it will not re-seed if data already exists. To force a fresh seed after rebuild:

```bash
kubectl delete job loghive-seeder -n loghive
helm upgrade loghive-seeder ./helm/loghive-seeder \
  --set seeder.mode=topup \
  -n loghive
```

---

## Scaling

Change the number of worker nodes in `terraform/main.tf` (add or remove `node { role = "worker" }` blocks), then apply:

```bash
cd terraform && terraform apply
```

Note: kind does not support live node addition. A teardown and rebuild is required when changing node count.

To scale the MongoDB replica sets, change `replicaCount` in `helm/loghive-mongo/values.yaml`. MongoDB replica sets require an odd number of voting members (3, 5, 7) for quorum.

---

## Porting to a different environment

To deploy Loghive on a real cluster (GKE, EKS, Hetzner + k3s), two things change:

1. Replace the Terraform provider block in `terraform/main.tf` with the appropriate cloud provider
2. Set `storage_class` in `terraform/variables.tf` to match the cloud provider's storage class name

All Helm charts, Dockerfiles, and application code remain identical. See [architecture.md](architecture.md) for the portability table.
