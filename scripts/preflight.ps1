$ErrorActionPreference = 'Continue'
Write-Output 'Kubernetes Task Manager preflight (read-only)'
Get-Date -Format o
Get-Command python, docker, kubectl, helm, ssh, git -ErrorAction SilentlyContinue | Select-Object Name, Source
docker version
kubectl config current-context
wsl --list --verbose
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -In 5432,8088,6443 | Select-Object LocalAddress,LocalPort
