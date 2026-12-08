# Task Manager demo guide

## Five-minute presentation

1. Open the project in PyCharm. In the Windows browser open [Task Manager](http://127.0.0.1:18080/). Use Windows Snap to place the browser and PowerShell side by side.
2. Run `kubectl get nodes -o wide`, `kubectl -n task-manager get pods,svc,pvc` and `helm list -A`. Point out the K3s version, three ready FastAPI pods and the deployed Helm releases for Task Manager and CloudNativePG.
3. Run `kubectl -n task-manager get cluster task-manager-db`. Use the primary and replica names from the pod listing. On each, run `kubectl -n task-manager exec <pod> -c postgres -- psql -U postgres -d taskmanager -Atc "SELECT pg_is_in_recovery()"`. The primary returns `f`; the replica returns `t`. On the primary, query `SELECT application_name, state, sync_state FROM pg_stat_replication;` to show the replica streaming.
4. Create **Demonstrate Kubernetes** in the browser. Edit its title, mark it complete, find it with search, and show it under Completed.
5. Keep that task while running `python scripts/verify-cluster.py`. Point out the replicated row and the replaced pod. If your tunnel closes, restart `kubectl -n task-manager port-forward svc/task-manager 18080:80`. Reload the browser and confirm the demo task still exists. Delete the demo task.
6. In PyCharm open `.github/workflows/ci.yml`. Show the test, Helm lint, Gitleaks and Trivy steps. In GitHub Actions, open a real run and show its `security-reports` artifact once it exists. For local evidence, show the JSON reports in `evidence/`.

## Likely questions

| Question | Answer |
| --- | --- |
| Why K3s? | It provides a real Kubernetes control plane with a small footprint suitable for the laptop. |
| How do three pods share data? | Each pod connects to the CloudNativePG read-write Service. That Service points to the current primary. |
| How can you prove replication? | The verification script creates and updates a task through the API, then reads the matching row by running SQL on the standby. |
| What if a FastAPI pod fails? | The Deployment reconciles back to three replicas. The readiness probe keeps unready pods out of Service endpoints. The task lives on PostgreSQL storage. |
| What happens if the laptop goes down? | Both database instances depend on the laptop. Host-level HA needs separate nodes and storage failure domains. |
| Where does the password live? | In a Kubernetes Secret created from a random value at deployment time. The app reads it through Secret references. |
| What blocks CI? | Gitleaks findings, high or critical dependency and configuration findings, and high or critical app image vulnerabilities with a published fix. |
| How do liveness and readiness differ? | Liveness checks that the app can answer. Readiness also checks its database connection. |
