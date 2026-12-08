#!/usr/bin/env bash
set -euo pipefail
: "${CNPG_CHART_VERSION:?Set a reviewed CloudNativePG Helm chart version}"
kubectl cluster-info
helm repo add cnpg https://cloudnative-pg.github.io/charts --force-update
helm repo update cnpg
helm upgrade --install cnpg cnpg/cloudnative-pg --version "$CNPG_CHART_VERSION" --namespace cnpg-system --create-namespace --wait --timeout 5m
kubectl wait --for=condition=Established crd/clusters.postgresql.cnpg.io --timeout=120s
