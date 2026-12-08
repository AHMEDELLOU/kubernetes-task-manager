#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${IMAGE_REPOSITORY:=task-manager}"
: "${IMAGE_TAG:=local}"
kubectl get crd clusters.postgresql.cnpg.io >/dev/null
kubectl -n task-manager get secret task-manager-db-auth >/dev/null
helm lint helm/task-manager --strict
helm upgrade --install task-manager helm/task-manager --namespace task-manager \
  --set-string image.repository="$IMAGE_REPOSITORY" --set-string image.tag="$IMAGE_TAG" \
  --wait --timeout 10m --history-max 5
kubectl -n task-manager wait --for=condition=Ready cluster/task-manager-db --timeout=600s
kubectl -n task-manager rollout status deployment/task-manager --timeout=180s
