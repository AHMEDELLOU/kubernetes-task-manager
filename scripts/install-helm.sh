#!/usr/bin/env bash
set -euo pipefail
: "${HELM_VERSION:?Set a reviewed Helm release version}"
case $(uname -m) in x86_64) arch=amd64;; aarch64) arch=arm64;; *) exit 1;; esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
asset="helm-${HELM_VERSION}-linux-${arch}.tar.gz"
curl -fsSL "https://get.helm.sh/$asset" -o "$work/$asset"
curl -fsSL "https://get.helm.sh/$asset.sha256sum" -o "$work/checksum"
(cd "$work"; sha256sum --check checksum; tar -xzf "$asset")
mkdir -p "$HOME/.local/bin"
install -m 0755 "$work/linux-$arch/helm" "$HOME/.local/bin/helm"
"$HOME/.local/bin/helm" version --short
