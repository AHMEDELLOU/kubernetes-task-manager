#!/usr/bin/env bash
set -euo pipefail
# Versions are explicit; update after reviewing official release notes.
: "${GITLEAKS_VERSION:=8.30.1}"
: "${TRIVY_VERSION:=0.77.0}"
case $(uname -m) in x86_64) ga=x64; ta=64bit;; *) echo 'This installer supports x86_64 only'; exit 1;; esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$HOME/.local/bin"
ga_asset="gitleaks_${GITLEAKS_VERSION}_linux_${ga}.tar.gz"
ta_asset="trivy_${TRIVY_VERSION}_Linux-${ta}.tar.gz"
curl -fsSL "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/${ga_asset}" -o "$work/$ga_asset"
curl -fsSL "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_checksums.txt" -o "$work/gitleaks-checksums"
curl -fsSL "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/${ta_asset}" -o "$work/$ta_asset"
curl -fsSL "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_checksums.txt" -o "$work/trivy-checksums"
(cd "$work"; grep " $ga_asset\$" gitleaks-checksums | sha256sum --check; grep " $ta_asset\$" trivy-checksums | sha256sum --check; tar -xzf "$ga_asset" gitleaks; tar -xzf "$ta_asset" trivy)
install -m 0755 "$work/gitleaks" "$work/trivy" "$HOME/.local/bin/"
echo 'Add $HOME/.local/bin to PATH if it is not already present.'
