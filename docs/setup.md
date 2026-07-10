# Setup

This guide covers environment setup on Windows 11 with WSL2. All commands run inside WSL2 unless stated otherwise.

---

## Prerequisites

- Windows 11
- WSL2 with Ubuntu 24.04 or 26.04
- Docker Desktop for Windows (with WSL2 backend)
- 16 GB RAM minimum, 32 GB recommended

---

## Step 1 — Enable Docker Desktop WSL2 integration

1. Open Docker Desktop on Windows
2. Go to **Settings → Resources → WSL Integration**
3. Enable integration for your Ubuntu distro
4. Click **Apply & Restart**
5. Open WSL2 and verify:

```bash
docker --version
# Docker version 27.x.x
```

---

## Step 2 — Install kubectl

```bash
curl -LO "https://dl.k8s.io/release/$(curl -sL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
rm kubectl
kubectl version --client
```

---

## Step 3 — Install kind

```bash
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.23.0/kind-linux-amd64
sudo install -o root -g root -m 0755 ./kind /usr/local/bin/kind
rm ./kind
kind version
```

---

## Step 4 — Install Helm

```bash
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
helm version
```

---

## Step 5 — Install Terraform

```bash
sudo apt update && sudo apt install -y gnupg software-properties-common

wget -O- https://apt.releases.hashicorp.com/gpg | \
  gpg --dearmor | \
  sudo tee /usr/share/keyrings/hashicorp-archive-keyring.gpg > /dev/null

echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] \
  https://apt.releases.hashicorp.com $(lsb_release -cs) main" | \
  sudo tee /etc/apt/sources.list.d/hashicorp.list

sudo apt update && sudo apt install -y terraform
terraform version
```

---

## Step 6 — Fetch Helm dependencies

The MongoDB chart wraps two Bitnami sub-charts. Run this once before the first deploy:

```bash
cd loghive/helm/loghive-mongo
helm dependency update
cd ../../..
```

This downloads the Bitnami MongoDB charts into `helm/loghive-mongo/charts/`. Without this step `terraform apply` will fail when it tries to deploy the mongo release.

---

## Step 7 — Verify everything

```bash
docker version
kubectl version --client
kind version
helm version
terraform version
```

All five commands should return version strings without errors.

---

## Optional — Install k9s

k9s is a terminal UI for Kubernetes that makes it much easier to watch pods, logs, and events during development and experiments.

```bash
curl -sS https://webinstall.dev/k9s | bash
source ~/.config/envman/PATH.env
k9s version
```

Launch with:

```bash
k9s --namespace loghive
```

---

## WSL2 resource limits

By default WSL2 uses up to 50% of host RAM. With 32 GB on the host this is 16 GB — sufficient for the full Loghive cluster. If you hit memory pressure, increase the WSL2 limit:

Create or edit `C:\Users\<your-user>\.wslconfig`:

```ini
[wsl2]
memory=20GB
processors=6
```

Then restart WSL2:

```powershell
# In Windows PowerShell
wsl --shutdown
```
