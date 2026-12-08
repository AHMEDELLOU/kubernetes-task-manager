# Kubernetes Task Manager

Create, edit, complete, search, filter and delete tasks from a responsive web interface. Three FastAPI replicas share a PostgreSQL database managed by CloudNativePG.

```mermaid
flowchart LR
    W[Windows browser] --> F[Local kubectl port-forward]
    F --> S[Task Manager Service]
    S --> A[FastAPI pod 1]
    S --> B[FastAPI pod 2]
    S --> C[FastAPI pod 3]
    A --> RW[PostgreSQL read-write Service]
    B --> RW
    C --> RW
    RW --> DB[(PostgreSQL primary)]
    DB -->|WAL streaming| R[(PostgreSQL replica)]
    DB --- V1[Primary PVC]
    R --- V2[Replica PVC]
```

## Stack

FastAPI, SQLAlchemy, psycopg, PostgreSQL 17, vanilla JavaScript, Docker, K3s, Helm, CloudNativePG, pytest, Playwright, Gitleaks and Trivy. FastAPI's upstream package includes the OpenTelemetry API dependency. The app configures no tracing SDK, exporter or collector.

## Run locally

Use Python 3.12. To run the application tests against SQLite:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m playwright install chromium
python -m scripts.test-browser
```

For manual development with PostgreSQL, set a randomly generated `DB_PASSWORD` in your shell, run `docker compose up -d --wait db`, and run `python scripts/dev.py` from that shell. The development launcher uses port 8088. For PostgreSQL tests, set `TEST_DATABASE_URL` to a dedicated scratch database. The test fixtures clear that database's tasks.

## Deploy on Windows with Docker Desktop

Use Linux containers, an AMD64 host, and kubectl 1.36 with Helm 4.3.3. The commands below create a dedicated local K3s node. Run the K3s creation command once. On subsequent sessions use `docker start homework-k3s` if it is stopped.

```powershell
docker run -d --name homework-k3s --hostname homework-k3s --privileged --tmpfs /run --tmpfs /var/run -v homework-k3s-data:/var/lib/rancher/k3s -p 127.0.0.1:16443:6443 --restart unless-stopped rancher/k3s:v1.36.6-k3s1 server --disable traefik --disable servicelb --secrets-encryption --tls-san 127.0.0.1
docker logs --tail 20 homework-k3s
$env:KUBECONFIG = Join-Path $PWD 'kubeconfig-homework'
docker exec homework-k3s cat /etc/rancher/k3s/k3s.yaml |
  ForEach-Object { $_ -replace '127.0.0.1:6443','127.0.0.1:16443' } |
  Set-Content -Encoding ascii $env:KUBECONFIG
kubectl wait --for=condition=Ready nodes --all --timeout=180s
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm upgrade --install cnpg cnpg/cloudnative-pg --version 0.29.2 -n cnpg-system --create-namespace --wait --timeout 6m
python scripts/create-secret.py
docker build -t task-manager:homework-2 .
cmd.exe /d /c 'docker save task-manager:homework-2 | docker exec -i homework-k3s ctr --address /run/k3s/containerd/containerd.sock --namespace k8s.io images import -'
helm lint helm/task-manager --strict
helm upgrade --install task-manager helm/task-manager -n task-manager --set-string image.tag=homework-2 --wait --timeout 10m
kubectl -n task-manager wait --for=condition=Ready cluster/task-manager-db --timeout=300s
kubectl -n task-manager port-forward --address 127.0.0.1 svc/task-manager 18080:80
```

Visit [Task Manager](http://127.0.0.1:18080/) or [API documentation](http://127.0.0.1:18080/docs). Keep the port-forward open. The kubeconfig grants cluster-admin access and is Git-ignored. The secret generator sends a random password directly to Kubernetes over stdin and preserves existing credentials. The app connects to the primary over TLS, with credentials from Secret references. K3s encrypts secrets at rest.

For a fresh Linux VM, the equivalent setup uses `K3S_VERSION=v1.36.6+k3s1 bash scripts/install-k3s.sh`, `HELM_VERSION=v4.3.3 bash scripts/install-helm.sh`, and `CNPG_CHART_VERSION=0.29.2 bash scripts/install-cnpg.sh`. Add `$HOME/.local/bin` to PATH after installing Helm. Generate the Secret, then run `IMAGE_TAG=homework-2 bash scripts/build-import.sh` and `IMAGE_TAG=homework-2 bash scripts/deploy.sh`.

## CI security gates

The workflow runs on pushes, pull requests and manual dispatch. It tests against SQLite and PostgreSQL, exercises the UI in Chromium, lints Helm and validates the rendered manifests. Gitleaks scans full Git history and the current tracked source tree. Trivy checks the Dockerfile and rendered Kubernetes resources, resolves dependencies for filesystem scanning, and scans the built app image. A secret finding or a HIGH/CRITICAL dependency or configuration finding fails CI. The image gate fails on HIGH/CRITICAL findings with available fixes. The full HIGH/CRITICAL image report also includes findings without published fixes. Review the JSON artifacts in the Actions run. Scanners are version-pinned with release checksums and Actions are pinned by commit SHA.

## Demonstration and troubleshooting

```powershell
kubectl get nodes -o wide
kubectl -n task-manager get pods,svc,pvc
kubectl -n task-manager get cluster task-manager-db
helm list -A
python scripts/verify-cluster.py
```

The last command checks PostgreSQL streaming and reads a new task from the replica. It verifies all three app pods can see the same row, replaces one pod and confirms the task survives before cleaning up its test data. Review [DEMO_GUIDE.md](DEMO_GUIDE.md) for a presentation script.

- If the page stops loading after a rollout, restart the port-forward. A tunnel ends when its selected pod exits.
- For `ImagePullBackOff`, verify the exact image tag was imported into K3s containerd and matches the Helm values.
- For stuck init containers, inspect `kubectl -n task-manager logs deployment/task-manager -c migrate` and `kubectl -n task-manager get events --sort-by=.lastTimestamp`.
- For a pending database, check the `local-path` storage class, free disk space, the database PVCs and the CloudNativePG operator logs.
- The two database instances share one physical host in this demo. Streaming replication protects against an instance failure within the cluster. Separate worker nodes and failure domains are needed for host failure tolerance.
