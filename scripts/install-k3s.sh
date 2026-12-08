#!/usr/bin/env bash
set -euo pipefail
if [[ $(uname -s) != Linux ]]; then echo 'Run on the Ubuntu VM.'; exit 1; fi
echo 'Inspecting host before installation:'
free -h
df -h /
ss -ltn | head -25
if command -v k3s >/dev/null || systemctl is-active --quiet k3s || [[ -e /etc/kubernetes/admin.conf ]]; then
  echo 'Existing Kubernetes installation detected; refusing to overwrite it. Use its kubeconfig explicitly.'; exit 1
fi
if ss -ltn | awk '{print $4}' | grep -Eq ':6443$'; then echo 'Port 6443 is occupied.'; exit 1; fi
: "${K3S_VERSION:?Set a reviewed supported release, e.g. export K3S_VERSION=v1.x.y+k3s1}"
installer=$(mktemp)
trap 'rm -f "$installer"' EXIT
curl --fail --silent --show-error --location https://get.k3s.io -o "$installer"
sudo env INSTALL_K3S_VERSION="$K3S_VERSION" sh "$installer" --disable traefik --disable servicelb --secrets-encryption
mkdir -p "$HOME/.kube"
if [[ -e "$HOME/.kube/config" ]]; then echo 'Existing kubeconfig preserved. Use sudo k3s kubectl or a separate KUBECONFIG.'; exit 0; fi
sudo cat /etc/rancher/k3s/k3s.yaml > "$HOME/.kube/config"
chmod 600 "$HOME/.kube/config"
kubectl wait --for=condition=Ready nodes --all --timeout=180s
