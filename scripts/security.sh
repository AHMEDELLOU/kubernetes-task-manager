#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p evidence
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
config="$work/config"
mkdir "$config"
gitleaks git . --redact --exit-code 1 --report-format json --report-path evidence/gitleaks-history.json
mkdir "$work/source"
git archive HEAD | tar -x -C "$work/source"
gitleaks dir "$work/source" --redact --exit-code 1 --report-format json --report-path evidence/gitleaks-files.json
helm lint helm/task-manager --strict
helm template task-manager helm/task-manager --namespace task-manager > "$config/rendered.yaml"
python scripts/validate-manifests.py "$config/rendered.yaml"
cp Dockerfile "$config/"
trivy config --severity HIGH,CRITICAL --exit-code 1 --format json --output evidence/trivy-config.json "$config"
python -m pip freeze > "$work/requirements-resolved.txt"
cp requirements.txt requirements-dev.txt "$work/"
trivy fs --scanners vuln --severity HIGH,CRITICAL --exit-code 1 --format json --output evidence/trivy-fs.json "$work"
docker build --pull -t task-manager:security .
trivy image --scanners vuln --severity HIGH,CRITICAL --format json --output evidence/trivy-image-all.json task-manager:security
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 --ignore-unfixed --format json --output evidence/trivy-image.json task-manager:security
