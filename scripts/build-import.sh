#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${IMAGE_TAG:=local}"
docker build --pull -t "task-manager:$IMAGE_TAG" .
archive=$(mktemp --suffix=.tar)
trap 'rm -f "$archive"' EXIT
docker save "task-manager:$IMAGE_TAG" -o "$archive"
sudo k3s ctr images import "$archive"
echo 'Imported into THIS K3s node. For multiple nodes use a registry accessible to every node.'
